"""Telegram preview and approved-file delivery. No automatic retries of media_publish."""
import hashlib
import json
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from contextlib import suppress

import requests


def telegram(method, **payload):
    url = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/" + method
    files = payload.pop("files", None)
    result = requests.post(url, data=payload, files=files, timeout=120 if files else 15)
    result.raise_for_status()
    return result.json()["result"]


def notify(text):
    with suppress(requests.RequestException, KeyError):
        telegram("sendMessage", chat_id=os.environ["TELEGRAM_CHAT_ID"], text=text)


def verify(job, video):
    with video.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != job["digest"]:
            raise ValueError("File changed")


def reserve_wake(timestamp):
    """Supabase needs just a minute to wake Railway, never the script or decision."""
    key = os.environ["SUPABASE_SERVICE_KEY"]
    url = os.environ["SUPABASE_URL"].rstrip("/")+"/rest/v1/reel_factory_wakes"
    response = requests.post(url,json={"slot":timestamp},timeout=15,headers={
        "apikey":key,"Authorization":"Bearer "+key,"Prefer":"resolution=ignore-duplicates,return=minimal"})
    response.raise_for_status()


def burst_card(job):
    """Caption and inline keyboard for a Creator Circle preview."""
    zone = ZoneInfo("Asia/Kolkata")
    when = datetime.fromtimestamp(job["burst_at"], zone).strftime("%I:%M %p").lstrip("0")
    by = datetime.fromtimestamp(job["deadline"], zone).strftime("%I:%M %p").lstrip("0")
    caption = (f"⚡ CREATOR CIRCLE · PART {job['part']}/{job['total']} · {when} IST\n"
               f"{job['seconds']:.1f}s · 1080×1920 · Studio3D\n\n{job['caption']}\n\n"
               f"Review by {by} IST. Each part needs approval before its 30-minute slot.")
    buttons = [
        [{"text": f"✅ Approve · {when}", "callback_data": "approve:" + job["id"]},
         {"text": "❌ Reject", "callback_data": "reject:" + job["id"]}],
        [{"text": "✅ Approve all pending", "callback_data": "burstall:" + job["id"][6:16]}],
    ]
    return caption, buttons


