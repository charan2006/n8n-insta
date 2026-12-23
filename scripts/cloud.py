#!/usr/bin/env python3
"""Operate the linked Railway worker without logging access tokens."""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import manage


def advance(domain, part, message):
    """Link a verified launch master to its private Telegram album entry."""
    sys.path.insert(0,str(manage.ROOT / "cloud"))
    import episodes
    import server
    folder = manage.ROOT / "data/work/trip" / str(part)
    meta = server.qc(folder, {"part":part,"series_no":0})
    if meta["caption"] != episodes.caption("AI Trip Club",part,episodes.TRIP[part-1]):
        raise ValueError("Unexpected Instagram caption")
    day = datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=part)
    return admin(domain,"advance",day=day.isoformat(),part=part,message=message,
                 digest=meta["digest"],seconds=meta["seconds"])


def evening_review(domain,part):
    """Upload one checked MP4 for a private decision, never an approval."""
    import requests
    sys.path.insert(0,str(manage.ROOT/"cloud"))
    import episodes
    import evenings
    import server
    folder=manage.ROOT/"data/work/rescue"/str(part)
    result=server.qc(folder,{"part":part,"series_no":-1})
    metadata=json.loads((folder/"metadata.json").read_text())
    item=evenings.RESCUE[part-1]
    if metadata["script"]!=item or result["caption"]!=episodes.caption("AI Day Rescue",part,item):
        raise ValueError("Wrong episode")
    day=datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=part-1)
    key=(manage.ROOT/"data/cloud-control.key").read_text().strip()
    headers={"Authorization":"Bearer "+key,"Day":day.isoformat(),"Part":str(part),
             "Digest-Sha256":result["digest"],"Content-Type":"video/mp4"}
    with (folder/"short.mp4").open("rb") as src:
        response=requests.post("https://"+domain+"/evening-preview",headers=headers,data=src,
                               timeout=180,allow_redirects=False)
    response.raise_for_status()
    return response.json()


def burst_review(domain, part):
    """Upload one checked rapid master privately and request its Telegram approval card."""
    import requests
    sys.path.insert(0,str(manage.ROOT/"cloud"))
    import burst
    import server
    tag=datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    folder=manage.ROOT/"data/work/burst"/str(part)
    metadata=json.loads((folder/"metadata.json").read_text())
    item=burst.BURST[part-1]
    result=server.inspect_video(folder/"short.mp4",burst.caption(part,item),True)
    if (abs(float(result["seconds"])-20.0)>.25 or metadata.get("script")!=item
            or metadata.get("part")!=part or metadata.get("total")!=7
            or metadata.get("series")!=burst.NAME or metadata.get("animation_engine")!="Studio3D"
            or metadata.get("caption_language")!="en" or not metadata.get("voice","").startswith("edge:hi-IN-")):
        raise ValueError("Wrong episode")
    key=(manage.ROOT/"data/cloud-control.key").read_text().strip()
    headers={"Authorization":"Bearer "+key,"Day":tag,"Part":str(part),
             "Digest-Sha256":result["digest"],"Content-Type":"video/mp4"}
    response=requests.post("https://"+domain+"/burst-preview",headers=headers,
                           data=(folder/"short.mp4").read_bytes(),timeout=180,allow_redirects=False)
    response.raise_for_status()
    return response.json()


def chintu_review(domain,part,day,renew=False):
    """Upload the master only; the Telegram owner decides each episode separately."""
    import requests
    from chintu_export import checked
    folder, _, result = checked(part)
    key = (manage.ROOT/"data/cloud-control.key").read_text().strip()
    headers = {"Authorization":"Bearer "+key,"Day":day,"Part":str(part),
               "Digest-Sha256":result["digest"],"Content-Type":"video/mp4"}
    if renew:
        headers["Renew-Launch"]="1"
    with (folder/"short.mp4").open("rb") as src:
        response = requests.post("https://"+domain+"/chintu-preview",headers=headers,data=src,
                                 timeout=180,allow_redirects=False)
    response.raise_for_status()
    return response.json()


def admin(domain, route, **body):
    if not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app", domain):
        raise ValueError("Use the Railway hostname without https://")
    key = (manage.ROOT / "data/cloud-control.key").read_text().strip()
    return manage.api("https://" + domain + "/" + route, {"Authorization": "Bearer " + key}, body)


def demo_review(domain,day,story=False):
    import requests
    sys.path.insert(0,str(manage.ROOT/"cloud"))
    import server
    if story:
        import stories
        date = datetime.fromisoformat(day).date()
        film = stories.launch(date)
        if not film:
            raise ValueError("Not a launch date")
        folder = manage.ROOT/"data/work/story-films"/str(film["film"]+1)
        meta = json.loads((folder/"metadata.json").read_text())
        if meta["script"]!=film:
            raise ValueError("Master does not match this day's story")
        result = server.qc(folder)
        metadata = dict(title=film["title"],caption=film["caption"],when=day+" 15:00",anthology=True)
    else:
        folder = manage.ROOT/"data/work/ig-demo"
        title = json.loads((folder/"draft.json").read_text())["draft"]["title"]
        caption = (folder/"instagram.txt").read_text().strip()
        result = server.inspect_video(folder/"short.mp4",caption,True,duration_range=(20,25))
        metadata = dict(title=title,caption=caption,when=day+" 17:00")
    video = folder/"short.mp4"
    key = (manage.ROOT/"data/cloud-control.key").read_text().strip()
    headers = {"Authorization":"Bearer "+key,"Script-Metadata":json.dumps(metadata),
               "Digest-Sha256":result["digest"],"Content-Type":"video/mp4"}
    with video.open("rb") as src:
        response = requests.post("https://"+domain+"/script-preview",headers=headers,data=src,
                                 timeout=180,allow_redirects=False)
    response.raise_for_status()
    return response.json()


