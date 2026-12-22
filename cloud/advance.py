"""Optional early decisions for the five finished launch masters.

An early decision can reserve a date but cannot run an Instagram upload.
Only the authenticated daily wake can claim that date for the live queue.
"""
import json
import os
import re
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import delivery
import episodes

IST = ZoneInfo("Asia/Kolkata")


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS advance(
        day TEXT PRIMARY KEY, part INTEGER UNIQUE, message INTEGER UNIQUE,
        deadline INTEGER, status TEXT, caption TEXT, digest TEXT, bytes INTEGER,
        seconds REAL, source INTEGER, claimed INTEGER DEFAULT 0)""")
    # The original day identifies the private file and callback. Only run_day moves.
    if "run_day" not in {r["name"] for r in db.execute("PRAGMA table_info(advance)")}:
        db.execute("ALTER TABLE advance ADD COLUMN run_day TEXT")
    db.execute("UPDATE advance SET run_day=day WHERE run_day IS NULL")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS advance_calendar ON advance(run_day)")


def label(day):
    return date.fromisoformat(day).strftime("%d %b %Y") + " · 8:00 AM IST"


def media(state, day):
    return state / f"advance-{day}.mp4"


def offer(db, state, data):
    part = int(data["part"])
    day = date.fromisoformat(data["day"])
    source = int(data["message"])
    seconds = float(data["seconds"])
    digest = data["digest"]
    if (not 1 <= part <= 5 or day != datetime.now(IST).date()+timedelta(days=part)
            or not 15 <= seconds <= 20 or not re.fullmatch("[a-f0-9]{64}",digest)):
        raise ValueError("Invalid launch slot")
    day = day.isoformat()
    old = db.execute("SELECT message,status,run_day,deadline,claimed FROM advance WHERE day=?", (day,)).fetchone()
    if old:
        return 200, dict(old)
    if db.execute("SELECT 1 FROM jobs WHERE id LIKE 'daily-%' AND part IS NOT NULL").fetchone():
        return 409, {"error":"Series already started"}
    caption = episodes.caption("AI Trip Club",part,episodes.TRIP[part-1])
    chat = os.environ["TELEGRAM_CHAT_ID"]
    deadline = int(time.time()) + 5400
    until = datetime.fromtimestamp(deadline,IST).strftime("%d %b, %I:%M %p IST")
    text = (f"📅 {label(day)}\n{caption}\n\n"
            f"Approve by {until} to schedule this Reel. Reject skips this part. "
            "If you leave this unanswered, you’ll get a fresh review on the day.")
    card = delivery.telegram("sendMessage",chat_id=chat,text=text,
                             reply_parameters=json.dumps({"message_id":source,"allow_sending_without_reply":False}))
    msg = card["message_id"]
    video = media(state,day)
    try:
        # Get the exact private video being replied to, not an arbitrary URL or a new render.
        original = card["reply_to_message"]
        info = original["video"]
        if (original["message_id"]!=source or str(original["chat"]["id"])!=chat
                or (info["width"],info["height"])!=(1080,1920) or info["file_size"]>20_000_000):
            raise ValueError("Wrong original video")
        remote = delivery.telegram("getFile",file_id=info["file_id"])
        url = "https://api.telegram.org/file/bot"+os.environ["TELEGRAM_BOT_TOKEN"]+"/"+remote["file_path"]
        with delivery.requests.get(url,stream=True,timeout=45) as response, video.open("wb") as dst:
            response.raise_for_status()
            for chunk in response.iter_content(128*1024):
                dst.write(chunk)
        delivery.verify({"digest":digest},video)
        db.execute("""INSERT INTO advance(day,part,message,deadline,status,caption,digest,bytes,seconds,source,run_day)
                      VALUES(?,?,?,?,'open',?,?,?,?,?,?)""",
                   (day,part,msg,deadline,caption,digest,video.stat().st_size,seconds,source,day))
        buttons = [[{"text":"✅ Approve & schedule","callback_data":"book:"+day},
                    {"text":"❌ Reject","callback_data":"skip:"+day}]]
        edited = delivery.telegram("editMessageReplyMarkup",chat_id=chat,message_id=msg,
                                   reply_markup=json.dumps({"inline_keyboard":buttons}))
        if edited["reply_markup"]["inline_keyboard"]!=buttons:
            raise ValueError("Missing review buttons")
    except Exception:
        video.unlink(missing_ok=True)
        delivery.telegram("deleteMessage",chat_id=chat,message_id=msg)
        raise
    return 201, {"message":msg,"part":part,"day":day,"deadline":until,"buttons":True}


def decide(db,state,action,day,message):
    if action not in ("book","skip"):
        return "Unknown action"
    status = "scheduled" if action=="book" else "rejected"
    row = db.execute("""UPDATE advance SET status=? WHERE day=? AND message=?
                        AND status='open' AND deadline>unixepoch() AND claimed=0 RETURNING part,run_day""",
                     (status,day,message)).fetchone()
    if not row:
        return "This advance review is no longer active."
    if status=="rejected":
        media(state,day).unlink(missing_ok=True)
        return f"Part {row['part']} rejected. Nothing will be posted for this part."
    return f"Part {row['part']} scheduled for {label(row['run_day'])}."


def close_gap(db,state,today,posted_id):
    """Follow a confirmed early post with the remaining episodes on consecutive days."""
    db.execute("BEGIN IMMEDIATE")
    posted = db.execute("""SELECT part,message FROM jobs WHERE id=? AND media=? AND status='posted'
                           AND series_no=0""", ("daily-"+today.isoformat(),posted_id)).fetchone()
    if not posted:
        return 409, {"error":"Expected today's confirmed launch post"}
    rows = db.execute("SELECT * FROM advance WHERE part>=? ORDER BY part",(posted["part"],)).fetchall()
    if (len(rows)!=6-posted["part"] or not rows[0]["claimed"] or rows[0]["message"]!=posted["message"]
            or any(r["claimed"] for r in rows[1:])):
        return 409, {"error":"Unexpected reservations"}
    dates = [(today+timedelta(days=i)).isoformat() for i in range(len(rows))]
    originals = [r["run_day"] for r in rows]
    if originals!=dates and originals!=dates[1:]+[(today+timedelta(days=len(rows))).isoformat()]:
        return 409, {"error":"Expected a single gap"}
    for row,day in zip(rows[1:],dates[1:]):
        if db.execute("SELECT 1 FROM jobs WHERE id=?",("daily-"+day,)).fetchone():
            return 409, {"error":"Occupied date"}
        if row["status"] in ("scheduled","open"):
            delivery.verify(row,media(state,row["day"]))
    for row,day in zip(rows,dates):
        db.execute("UPDATE advance SET run_day=? WHERE day=?",(day,row["day"]))
    return 200, {"calendar":[dict(part=r["part"],day=d,status=r["status"],message=r["message"],
                                 deadline=r["deadline"],source_day=r["day"])
                             for r,d in zip(rows[1:],dates[1:])]}


def expire(db,state):
    for row in db.execute("""UPDATE advance SET status='expired' WHERE status='open'
                             AND deadline<=unixepoch() RETURNING day""").fetchall():
        media(state,row["day"]).unlink(missing_ok=True)


def claim(db,state,day,now):
    """Consume the original slot and reserve the actual publication day atomically."""
    row = db.execute("SELECT * FROM advance WHERE day=? AND claimed=0",(day,)).fetchone()
    if not row or row["status"] not in ("scheduled","rejected"):
        return False
    key = "daily-"+now.date().isoformat()
    approved = row["status"]=="scheduled"
    if approved:
        # Keep the source until commit. A failed transaction can safely retry the link.
        source = media(state,day)
        dest = state / (key+".mp4")
        if not dest.exists():
            dest.hardlink_to(source)
    db.execute("""INSERT INTO jobs(id,topic,series_no,part,status,decision,message,created,stage,
                   caption,digest,bytes,seconds,deadline) VALUES(?,?,0,?,?,?,?,?,?,?,?,?,?,?)""",
               (key,f"AI Trip Club · Part {row['part']}/5",row["part"],
                "ready" if approved else "rejected","approve" if approved else "reject",
                row["message"],int(now.timestamp()),"advance",row["caption"],row["digest"],
                row["bytes"],row["seconds"],row["deadline"]))
    db.execute("UPDATE advance SET claimed=1 WHERE day=?",(day,))
    return True