def preview(job, video):
    verify(job, video)
    buttons = [[{"text": label, "callback_data": action + ":" + job["id"]}
                for action, label in [("approve", "✅ Post to Instagram"), ("reject", "❌ Reject")]]]
    caption = f"🎬 {job['seconds']:.1f}s · 1080×1920 · Studio3D\n\n{job['caption']}\n\nReview within 90 minutes."
    if job["id"].startswith("script-"):
        when = datetime.fromtimestamp(job["scheduled_at"], ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y %H:%M")
        buttons[0][0]["text"] = "✅ Schedule · "+when+" IST"
        caption = (f"🎬 {when} IST · {job['seconds']:.1f}s · 1080×1920\n\n{job['caption']}\n\n"
                   "Approve before the slot. Reject or no response skips this video.")
        if job["id"].startswith("script-story-"):
            caption = "3 PM STORY · "+job["topic"][:120]+"\n"+caption
        elif job["id"].startswith("script-inside-"):
            caption = "11:45 AM · INSIDE OUT\n"+caption
        elif job["id"].startswith("script-hour-"):
            caption = job["topic"]+"\n"+caption
        elif job.get("edit"):
            caption = "Edit: "+job["edit"]+"\n"+caption
    elif job["id"].startswith(("manual-","tale-")) and job.get("edit"):
        caption = f"🎬 {job['edit']} · {job['seconds']:.1f}s · 1080×1920\n\n{job['caption']}\n\nReview within 90 minutes."
    elif job["id"].startswith("chintu-"):
        zone = ZoneInfo("Asia/Kolkata")
        by = datetime.fromtimestamp(job["deadline"],zone).strftime("%d %b %H:%M")
        action = "Post now"
        if job["scheduled_at"]:
            date = datetime.fromtimestamp(job["scheduled_at"],zone).strftime("%d %b")
            action = f"Schedule · {date} 5 PM IST"
        buttons[0][0]["text"] = "✅ "+action
        caption = (f"🎬 {action} · {job['seconds']:.1f}s · 1080×1920\n\n{job['caption']}\n\n"
                   f"Approve before {by} IST or this episode will be skipped.")
    elif job["id"].startswith("burst-"):
        caption, buttons = burst_card(job)
    elif job["id"].startswith(("early-","evening-")):
        now = datetime.now(ZoneInfo("Asia/Kolkata"))
        day = job["id"][-10:]
        when = datetime.fromisoformat(day).strftime("%d %b")
        due = day==now.date().isoformat() and now.hour>=19
        action = "✅ Post now" if due else f"✅ Approve · {when} 7 PM"
        buttons[0][0]["text"] = action
        if job["id"].startswith("early-") and day==now.date().isoformat() and not due:
            buttons.append([{"text":"Post now instead","callback_data":"now:"+job["id"]}])
        caption = (f"🌙 {when} · 7:00 PM IST · {job['seconds']:.1f}s\n\n{job['caption']}\n\n"
                   "Review within 90 minutes. After 7 PM on the day, approval posts immediately.")
    with video.open("rb") as src:
        return telegram("sendVideo", chat_id=os.environ["TELEGRAM_CHAT_ID"], caption=caption,
                        supports_streaming="true", duration=round(job["seconds"]), width=1080, height=1920,
                        reply_markup=json.dumps({"inline_keyboard": buttons}),
                        files={"video": ("reel.mp4", src, "video/mp4")})


def graph(path, **body):
    url = f"https://{os.environ['IG_GRAPH_HOST']}/{os.environ['IG_GRAPH_VERSION']}/{path}"
    response = requests.request("POST" if body else "GET", url, data=body, timeout=90,
                                headers={"Authorization": "Bearer " + os.environ["IG_ACCESS_TOKEN"]})
    response.raise_for_status()
    return response.json()


def check_accounts():
    uid = os.environ["IG_USER_ID"]
    chat = telegram("getChat", chat_id=os.environ["TELEGRAM_CHAT_ID"])
    if chat["type"] != "private" or str(chat["id"]) != os.environ["TELEGRAM_CHAT_ID"]:
        raise ValueError("Expected private Telegram chat")
    account = graph(uid + "?fields=id,username")
    graph(uid + "/content_publishing_limit?fields=config,quota_usage")
    token = os.environ["SUPABASE_SERVICE_KEY"]
    bucket = os.environ["SUPABASE_BUCKET"]
    response = requests.get(os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/bucket/" + bucket,
                            headers={"Authorization": "Bearer " + token, "apikey": token}, timeout=15)
    response.raise_for_status()
    if not response.json()["public"] or account["id"] != uid:
        raise ValueError("Check publishing configuration")
    return {"username": account["username"], "bot": telegram("getMe")["username"], "bucket": bucket}


def publish(job, video, write):
    if job["status"] != "approved" or job["decision"] != "approve" or not job["message"]:
        raise ValueError("Missing approval")
    verify(job, video)
    key = job["id"]
    account = os.environ["IG_USER_ID"]
    base = os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/object/"
    path = os.environ["SUPABASE_BUCKET"] + "/reels/" + key + ".mp4"
    token = os.environ["SUPABASE_SERVICE_KEY"]
    headers = {"Authorization": "Bearer " + token, "apikey": token}
    try:
        container = job["container"]
        if not container:
            with video.open("rb") as src:
                requests.post(base + path, data=src, timeout=120, headers={
                    **headers, "Content-Type": "video/mp4", "x-upsert": "true",
                }).raise_for_status()
            container = graph(account + "/media", media_type="REELS", video_url=base + "public/" + path,
                              caption=job["caption"], share_to_feed="true", is_ai_generated="true",
                              thumb_offset="2000" if key.startswith("script-hour-") else "0")["id"]
            write(key, container=container)
        for _ in range(80):
            time.sleep(7)
            try:
                status = graph(container + "?fields=status_code")["status_code"]
            except requests.RequestException:
                continue
            if status == "FINISHED":
                break
            if status != "IN_PROGRESS":
                raise RuntimeError("Container error")
        else:
            raise TimeoutError("Instagram processing")
        # Crash barrier: a restart or lost response must not issue a second publish.
        write(key, status="publishing")
        media = graph(account + "/media_publish", creation_id=container)["id"]
        write(key, status="posted", media=media)
        try:
            url = graph(media + "?fields=permalink")["permalink"]
            write(key, permalink=url)
        except (KeyError, requests.RequestException):
            url = "Media ID: " + media
        notify("✅ Posted to Instagram\n" + url)
    finally:
        try:
            requests.delete(base + path, headers=headers, timeout=30).raise_for_status()
        except requests.RequestException:
            notify("Check temporary upload cleanup: " + key)