def webhook(domain, enable):
    manage.idle()
    cfg = manage.config()
    tg = "https://api.telegram.org/bot" + cfg["TELEGRAM_BOT_TOKEN"] + "/"
    url = "https://" + domain + "/telegram"
    previous = manage.api(tg + "getWebhookInfo")["result"]["url"]
    if previous and previous != url:
        raise RuntimeError("A different deployment owns this bot")
    if enable:
        if not admin(domain, "status", id="check")["live"]:
            raise RuntimeError("Cloud worker is in staging mode")
        running = subprocess.check_output(["docker", "compose", "ps", "--services", "--status", "running"],
                                          cwd=manage.ROOT, text=True)
        if "n8n" in running.splitlines():
            raise RuntimeError("Stop the local poller before switching to the webhook")
        key = (manage.ROOT / "data/cloud-webhook.key").read_text().strip()
        if not re.fullmatch(r"[\w-]{32,128}", key):
            raise ValueError("Invalid webhook secret")
        result = manage.api(tg + "setWebhook", payload={"url": url, "secret_token": key,
                            "allowed_updates": ["message", "callback_query"], "max_connections": 1})
    else:
        result = manage.api(tg + "deleteWebhook", payload={"drop_pending_updates": False})
    current = manage.api(tg + "getWebhookInfo")["result"]
    if not result["ok"] or current["url"] != (url if enable else ""):
        raise RuntimeError("Webhook registration mismatch")
    print("Telegram webhook:", current["url"] or "removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("domain")
    parser.add_argument("action", choices=["preflight", "test", "status", "review-test", "attach", "detach", "advance","evening-review","burst-review","burst-retime","chintu-review","week","demo-review","story-review"])
    parser.add_argument("--part",type=int)
    parser.add_argument("--day")
    parser.add_argument("--renew",action="store_true",help="Request a fresh review of an expired Chintu launch")
    parser.add_argument("--message",type=int)
    parser.add_argument("--id")
    parser.add_argument("--topic")
    parser.add_argument("--duration", type=int, default=30)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app", args.domain):
        parser.error("Expected a Railway service hostname")
    if args.action in ("attach", "detach"):
        webhook(args.domain, args.action == "attach")
    elif args.action=="story-review":
        sys.path.insert(0,str(manage.ROOT/"cloud"))
        import stories
        days = [args.day] if args.day else [(stories.START+timedelta(days=i)).isoformat() for i in range(len(stories.FILMS))]
        for day in days:
            print(day,json.dumps(demo_review(args.domain,day,True)),flush=True)
    elif args.action=="demo-review":
        if not args.day:
            parser.error("Supply --day YYYY-MM-DD for the 17:00 IST demo review")
        print(json.dumps(demo_review(args.domain,args.day)))
    elif args.action=="evening-review":
        if not args.part or not 1<=args.part<=5:
            parser.error("Supply --part 1–5")
        print(json.dumps(evening_review(args.domain,args.part)))
    elif args.action=="chintu-review":
        if args.renew and (args.part!=1 or not args.day):
            parser.error("Use --renew with --part 1 and --day ORIGINAL_LAUNCH_DATE")
        if args.part is not None and not 1<=args.part<=7:
            parser.error("Supply --part 1–7, or omit --part for all seven")
        day = args.day or datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
        for part in ([args.part] if args.part else range(1,8)):
            print(json.dumps(chintu_review(args.domain,part,day,args.renew)),flush=True)
    elif args.action=="burst-review":
        if args.part is not None and not 1<=args.part<=7:
            parser.error("Supply --part 1–7, or omit --part for all seven")
        for part in ([args.part] if args.part else range(1,8)):
            print(json.dumps(burst_review(args.domain,part)),flush=True)
    elif args.action=="burst-retime":
        day=args.day or datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",day):
            parser.error("Supply --day YYYY-MM-DD")
        print(json.dumps(admin(args.domain,"burst-retime",day=day),indent=2))
    elif args.action=="advance":
        if not args.part or not 1<=args.part<=5 or not args.message:
            parser.error("Supply --part 1–5 and --message TELEGRAM_VIDEO_MESSAGE_ID")
        print(json.dumps(advance(args.domain,args.part,args.message),indent=2))
    else:
        params = {}
        if args.action == "test":
            if not args.topic:
                parser.error("Specify --topic for the staging render")
            params = {"topic": args.topic, "duration": args.duration}
        if args.action in ("status", "review-test"):
            if args.action == "review-test" and not args.id:
                parser.error("Specify --id of the staging render")
            params = {"id": args.id or "check"}
        print(json.dumps(admin(args.domain, args.action, **params), indent=2))
