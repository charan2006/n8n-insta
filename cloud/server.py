"""Single-replica Railway worker. State survives idle sleep and redeploys on /state."""
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

import delivery
import episodes
import advance
import evenings
import burst
import chintu
import scripted
import ig_week
import stories
import inside
import creator_hour
import review_storage
import ensemble
import bulk

HERE = Path(__file__).resolve().parent
STATE = Path(os.getenv("REEL_STATE", "/state"))
LIVE = os.getenv("REEL_MODE") == "live"
IST = ZoneInfo("Asia/Kolkata")
LOCK = threading.Lock()


@contextmanager
def database():
    db = sqlite3.connect(STATE / "jobs.sqlite", timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def write(key, **changes):
    with database() as db:
        cols = ", ".join(f"{name}=?" for name in changes)
        db.execute(f"UPDATE jobs SET {cols} WHERE id=?", (*changes.values(), key))


def lookup(key):
    with database() as db:
        row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
        return dict(row) if row else {}


def qc(folder, job=None):
    video = folder / "short.mp4"
    meta = json.loads((folder / "metadata.json").read_text())
    subtitles=(folder / "captions.srt").read_text()
    custom = bool(job and job.get("script"))
    motion=meta["animation_engine"]=="StoryMotion"
    if meta["animation_engine"]=="Ensemble":
        item=meta["script"]
        original=ensemble.upgrade(json.loads(job["script"]))
        seconds=original.get("duration",30)
        shots=meta["shots"]
        profiles=meta["voices"]
        if (meta["part"]!=job["part"] or item["edit"]!=job["edit"]
                or any(item[k]!=v for k,v in original.items() if k!="lines")
                or [r[:2] for r in item["lines"]]!=[r[:2] for r in original["lines"]]
                or any(r[2] and r[2]!=a[2] for r,a in zip(original["lines"],item["lines"]))
                or [c.splitlines()[-1] for c in subtitles.strip().split("\n\n")]!=[r[2] for r in item["lines"]]
                or any(r[0] not in profiles for r in item["lines"])
                or len({(p["voice"],p["pitch"],p["rate"]) for p in profiles.values()})!=len(profiles)
                or meta["duration"]!=seconds or shots[0]["start"]!=0 or shots[-1]["end"]!=seconds
                or any(not 1.999<=s["end"]-s["start"]<=4.001 for s in shots)
                or any(s["end"]!=n["start"] for s,n in zip(shots,shots[1:]))
                or item["fan"] and "Fan theory" not in meta["description"]):
            raise ValueError("Ensemble script, audio or shot mismatch")
        return inspect_video(video,meta["description"],True,duration_range=(seconds,seconds+.001))
    if meta["animation_engine"]=="CreatorHour":
        item=creator_hour.validate(meta["script"])
        number=meta["number"]
        slot=creator_hour.START+timedelta(hours=number)
        if (number<0 or job and job["id"]!=creator_hour.identity(slot)
                or meta["voice"]!="edge:hi-IN-SwaraNeural" or meta["caption_language"]!="hi-Latn"
                or meta["description"]!=item["caption"]
                or [c.splitlines()[-1] for c in subtitles.strip().split("\n\n")]!=[r[1] for r in item["lines"]]
                or number<len(creator_hour.LAUNCH)+len(creator_hour.LESSONS) and item!=creator_hour.write(number)):
            raise ValueError("Creator Hour episode mismatch")
        return inspect_video(video,item["caption"],True,duration_range=(31.95,40.08))
    if meta["animation_engine"]=="InsideOut":
        item = meta["script"]
        day = inside.START + timedelta(days=item["index"])
        plan = inside.episode(day)
        if (job and job["id"]!="script-inside-"+day.isoformat()
                or any(item[k]!=plan[k] for k in ("scene","obj","setting"))
                or meta["voice"]!="edge:hi-IN-MadhurNeural" or meta["caption_language"]!="en"
                or meta["description"]!=item["caption"] or len(item["lines"])!=8
                or re.search("[\u0900-\u097f]",subtitles)
                or [c.splitlines()[-1] for c in subtitles.strip().split("\n\n")]!=[r[2] for r in item["lines"]]
                or day<inside.AUTO and any(item[k]!=v for k,v in inside.write(day).items())):
            raise ValueError("Inside Out episode mismatch")
        return inspect_video(video,meta["description"],True,duration_range=(29.95,30.08))
    series=bool(job and job.get("part") and not custom and job.get("series_no") is not None)
    if series and (meta.get("part")!=job["part"] or meta.get("series")!=episodes.concept(job["series_no"])[0]
                   or not subtitles.strip()):
        raise ValueError("Series caption or continuity check failed")
    if not ((meta["animation_engine"]=="Studio3D" or motion and not series) and meta["voice"].startswith("edge:hi-IN-")
            and meta["caption_language"]=="en" and not re.search("[\u0900-\u097f]",subtitles)):
        raise ValueError("Language or rendering engine")
    if custom:
        requested = json.loads(job["script"])
        actual = meta["script"]
        if (meta["part"]!=job["part"] or actual["part"]!=requested["part"]
                or actual["title"]!=requested["title"] or not subtitles.strip()
                or [line[:2] for line in actual["lines"]]!=[line[:2] for line in requested["lines"]]
                or [c.splitlines()[-1] for c in subtitles.strip().split("\n\n")]!=[line[2] for line in actual["lines"]]):
            raise ValueError("Script or part mismatch")
        return inspect_video(video,meta["description"],True,duration_range=(3,60))
    if motion:
        item=meta["script"]
        if (item["edit"] not in stories.STYLES or (job and job.get("edit")!=item["edit"])
                or not subtitles.strip() or len(item["lines"])<5
                or [c.splitlines()[-1] for c in subtitles.strip().split("\n\n")]!=[row[2] for row in item["lines"]]):
            raise ValueError("Story style or captions did not match")
        return inspect_video(video,meta["description"],True,duration_range=(15,60))
    return inspect_video(video,meta["description"],series)


def inspect_video(video,text,series, *, duration_range=(15,20.08)):
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json",
                                               "-show_format", "-show_streams", str(video)]))
    v, a = probe["streams"]
    with video.open("rb") as stream:
        header = stream.read(65536)
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    seconds = float(probe["format"]["duration"])
    if series and (not duration_range[0]<=seconds<=duration_range[1]
                   or abs(float(a["duration"])-float(v["duration"]))>.08):
        raise ValueError("Series duration check failed")
    if not (v["codec_name"] == "h264" and v["width"] == 1080 and v["height"] == 1920
            and v["pix_fmt"] == "yuv420p" and v["r_frame_rate"] == "30/1"
            and a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000
            and b"moov" in header and 3 <= seconds <= 900 and video.stat().st_size < 50_000_000):
        raise ValueError("QC")
    hashtag = re.compile(r"#[A-Za-z0-9_]*[A-Za-z_][A-Za-z0-9_]*")
    tags = list(dict.fromkeys(x for x in hashtag.findall(text) if x.lower() != "#shorts"))[:12]
    body = hashtag.sub("", text).strip()[:750]
    if re.search("[\u0900-\u097f]", body) or not re.search("[A-Za-z]", body):
        raise ValueError("Caption")
    return dict(digest=digest, seconds=seconds, bytes=video.stat().st_size,
                caption=body + "\n\n" + " ".join(tags or ["#Tech", "#Reels"]))


def render(job):
    key = job["id"]
    if job.get("script"):
        item=ensemble.upgrade(json.loads(job["script"]))
        job["script"]=json.dumps(item,ensure_ascii=False)
        ensemble.require_drawable(item)
    if key.startswith(creator_hour.PREFIX):
        with database() as db:
            job["avoid"]=[row[0] for row in db.execute("""SELECT topic FROM jobs
                         WHERE id LIKE 'script-hour-%' AND message IS NOT NULL
                         ORDER BY scheduled_at DESC LIMIT 72""")]
    elif key.startswith("script-inside-"):
        with database() as db:
            job["avoid"] = [r[0] for r in db.execute("""SELECT topic || ' ' || COALESCE(caption,'')
                      FROM jobs WHERE id LIKE 'script-inside-%' AND id!=?
                      ORDER BY scheduled_at DESC LIMIT 21""",(key,))]
    elif key.startswith(("tale-","manual-","script-story-")):
        with database() as db:
            job["avoid"]=[r[0] for r in db.execute("""SELECT topic FROM jobs WHERE id!=? AND
                          (id LIKE 'script-story-%' OR id LIKE 'tale-%' OR id LIKE 'manual-%')
                          ORDER BY rowid DESC LIMIT 14""",(key,))]
    elif job.get("part") and not job.get("script"):
        with database() as db:
            row = db.execute("SELECT script FROM series WHERE number=?", (job["series_no"],)).fetchone()
        if row:
            job["parts"] = json.loads(row["script"])
    allowed = {"PATH", "HOME", "LANG", "EGL_PLATFORM", "LIBGL_ALWAYS_SOFTWARE", "GEMINI_API_KEY",
               "GEMINI_FALLBACK_MODEL", "LLM_MODEL", "LLM_PROVIDER", "STUDIO3D_LOW_MEMORY",
               "OPENBLAS_NUM_THREADS", "LP_NUM_THREADS", "MALLOC_ARENA_MAX", "VISUAL_SOURCES",
               "ANIMATION_ENGINE", "ASPECT", "FPS", "LANGUAGE", "CAPTION_LANGUAGE", "CAPTION_MAX_WORDS",
               "TTS_ENGINE", "SCRIPT_REVIEW", "SEO_KEYWORDS", "UPLOAD", "SOUND_EFFECTS", "WATERMARK"}
    env = {k: v for k, v in os.environ.items() if k in allowed}
    with tempfile.TemporaryDirectory() as tmp:
        with subprocess.Popen([sys.executable, str(HERE / "generate.py")], cwd=tmp, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True) as proc:
            proc.stdin.write(json.dumps(job))
            proc.stdin.close()
            timer = threading.Timer(2700, proc.kill)
            timer.start()
            stop=threading.Event()
            if ensemble.marvel_job(job):
                def watch_pause():
                    while not stop.wait(1):
                        if lookup(key).get("status")=="paused":
                            proc.terminate()
                            return
                threading.Thread(target=watch_pause,daemon=True).start()
            try:
                for line in proc.stdout:
                    if line.strip()=="planned" and job.get("part"):
                        plan = episodes.validate(json.loads((Path(tmp)/"parts.json").read_text()))
                        with database() as db:
                            db.execute("INSERT OR IGNORE INTO series(number,script) VALUES(?,?)",
                                       (job["series_no"],json.dumps(plan,ensure_ascii=False)))
                        write(key, stage="planned")
                    elif re.fullmatch("[a-z]+", line.strip()):
                        write(key, stage=line.strip())
                    elif LIVE and not key.startswith("sample-") and line.startswith("progress:"):
                        delivery.notify(f"🎥 Rendering your Reel: {line.strip().split(':')[1]}%")
                if proc.wait():
                    raise RuntimeError("Render failed")
            finally:
                stop.set()
                timer.cancel()
        folder = Path(tmp)
        result = qc(folder, job)
        if key.startswith(creator_hour.PREFIX):
            item=json.loads((folder/"metadata.json").read_text())["script"]
            result["topic"]="Creator Hour · "+item["title"]
        elif key.startswith("script-inside-"):
            result["topic"] = json.loads((folder/"metadata.json").read_text())["script"]["topic"]
        elif key.startswith(("script-story-","tale-","manual-")):
            item = json.loads((folder/"metadata.json").read_text())["script"]
            result["topic"] = f"{item['title']} · {item['cast']} · {item['edit']}"
        shutil.copyfile(folder / "short.mp4", STATE / f"{key}.mp4")
        write(key, **result, stage="qc", finished=int(time.time()))


def send_draft(idea):
    allowed = ("PATH","LANG","LLM_PROVIDER","LLM_MODEL","GEMINI_API_KEY","GEMINI_FALLBACK_MODEL",
               "OPENBLAS_NUM_THREADS")
    env = {k:os.environ[k] for k in allowed if k in os.environ}
    with tempfile.TemporaryDirectory() as tmp:
        output = subprocess.check_output([sys.executable,str(HERE/"ig_agent.py")],input=idea,
                                         env=env,cwd=tmp,stderr=subprocess.DEVNULL,text=True,timeout=150)
    result = json.loads(output)
    scripted.parse(result["command"],datetime.now(IST))
    chat = os.environ["TELEGRAM_CHAT_ID"]
    delivery.telegram("sendMessage",chat_id=chat,text=result["report"]+
                      "\n\nDraft only. Edit the part and IST time in the next message, then send it back to render.")
    delivery.telegram("sendMessage",chat_id=chat,text=result["command"])


def process(key):
    try:
        job = lookup(key)
        if key.startswith("draft-"):
            write(key,stage="writing")
            send_draft(job["topic"])
            write(key,status="drafted",finished=int(time.time()))
            return
        if job["status"] == "approved" and LIVE:
            if key.startswith(("chintu-","script-")):
                if not release_window(job, int(time.time())):
                    write(key, status="expired")
                    return
            elif key.startswith(("evening-","early-")):
                now = datetime.now(IST)
                if key[-10:]!=now.date().isoformat() or (now.hour<19 and job["stage"]!="immediate"):
                    raise ValueError("Outside approved evening")
            elif job["stage"] == "advance":
                now = datetime.now(IST)
                if now.hour < 8 or key != "daily-"+now.date().isoformat():
                    raise ValueError("Outside approved day")
            else:
                write(key, stage="instagram")
            with review_storage.master(job,STATE) as video:
                delivery.publish(job, video, write)
            return
        timed = key.startswith("script-")
        if timed and time.time()>=job["scheduled_at"]:
            write(key,status="expired")
            delivery.notify("Missed the slot before rendering. Send a later time: "+job["topic"])
            return
        if job["status"] != "tested":
            with database() as db:
                if bulk.paused(db) and ensemble.marvel_job(job):
                    db.execute("UPDATE jobs SET status='paused',stage='marvel' WHERE id=?",(key,))
                    return
            review_storage.reserve(STATE,database)
            try:
                render(job)
            except ensemble.MissingCast:
                with database() as db:
                    waiting=db.execute("""UPDATE jobs SET status='needs_art',stage='casting'
                                          WHERE id=? AND status='rendering'""",(key,)).rowcount
                if waiting and LIVE:
                    delivery.notify(job["topic"]+" · Cast locked. On hold.\n"+ensemble.hashtags(json.loads(job["script"])))
                return
        if LIVE and not key.startswith("sample-"):
            if lookup(key)["status"]=="paused":
                return
            if timed:
                if time.time()>=job["scheduled_at"]:
                    write(key,status="expired")
                    delivery.notify("Render missed its review window. Send a later time: "+job["topic"])
                    return
                write(key, stage="schedule")
                delivery.reserve_wake(job["scheduled_at"])
            with database() as db:
                if not db.execute("UPDATE jobs SET stage='preview' WHERE id=? AND status!='paused'",(key,)).rowcount:
                    return
            msg = delivery.preview(lookup(key), STATE / f"{key}.mp4")
            write(key, status="offered" if key.startswith(("evening-","script-")) else "waiting",
                  message=msg["message_id"], deadline=job["scheduled_at"] if timed else msg["date"] + 5400)
        else:
            write(key, status="tested")
    except Exception as exc:
        status = lookup(key)["status"]
        if status=="paused":
            return
        print("job error", key, type(exc).__name__)
        if status == "publishing":
            write(key, status="uncertain")
            delivery.notify("Check Instagram before retrying. Publish result unknown: " + key)
        elif status != "posted":
            write(key, status="failed", finished=int(time.time()))
            if key.startswith("draft-"):
                delivery.notify("Draft failed. Try /draft again with one concrete situation and a detail like a number or name.")
            elif LIVE and not key.startswith("sample-"):
                delivery.notify("Reel failed at " + (lookup(key)["stage"] or "start") + ": " + key)
    finally:
        try:
            if lookup(key)["status"] in ("posted", "failed", "rejected", "expired","paused"):
                (STATE / f"{key}.mp4").unlink(missing_ok=True)
        finally:
            LOCK.release()
        if LIVE:
            dispatch()


def dispatch():
    if not LOCK.acquire(blocking=False):
        return
    started = False
    try:
        expire()
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM jobs WHERE status IN ('approved','publishing')").fetchone():
                return
            # Reserve the full series immediately but render only the next 72 hours.
            # Approved releases always preempt the next unstarted render.
            job = db.execute("""SELECT id,part,status FROM jobs WHERE status IN ('queued','ready')
                                AND (id NOT LIKE 'script-bulk-%' OR scheduled_at<=unixepoch()+259200)
                                AND (id LIKE 'script-%' OR id LIKE 'draft-%' OR
                                 (status='ready' AND (id LIKE 'early-%' OR id LIKE 'evening-%'
                                  OR id LIKE 'burst-%' OR id LIKE 'chintu-%'))
                                 OR NOT EXISTS(SELECT 1 FROM jobs WHERE status='waiting'))
                                ORDER BY status='ready' DESC,id LIKE 'script-bulk-%',
                                CASE WHEN id LIKE 'script-bulk-%' THEN scheduled_at ELSE created END,rowid LIMIT 1""").fetchone()
            if not job:
                return
            key = job["id"]
            if job["status"] == "ready":
                db.execute("UPDATE jobs SET status='approved' WHERE id=?", (key,))
            elif job["part"] and key.startswith("daily-"):
                # A previous queued day may have failed since this date was reserved.
                # Only delivered previews determine the next script at render time.
                slot = series_slot(include_pending=False)
                db.execute("UPDATE jobs SET series_no=?,part=?,topic=? WHERE id=?",
                           (slot["series_no"],slot["part"],episode_title(slot),key))
            if job["status"] == "queued":
                db.execute("UPDATE jobs SET status='rendering' WHERE id=?", (key,))
        threading.Thread(target=process, args=(key,), daemon=True).start()
        started = True
    finally:
        if not started:
            LOCK.release()


def enqueue(key, data):
    topic = data["topic"].strip()
    if not 1 <= len(topic) <= 600:
        raise ValueError("Invalid topic")
    duration = min(60, max(15, int(data.get("duration", 30))))
    style = data.get("style", "explainer")
    voice = data.get("voice", "hi-IN-MadhurNeural")
    if style not in ("explainer", "facts", "story", "listicle", "myth", "quiz", "motivational"):
        raise ValueError("Invalid style")
    if voice not in ("hi-IN-MadhurNeural", "hi-IN-SwaraNeural"):
        raise ValueError("Invalid voice")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM jobs WHERE id=?", (key,)).fetchone():
            return 200, {"id": key, "duplicate": True}
        if key.startswith("script-") and data.get("script") and data.get("scheduled_at"):
            bulk.validate_slot(db,data,datetime.now(IST))
        if bulk.paused(db) and ensemble.marvel_job(dict(id=key,topic=topic,script=data.get("script"))):
            raise ValueError("Marvel rendering is paused. Use /marvel resume when ready to import a new batch.")
        if not LIVE:
            if LOCK.locked():
                return 409, {"error": "busy"}
            for row in db.execute("SELECT id FROM jobs WHERE status='tested'"):
                (STATE / f"{row['id']}.mp4").unlink(missing_ok=True)
        requested = data.get("edit")
        if not requested and (key.startswith(("manual-","tale-")) or data.get("script")):
            selection = db.execute("DELETE FROM next_edit WHERE id=1 RETURNING edit").fetchone()
            if selection:
                requested=selection[0]
        edit = None if key.startswith(("draft-","script-inside-",creator_hour.PREFIX)) else stories.choose_edit(db,key,requested)
        db.execute("""INSERT INTO jobs(id,topic,duration,voice,style,status,created,series_no,part,script,scheduled_at,edit)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (key,topic,duration,voice,style,"queued",int(time.time()),
                          data.get("series_no"),data.get("part"),data.get("script"),data.get("scheduled_at"),edit))
        if data.get("script"):
            item=json.loads(data["script"])
            if ensemble.missing_cast(item):
                db.execute("UPDATE jobs SET status='needs_art',stage='casting',caption=? WHERE id=?",
                           (ensemble.caption(topic,item),key))
    dispatch()
    return 202, {"id": key}


def review_test(key):
    # Send a previously checked staging render through the same approval gate as a daily job.
    if not LOCK.acquire(blocking=False):
        return 409, {}
    dispatched = False
    try:
        job = lookup(key)
        if not key.startswith("test-") or not job or job["status"] != "tested" or job["message"] or not (STATE / f"{key}.mp4").exists():
            return 409, {}
        with database() as db:
            if db.execute("SELECT 1 FROM jobs WHERE status IN ('waiting','approved','publishing')").fetchone():
                return 409, {}
        threading.Thread(target=process, args=(key,), daemon=True).start()
        dispatched = True
        return 202, {"id": key}
    finally:
        if not dispatched:
            LOCK.release()


def series_sample():
    """Only render the launch episode, privately, without consuming a scheduled slot."""
    if not LOCK.acquire(blocking=False):
        return 409, {"error":"busy"}
    started = False
    try:
        key = "sample-trip-1"
        with database() as db:
            if db.execute("SELECT 1 FROM jobs WHERE status IN ('waiting','approved','publishing')").fetchone():
                return 409, {"error":"busy"}
            if lookup(key):
                return 200, {"id":key, "duplicate":True}
            db.execute("""INSERT INTO jobs(id,topic,duration,voice,style,status,created,series_no,part)
                       VALUES(?,?,?,?,?,?,?,?,?)""", (key,"AI Trip Club · Render test",18,"hi-IN-MadhurNeural",
                                                    "explainer","rendering",int(time.time()),0,1))
        threading.Thread(target=process,args=(key,),daemon=True).start()
        started = True
        return 202, {"id":key}
    finally:
        if not started:
            LOCK.release()


def expire():
    with database() as db:
        advance.expire(db,STATE)
        now = int(time.time())
        rows = db.execute("""UPDATE jobs SET status='expired'
                            WHERE (status IN ('waiting','offered') AND deadline<=?)
                            OR ((id LIKE 'chintu-%' OR id LIKE 'script-%') AND status IN ('scheduled','ready')
                                AND COALESCE(scheduled_at+3600,deadline)<=?) RETURNING id""",
                          (now,now)).fetchall()
    for row in rows:
        (STATE / (row["id"] + ".mp4")).unlink(missing_ok=True)
        if LIVE and not row["id"].startswith(("early-","burst-")):
            delivery.notify("Approval expired. Nothing posted: " + row["id"])


def series_slot(include_pending=True):
    # Failed renders do not consume a part; reviews, including rejected ones, do.
    with database() as db:
        n = db.execute("""SELECT COUNT(*) FROM jobs WHERE part IS NOT NULL AND id LIKE 'daily-%'
                          AND (message IS NOT NULL OR (? AND status IN ('queued','rendering')))""",
                       (include_pending,)).fetchone()[0]
    number, offset = divmod(n,5)
    name, theme, _ = episodes.concept(number)
    return {"series_no":number,"part":offset+1,"name":name,"theme":theme}


def episode_title(slot):
    return f"{slot['name']} · Part {slot['part']}/5"


def evening_slot(now=None):
    today=(now or datetime.now(IST)).date().isoformat()
    with database() as db:
        n=db.execute("""SELECT COALESCE(MAX((-series_no-1)*5+part),0) FROM jobs
            WHERE series_no<0 AND substr(id,-10)<=? AND
            ((id LIKE 'early-%' AND decision IS NOT NULL) OR
             (id LIKE 'evening-%' AND (message IS NOT NULL OR status IN ('queued','rendering'))))""",
                     (today,)).fetchone()[0]
    number,offset=divmod(n,5)
    number=-1-number
    name,theme,_=episodes.concept(number)
    return dict(series_no=number,part=offset+1,name=name,theme=theme)


def evening(now=None):
    """18:30 IST preview, 19:00 release. Both wakes have duplicate-safe retries."""
    now=now or datetime.now(IST)
    if (now.hour,now.minute)<(18,30):
        return 200,{"early":True}
    day=now.date().isoformat()
    key="evening-"+day
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT id,status FROM jobs WHERE id=? OR
                       (id=? AND (decision IS NOT NULL OR (status='offered' AND deadline>?)))""",
                       (key,"early-"+day,int(now.timestamp()))).fetchone()
        if row:
            if now.hour<19 or row["status"] not in ("scheduled","ready"):
                return 200,{"id":row["id"],"duplicate":True}
            if row["status"]=="scheduled":
                db.execute("UPDATE jobs SET status='ready' WHERE id=? AND decision='approve'",(row["id"],))
    if row:
        dispatch()
        return 202,{"id":row["id"]}
    slot=evening_slot(now)
    return enqueue(key,dict(slot,topic=episode_title(slot),duration=18))


def evening_preview(part, day, digest, stream, size):
    """Stage a locally QC'd launch master privately. Never import any approval."""
    now=datetime.now(IST)
    if (not 1<=part<=5 or day!=(now.date()+timedelta(days=part-1)).isoformat()
            or (now.hour,now.minute)>=(18,30) or not 0<size<20_000_000):
        return 400,{}
    key="early-"+day
    if not LOCK.acquire(blocking=False):
        return 409,{"error":"busy"}
    video=STATE/(key+".mp4")
    try:
        if lookup(key):
            return 200,{"id":key,"duplicate":True}
        if lookup("evening-"+day):
            return 409,{}
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"master.mp4"
            with src.open("wb") as dst:
                while size:
                    chunk=stream.read(min(131072,size))
                    if not chunk:
                        raise ValueError("Incomplete upload")
                    dst.write(chunk)
                    size-=len(chunk)
            delivery.verify({"digest":digest},src)
            item=evenings.RESCUE[part-1]
            title=episodes.concept(-1)[0]
            result=inspect_video(src,episodes.caption(title,part,item),True)
            shutil.copyfile(src,video)
        msg=delivery.preview(dict(result,id=key),video)
        with database() as db:
            db.execute("""INSERT INTO jobs(id,topic,series_no,part,status,created,stage,caption,digest,
                        bytes,seconds,message,deadline) VALUES(?,?,-1,?,'offered',?,'preview',?,?,?,?,?,?)""",
                       (key,episode_title({"name":title,"part":part}),part,int(now.timestamp()),
                        result["caption"],digest,result["bytes"],result["seconds"],msg["message_id"],msg["date"]+5400))
        return 201,{"id":key,"message":msg["message_id"],"buttons":bool(msg.get("reply_markup"))}
    finally:
        LOCK.release()
        dispatch()


def decide_evening(key,action,message,now=None):
    now=now or datetime.now(IST)
    day=key[-10:]
    today=now.date().isoformat()
    if action not in ("approve","reject","now") or day<today or (
            action=="now" and (day!=today or not key.startswith("early-"))):
        return "Invalid evening action"
    immediate=action=="now" or (day==today and now.hour>=19)
    status="rejected" if action=="reject" else "ready" if immediate else "scheduled"
    with database() as db:
        claimed=db.execute("""UPDATE jobs SET decision=?,status=?,stage=?
                           WHERE id=? AND status='offered' AND message=? AND deadline>?
                           RETURNING part""",("reject" if action=="reject" else "approve",status,
                           "immediate" if action=="now" else "evening",key,message,int(now.timestamp()))).fetchone()
    if not claimed:
        return "This preview is no longer active"
    if status=="rejected":
        (STATE/(key+".mp4")).unlink(missing_ok=True)
        return "Evening Reel rejected. Nothing will be posted."
    if immediate:
        dispatch()
        return "Evening Reel approved. Publishing now."
    return f"Evening Reel scheduled for {day} at 7 PM IST."


def burst_when(day, part):
    base=datetime.fromisoformat(day).replace(hour=18,minute=0,second=0,microsecond=0,tzinfo=IST)
    return base+timedelta(minutes=30*(part-1))


def burst_parts():
    return len(burst.BURST)


def burst_preview(part, day, digest, stream, size):
    """Upload one checked rapid master and send its private Telegram review card."""
    now=datetime.now(IST)
    if (not 1<=part<=burst_parts() or day!=now.date().isoformat()
            or now>=burst_when(day,part) or not 0<size<25_000_000):
        return 400,{}
    key=f"burst-{day}-p{part}"
    return offer_master(key,part,digest,stream,size,now,int(burst_when(day,part).timestamp()))


def chintu_preview(part, day, digest, stream, size, renew=False):
    """Use one immutable launch calendar per season, even if uploads are retried."""
    now = datetime.now(IST)
    if not 1<=part<=chintu.TOTAL or not 0<size<40_000_000:
        return 400, {}
    first = lookup("chintu-s1-p1")
    launch = datetime.fromtimestamp(first["created"],IST) if first else now
    if day!=launch.date().isoformat() or (part!=1 and not first):
        return 409, {"error":"Check launch date and upload Episode 1 first"}
    when = launch.replace(hour=17,minute=0,second=0,microsecond=0)+timedelta(days=part-1)
    if renew:
        if part!=1 or not first or now>=when+timedelta(days=1):
            return 409, {"error":"Outside launch review window"}
        expire()
        previous = lookup("chintu-s1-p1")
        if (previous["status"]!="expired" or previous["digest"]!=digest or previous["decision"]
                or previous["container"] or previous["media"]):
            return 409, {"error":"Only an unanswered, expired launch can be reviewed again"}
        return offer_master("chintu-s1-p1-renew",1,digest,stream,size,now,None)
    if part!=1 and now>=when:
        return 400, {}
    return offer_master(f"chintu-s1-p{part}",part,digest,stream,size,now,
                        None if part==1 else int(when.timestamp()))


def script_preview(metadata,digest,stream,size):
    """Send an externally rendered script through the same timed approval gate."""
    now = datetime.now(IST)
    when = scripted.slot(metadata["when"],now)
    title, caption = metadata["title"], metadata["caption"]
    if (not 0<size<40_000_000 or not re.fullmatch("[a-f0-9]{64}",digest)
            or not 1<=len(title)<=55 or not scripted.english(title) or not 1<=len(caption)<=650):
        return 400,{}
    if metadata.get("creator_hour"):
        slot=datetime.fromtimestamp(when,IST)
        number=creator_hour.index(slot)
        if number>=len(creator_hour.LAUNCH):
            return 400,{}
        item=creator_hour.write(number)
        if title!=item["title"] or caption!=item["caption"]:
            return 400,{}
        return offer_master(creator_hour.identity(slot),number+1,digest,stream,size,now,when,item)
    if metadata.get("inside"):
        slot = datetime.fromtimestamp(when,IST)
        if not inside.START<=slot.date()<inside.AUTO or (slot.hour,slot.minute)!=(11,45):
            return 400,{}
        item = inside.write(slot.date())
        if title!=item["title"] or caption!=item["caption"]:
            return 400,{}
        return offer_master("script-inside-"+slot.date().isoformat(),item["index"]+1,
                            digest,stream,size,now,when,item)
    if metadata.get("anthology"):
        slot = datetime.fromtimestamp(when,IST)
        film = stories.launch(slot.date())
        if (not film or (slot.hour,slot.minute)!=(15,0) or title!=film["title"] or caption!=film["caption"]):
            return 400,{}
        key = "script-story-"+slot.date().isoformat()
        return offer_master(key,1,digest,stream,size,now,when,film)
    return offer_master("script-master-"+digest[:32],1,digest,stream,size,now,when,
                        dict(title=title,caption=caption))


def restore_draft(key,message,digest,names):
    """Recover text only from a rejected legacy recast; never transfer its decision or media."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        job=db.execute("""SELECT j.* FROM jobs j JOIN script_batches b ON b.id='held-'||j.id
                          WHERE j.id=? AND j.message=? AND b.status='original' AND j.status='rejected'
                          AND j.decision='reject' AND j.digest=? AND j.container IS NULL AND j.media IS NULL""",
                       (key,message,digest)).fetchone()
        if not job or db.execute("SELECT 1 FROM jobs WHERE id=?",(key+"-restored",)).fetchone():
            return 409,{}
        item=json.loads(job["script"])
        if (not names or not set(names)<=set(item["cast"]) or not set(names.values())<=ensemble.ALIASES.keys()
                or len(set(names.values()))!=len(names) or set(names.values()).intersection(item["cast"])):
            return 400,{}
        pattern=re.compile(r"(?<!\w)(?:"+"|".join(map(re.escape,names))+r")(?!\w)")
        def restore(text):
            return pattern.sub(lambda m:names[m[0]],text) if text else text
        item["title"]=restore(item["title"])
        item["cast"]={names.get(n,n):"" if n in names else restore(d) for n,d in item["cast"].items()}
        item["lines"]=[[names.get(n,n),restore(t),restore(s)] for n,t,s in item["lines"]]
        item["addresses"]=[names.get(n,n) for n in item["addresses"]]
        item["directions"]=[dict(d,text=restore(d["text"])) for d in item["directions"]]
        # Older parsers sometimes created a fourth actor for a reply like
        # "Kid, ..." even though it addressed the previous speaker.
        if (item["cast"].get("Kid")=="" and not any(line[0]=="Kid" for line in item["lines"])
                and not any(re.search(r"\bKid\b",d["text"]) for d in item["directions"])):
            for i,target in enumerate(item["addresses"]):
                if i and target=="Kid" and item["lines"][i][1].startswith("Kid,") and item["lines"][i-1][0] in item["cast"]:
                    item["addresses"][i]=item["lines"][i-1][0]
            if "Kid" not in item["addresses"]:
                del item["cast"]["Kid"]
        topic=restore(job["topic"])
        db.execute("""INSERT INTO jobs(id,topic,duration,voice,style,status,created,part,script,scheduled_at,edit,caption,stage)
                      VALUES(?,?,?,?,?,'paused',unixepoch(),?,?,?,?,?,'restored')""",
                   (key+"-restored",topic,job["duration"],job["voice"],job["style"],job["part"],
                    json.dumps(item,ensure_ascii=False),job["scheduled_at"],job["edit"],ensemble.caption(topic,item)))
    return 201,{"id":key+"-restored","status":"paused"}


def script_part_rows(part, scheduled_at):
    """Read Part entries for one slot without changing jobs."""
    if not isinstance(part,int) or part<1 or not isinstance(scheduled_at,int):
        return 400,{}
    with database() as db:
        rows=db.execute("""SELECT id,topic,status,created,message FROM jobs WHERE id LIKE 'script-%'
                           AND part=? AND scheduled_at=? ORDER BY created,id""",(part,scheduled_at)).fetchall()
    return 200,{"rows":[dict(row) for row in rows]}


def delete_script_part(part, scheduled_at, before):
    """Remove older unpublished Part rows on one slot while preserving approved media and newer submissions."""
    if (not isinstance(part,int) or part<1 or not isinstance(scheduled_at,int)
            or not isinstance(before,int) or before<=0):
        return 400,{}
    safe={"rejected","paused","failed","expired","withdrawn","interrupted","needs_art"}
    deleted, kept = [], []
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        rows=db.execute("""SELECT id,topic,status,created FROM jobs WHERE id LIKE 'script-%' AND part=?
                           AND scheduled_at=? AND script IS NOT NULL AND COALESCE(created,0)<? ORDER BY created,id""",
                        (part,scheduled_at,before)).fetchall()
        for row in rows:
            if row["status"] not in safe:
                kept.append(dict(row))
                continue
            db.execute("DELETE FROM jobs WHERE id=? AND status=?",(row["id"],row["status"]))
            db.execute("DELETE FROM script_batches WHERE id=?",("held-"+row["id"],))
            deleted.append(dict(row))
    return 200,{"deleted":deleted,"kept":kept}


def withdraw_master(key, message):
    """Withdraw only an undecided uploaded preview, matched to its review card."""
    if not re.fullmatch(r"script-master-[a-f0-9]{32}",key):
        return 400,{}
    with database() as db:
        match=db.execute("""UPDATE jobs SET status='withdrawn' WHERE id=? AND message=?
                            AND status='offered' AND decision IS NULL RETURNING id""",
                         (key,message)).fetchone()
    if not match:
        return 409,{}
    (STATE/(key+".mp4")).unlink(missing_ok=True)
    return 200,{"id":key,"withdrawn":True}


def offer_master(key,part,digest,stream,size,now,scheduled,custom=None):
    comedy = key.startswith("chintu-")
    if not LOCK.acquire(blocking=False):
        return 409,{"error":"busy"}
    video=STATE/(key+".mp4")
    stored=False
    try:
        existing=lookup(key)
        if existing:
            return 200,{"id":key,"duplicate":True,"status":existing["status"]}
        review_storage.reserve(STATE,database)
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"master.mp4"
            with src.open("wb") as dst:
                while size:
                    chunk=stream.read(min(131072,size))
                    if not chunk:
                        raise ValueError("Incomplete upload")
                    dst.write(chunk)
                    size-=len(chunk)
            delivery.verify({"digest":digest},src)
            if custom:
                item, total, name, stage = custom, 1, custom["title"], "script"
                duration_range = (29.95,30.08) if key.startswith("script-inside-") else (3,60)
                if key.startswith(creator_hour.PREFIX):
                    duration_range=(31.95,40.08)
                result = inspect_video(src,custom["caption"],True,duration_range=duration_range)
                caption = result["caption"]
                delivery.reserve_wake(scheduled)
            elif comedy:
                item, total, name, stage = chintu.EPISODES[part-1], chintu.TOTAL, chintu.NAME, "chintu"
                caption = chintu.caption(part)
                result = inspect_video(src,caption,True,duration_range=(20,25))
            else:
                item, total, name, stage = burst.BURST[part-1], burst_parts(), burst.NAME, "burst"
                caption=burst.caption(part,item)
                result=inspect_video(src,caption,True)
                if abs(float(result["seconds"])-20.0)>.25:
                    raise ValueError("Expected 20 seconds")
            stored=True
            shutil.copyfile(src,video)
        deadline=scheduled
        if scheduled is None:
            midnight = now.replace(hour=0,minute=0,second=0,microsecond=0)+timedelta(days=1)
            deadline = int(min(now+timedelta(minutes=90),midnight).timestamp())
        edit = custom.get("edit") if custom else None
        topic = f"{name} · {custom['cast']} · {edit}" if edit else f"{name} · Part {part}/{total}"
        if key.startswith("script-inside-"):
            topic, total = custom["topic"], 7
        elif key.startswith(creator_hour.PREFIX):
            topic = "Creator Hour · "+name
        msg=delivery.preview(dict(result,id=key,caption=caption,part=part,total=total,topic=topic,edit=edit,
                                  title=item["title"],burst_at=scheduled,scheduled_at=scheduled,deadline=deadline),video)
        with database() as db:
            db.execute("""INSERT INTO jobs(id,topic,series_no,part,status,created,stage,caption,digest,
                        bytes,seconds,message,deadline,scheduled_at,edit) VALUES(?,?,0,?,'offered',?,?,?,?,?,?,?,?,?,?)""",
                       (key,topic,part,int(now.timestamp()),stage,caption,
                        result["digest"],result["bytes"],result["seconds"],msg["message_id"],deadline,scheduled,edit))
        return 201,{"id":key,"part":part,"message":msg["message_id"],"scheduled_at":scheduled,
                    "deadline":deadline,"buttons":bool(msg.get("reply_markup"))}
    except Exception:
        if stored and not lookup(key):
            video.unlink(missing_ok=True)
        raise
    finally:
        LOCK.release()
        dispatch()


def release_window(job, timestamp):
    if job["id"].startswith("chintu-") and job["part"]==1:
        return job["scheduled_at"] is None and timestamp<job["deadline"]
    slot = job["scheduled_at"]
    return slot is not None and slot<=timestamp<slot+3600


def decide_timed(key, action, message):
    if action not in ("approve","reject"):
        return "Unknown action"
    with database() as db:
        row = db.execute("""UPDATE jobs SET decision=?,
                         status=CASE WHEN ?='reject' THEN 'rejected'
                                     WHEN id IN ('chintu-s1-p1','chintu-s1-p1-renew') THEN 'ready' ELSE 'scheduled' END
                         WHERE id=? AND status='offered' AND message=? AND deadline>?
                         RETURNING part,scheduled_at""",
                         (action,action,key,message,int(time.time()))).fetchone()
    if not row:
        return "This preview is no longer active"
    prefix = ("Script · Part " if key.startswith("script-") else "Chintu & Bot · Ep ")+str(row["part"])+" "
    if key.startswith(creator_hour.PREFIX):
        prefix="Creator Hour · "
    if action=="reject":
        (STATE/(key+".mp4")).unlink(missing_ok=True)
        return prefix+"rejected. Nothing will be posted."
    if key in ("chintu-s1-p1","chintu-s1-p1-renew"):
        dispatch()
        return prefix+"approved for immediate publication."
    date = datetime.fromtimestamp(row["scheduled_at"],IST).strftime("%d %b, %H:%M")
    return prefix+f"scheduled for {date} IST."


def timed_release(pattern):
    now = int(time.time())
    with database() as db:
        rows = db.execute("""UPDATE jobs SET status='ready' WHERE id LIKE ?
                          AND decision='approve' AND message IS NOT NULL
                          AND status IN ('scheduled','ready') AND scheduled_at<=? AND scheduled_at>?
                          RETURNING id""",(pattern,now,now-3600)).fetchall()
    dispatch()
    return (202,dict(rows[0])) if rows else (200,{})


def chintu_release():
    return timed_release("chintu-s1-p%")


def story_daily(now=None):
    """One dated slot. Uploads, cron retries and restarts share the same id."""
    now=now or datetime.now(IST)
    day=now.date()
    if day<stories.START or not 11<=now.hour<15:
        return 200,{"outside_window":True}
    slot=now.replace(hour=15,minute=0,second=0,microsecond=0)
    film=stories.launch(day)
    return enqueue("script-story-"+day.isoformat(),dict(topic=film["title"] if film else stories.brief(day),
                   duration=22,part=1,scheduled_at=int(slot.timestamp()),style="story",
                   edit=stories.daily_style(day)))


def hourly(now=None):
    """Give any due timed releases priority before starting new work."""
    now = now or datetime.now(IST)
    timed_release("script-%")
    try:
        review_storage.cleanup(database)
    except delivery.requests.RequestException:
        print("Private storage cleanup deferred")
    _,studio=inside_daily(now)
    _,story=story_daily(now)
    return 200,{"story":story,"inside":studio,"creator_hour":creator_queue(now)}


def creator_queue(now):
    """Fill upcoming :30 slots, including midnight, without renewing a reviewed video."""
    queued=[]
    for slot in creator_hour.slots(now):
        with database() as db:
            if db.execute("""SELECT 1 FROM jobs WHERE (id LIKE 'script-master-%' OR script IS NOT NULL)
                           AND scheduled_at=? AND status NOT IN ('withdrawn','rejected','expired','failed','paused')""",
                          (int(slot.timestamp()),)).fetchone():
                continue
        number=creator_hour.index(slot)
        key=creator_hour.identity(slot)
        title=(creator_hour.write(number)["title"] if number<len(creator_hour.LAUNCH)+len(creator_hour.LESSONS)
               else f"Tip {number+1}")
        if retry_unseen(key):
            queued.append(key)
            continue
        code,_=enqueue(key,dict(topic="Creator Hour · "+title,duration=37,part=number+1,
                                scheduled_at=int(slot.timestamp()),voice="hi-IN-SwaraNeural"))
        if code==202:
            queued.append(key)
    return queued


def inside_daily(now):
    """Prepare tomorrow at 20:45 IST, with overnight/morning catch-up checks."""
    if 10<=now.hour<20 or now.hour==7:
        return 200,{"outside_window":True}
    slot=now.replace(hour=11,minute=45,second=0,microsecond=0)
    if now.hour>=20:
        slot+=timedelta(days=1)
    day=slot.date()
    if day<inside.AUTO:
        return 200,{"launch_week":True}
    plan=inside.episode(day)
    key="script-inside-"+day.isoformat()
    if retry_unseen(key):
        return 202,{"id":key,"retry":True}
    return enqueue(key,dict(topic=plan["topic"],duration=30,part=plan["index"]+1,
                            scheduled_at=int(slot.timestamp()),style="explainer"))


def retry_unseen(key):
    # Retry only a pre-review failure. Never replace a reviewed or published master.
    with database() as db:
        retry = db.execute("""UPDATE jobs SET status='queued',stage='retry'
                WHERE id=? AND status IN ('interrupted','failed') AND message IS NULL
                AND decision IS NULL AND container IS NULL AND media IS NULL
                AND COALESCE(stage,'') NOT IN ('preview','instagram') RETURNING id""",(key,)).fetchone()
    if retry:
        dispatch()
    return bool(retry)


def decide_burst(key, action, message, now=None):
    now=now or datetime.now(IST)
    if action not in ("approve","reject"):
        return "Unknown action"
    status="scheduled" if action=="approve" else "rejected"
    with database() as db:
        claimed=db.execute("""UPDATE jobs SET decision=?,status=?,stage='burst'
                           WHERE id=? AND status='offered' AND message=? AND deadline>?
                           RETURNING part,scheduled_at""",
                           ("approve" if action=="approve" else "reject",status,key,message,
                            int(now.timestamp()))).fetchone()
    if not claimed:
        return "This Burst preview is no longer active"
    if status=="rejected":
        (STATE/(key+".mp4")).unlink(missing_ok=True)
        return "Burst Reel rejected. Nothing will be posted for this part."
    when=datetime.fromtimestamp(claimed["scheduled_at"],IST).strftime("%I:%M %p").lstrip("0")
    return f"Burst Reel approved for {when} IST."


def burst_all(day, action, now=None):
    now=now or datetime.now(IST)
    if day!=now.date().isoformat() or action not in ("approve","reject"):
        return "This Burst batch is no longer active"
    status="scheduled" if action=="approve" else "rejected"
    decision="approve" if action=="approve" else "reject"
    with database() as db:
        rows=db.execute("""UPDATE jobs SET decision=?,status=?,stage='burst'
                           WHERE id LIKE ? AND status='offered' AND deadline>?
                           RETURNING id""",(decision,status,f"burst-{day}-p%",int(now.timestamp()))).fetchall()
    if not rows:
        return "No Burst previews are waiting."
    if status=="rejected":
        for row in rows:
            (STATE/(row["id"]+".mp4")).unlink(missing_ok=True)
        return f"Burst Reels rejected. Nothing will be posted for {len(rows)} parts."
    first=burst_when(day,1).strftime("%I:%M %p").lstrip("0")
    return (f"Burst approved: {len(rows)} parts scheduled tonight every 30 minutes "
            f"from {first} IST. First release {first}.")


def burst_retime(day, now=None):
    """Move today's pending rapid parts to the current 6 PM start and refresh their cards."""
    now=now or datetime.now(IST)
    if day!=now.date().isoformat():
        return 400,{}
    if not LOCK.acquire(blocking=False):
        return 409,{"error":"busy"}
    edits=[]
    try:
        with database() as db:
            rows=db.execute("""SELECT id,part,status,message,caption,seconds,deadline,scheduled_at
                               FROM jobs WHERE id LIKE ? AND status IN ('offered','scheduled','ready')
                               ORDER BY part""",(f"burst-{day}-p%",)).fetchall()
            for row in rows:
                scheduled=int(burst_when(day,row["part"]).timestamp())
                db.execute("UPDATE jobs SET scheduled_at=?,deadline=? WHERE id=?",
                           (scheduled,scheduled,row["id"]))
                if row["status"]=="offered" and row["message"]:
                    edits.append((row["message"],dict(id=row["id"],part=row["part"],
                                 total=burst_parts(),caption=row["caption"],seconds=row["seconds"],
                                 burst_at=scheduled,deadline=scheduled)))
    finally:
        LOCK.release()
    for message,job in edits:
        caption,buttons=delivery.burst_card(job)
        try:
            delivery.telegram("editMessageCaption",chat_id=os.environ["TELEGRAM_CHAT_ID"],
                              message_id=message,caption=caption,
                              reply_markup=json.dumps({"inline_keyboard":buttons}))
        except delivery.requests.RequestException:
            pass
    first=burst_when(day,1).strftime("%I:%M %p").lstrip("0")
    return 200,{"day":day,"updated":[job["id"] for _,job in edits],
                "first":first}


def burst_release(now=None):
    now=now or datetime.now(IST)
    day=now.date().isoformat()
    due=int(now.timestamp())
    with database() as db:
        row=db.execute("""SELECT id,status FROM jobs WHERE id LIKE ? AND decision='approve'
                          AND status IN ('scheduled','ready') AND scheduled_at IS NOT NULL
                          AND scheduled_at<=? ORDER BY scheduled_at,part LIMIT 1""",
                       (f"burst-{day}-p%",due)).fetchone()
        if not row:
            return 200,{}
        if row["status"]=="scheduled":
            db.execute("UPDATE jobs SET status='ready' WHERE id=? AND status='scheduled'",(row["id"],))
    dispatch()
    return 202,{"id":row["id"]}


def daily(now=None):
    now = now or datetime.now(IST)
    if now.hour < 8:
        return 200, {"early": True}
    day = now.date().isoformat()
    key = "daily-" + day
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM jobs WHERE id=?", (key,)).fetchone():
            return 200, {"id":key,"duplicate":True}
        slot = db.execute("SELECT day,claimed FROM advance WHERE run_day=?",(day,)).fetchone()
        if slot and slot["claimed"]:
            return 200, {"day":day,"already_moved":True}
        claimed = slot and advance.claim(db,STATE,slot["day"],now)
    if claimed:
        advance.media(STATE,slot["day"]).unlink(missing_ok=True)
        dispatch()
        return 202, {"id":key}
    slot = series_slot()
    return enqueue(key, dict(slot,topic=episode_title(slot),duration=18))


def move_to_today(data, now=None):
    """Operator-requested move of one already approved Reel, keeping later dates fixed."""
    now = now or datetime.now(IST)
    today = now.date().isoformat()
    day = (now.date()+timedelta(days=1)).isoformat()
    key = "daily-"+today
    if not LIVE or now.hour < 8 or data["day"] != day:
        return 409, {"error":"Wrong publication window"}
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT * FROM advance WHERE run_day=? AND message=? AND digest=?
                            AND status='scheduled' AND claimed=0""",
                         (day,data["message"],data["digest"])).fetchone()
        if not row:
            return 409, {"error":"No matching approved reservation"}
        if (db.execute("SELECT 1 FROM advance WHERE run_day=?", (today,)).fetchone() or
                db.execute("""SELECT 1 FROM jobs WHERE id=? OR status IN
                           ('waiting','rendering','approved','publishing','ready','queued')""",(key,)).fetchone()):
            return 409, {"error":"Today is occupied"}
        delivery.verify(row,advance.media(STATE,row["day"]))
        if not advance.claim(db,STATE,row["day"],now):
            return 409, {"error":"Slot already claimed"}
    advance.media(STATE,row["day"]).unlink(missing_ok=True)
    dispatch()
    return 202, {"id":key,"moved_from":day}


def decide(query):
    msg = query.get("message", {})
    owner = os.environ["TELEGRAM_CHAT_ID"]
    if str(query["from"]["id"]) != owner or str(msg.get("chat", {}).get("id")) != owner:
        return "Unauthorized"
    action, _, key = query.get("data", "").partition(":")
    if action=="batch":
        batch,_,choice=key.partition(":")
        with database() as db:
            result,payload=bulk.confirm(db,batch,msg.get("message_id"),choice,datetime.now(IST))
        if payload is not None:
            if choice=="approve":
                dispatch()
            bulk.IMPORTS.submit(bulk.followup,choice,payload)
        return result
    if key.startswith(("chintu-","script-")):
        return decide_timed(key,action,msg.get("message_id"))
    if action in ("burstall","burstskip"):
        return burst_all(key,"approve" if action=="burstall" else "reject")
    if key.startswith("burst-"):
        return decide_burst(key,action,msg.get("message_id"))
    if key.startswith(("early-","evening-")):
        return decide_evening(key,action,msg.get("message_id"))
    if action in ("book","skip"):
        with database() as db:
            return advance.decide(db,STATE,action,key,msg.get("message_id"))
    if action not in ("approve", "reject"):
        return "Unknown action"
    if not LOCK.acquire(blocking=False):
        return "Busy. Try again in a moment."
    dispatched = False
    try:
        job = lookup(key)
        if not job or job["status"] != "waiting" or job["message"] != msg.get("message_id"):
            return "This preview is no longer active"
        if time.time() >= job["deadline"]:
            write(key, status="expired")
            (STATE / f"{key}.mp4").unlink(missing_ok=True)
            return "Approval expired"
        with database() as db:
            claimed = db.execute("""UPDATE jobs SET decision=?,status=? WHERE id=? AND status='waiting'
                                 AND deadline>unixepoch() AND message=?""",
                                 (action, "approved" if action == "approve" else "rejected", key, job["message"]))
            if not claimed.rowcount:
                return "Approval expired"
        if action == "reject":
            (STATE / f"{key}.mp4").unlink(missing_ok=True)
            return "Rejected. Nothing posted."
        threading.Thread(target=process, args=(key,), daemon=True).start()
        dispatched = True
        return "Approved. Publishing to Instagram."
    finally:
        if not dispatched:
            LOCK.release()
            dispatch()


def webhook(data):
    if "callback_query" in data:
        query = data["callback_query"]
        result = decide(query)
        try:
            delivery.telegram("answerCallbackQuery", callback_query_id=query["id"], text=result)
            if query.get("data","").startswith("batch:") and result.startswith(("Queued ","Batch cancelled","Draft closed")):
                msg=query["message"]
                delivery.telegram("editMessageText",chat_id=msg["chat"]["id"],message_id=msg["message_id"],
                                  text=result,reply_markup=json.dumps({"inline_keyboard":[]}))
            elif result.startswith("Part "):
                msg = query["message"]
                delivery.telegram("editMessageText",chat_id=msg["chat"]["id"],message_id=msg["message_id"],
                                  text=msg["text"].split("\n\nApprove by ")[0]+"\n\n"+result)
            elif result.startswith("Evening Reel"):
                msg = query["message"]
                delivery.telegram("editMessageCaption",chat_id=msg["chat"]["id"],message_id=msg["message_id"],
                                  caption=msg.get("caption","").split("\n\nReview within")[0]+"\n\n"+result)
            elif result.startswith(("Burst","Chintu & Bot","Script ·","Creator Hour ·")):
                msg = query["message"]
                if msg.get("caption") is not None:
                    delivery.telegram("editMessageCaption",chat_id=msg["chat"]["id"],message_id=msg["message_id"],
                                      caption=msg.get("caption","")+"\n\n"+result,
                                      reply_markup=json.dumps({"inline_keyboard":[]}))
                else:
                    delivery.telegram("editMessageText",chat_id=msg["chat"]["id"],message_id=msg["message_id"],
                                      text=(msg.get("text","")+"\n\n"+result)[:4096],
                                      reply_markup=json.dumps({"inline_keyboard":[]}))
        except delivery.requests.RequestException:
            pass
        return
    msg = data.get("message", {})
    owner = os.environ["TELEGRAM_CHAT_ID"]
    if str(msg.get("from", {}).get("id")) != owner or str(msg.get("chat", {}).get("id")) != owner:
        return
    text = msg.get("text", "").strip().lstrip("\ufeff")
    if msg.get("caption","").startswith("/actor") or text.startswith("/actor"):
        delivery.notify("Image imports are disabled. Scripts use drawn animation and keep their named cast.")
    elif "document" in msg:
        bulk.submit(database,STATE,data["update_id"],document=msg["document"])
    elif text in ("/help","/start"):
        delivery.notify(bulk.help_text(datetime.now(IST)))
    elif text in ("/marvel","/marvel pause","/marvel resume"):
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            if text!="/marvel":
                db.execute("UPDATE render_settings SET paused=? WHERE name='marvel'",(int(text.endswith("pause")),))
            bulk.hold(db)
            held=bulk.paused(db)
        delivery.notify("Marvel rendering paused. Use /marvel resume before approving a new batch."
                        if held else "New Marvel submissions enabled. Previous paused jobs stay on hold. Send your new batch for review.")
    elif bulk.START.match(text) and bulk.START.search(text,1):
        bulk.submit(database,STATE,data["update_id"],source=text)
    elif text in ("/style","/styles","/story"):
        delivery.notify(stories.HELP)
    elif text.startswith("/style "):
        edit=text[7:].strip().lower()
        if edit not in stories.STYLES and edit!="auto":
            delivery.notify(stories.HELP)
            return
        with database() as db:
            db.execute("DELETE FROM next_edit")
            if edit!="auto":
                db.execute("INSERT INTO next_edit VALUES(1,?)",(edit,))
        delivery.notify("Automatic editing restored." if edit=="auto" else
                        f"Next custom video: {edit}. Applies once to /story, /script or /reel without an inline style.")
    elif text == "/week":
        text = ig_week.summary(week())
        while len(text)>3900:
            split = text.rindex("\n",0,3900)
            delivery.notify(text[:split])
            text = text[split+1:]
        delivery.notify(text)
    elif text=="/draft" or text.startswith("/draft "):
        idea = text[6:].strip()
        if not 1<=len(idea)<=600:
            delivery.notify("Use /draft and a short idea, e.g. /draft A missing kite brings two neighbours together.")
            return
        try:
            code, _ = enqueue(f"draft-{int(data['update_id'])}",{"topic":idea})
        except ValueError as exc:
            delivery.notify(str(exc))
            return
        if code==202:
            delivery.notify("Writing your script and scoring three hooks. This is a draft only.")
    elif text == "/status":
        with database() as db:
            upcoming = db.execute("""SELECT run_day AS day,part,status,deadline FROM advance
                                     WHERE claimed=0 AND run_day>=? ORDER BY run_day""",
                                  (datetime.now(IST).date().isoformat(),)).fetchall()
            last = db.execute("""SELECT id,topic,status,deadline,permalink,scheduled_at FROM jobs
                               WHERE status!='tested' ORDER BY rowid DESC LIMIT 8""").fetchall()
        lines = []
        for row in upcoming:
            status = row["status"]
            if status=="expired" or (status=="open" and time.time()>=row["deadline"]):
                status = "review on the day"
            lines.append(f"{advance.label(row['day'])} · Part {row['part']} · {status}")
        for row in last:
            status = row["status"]
            if status in ("waiting","offered"):
                status = ("Review by " + datetime.fromtimestamp(row["deadline"], IST).strftime("%d %b %H:%M IST")
                          if time.time() < row["deadline"] else "expired")
            when = row["id"][-10:]+" 7 PM · " if row["id"].startswith(("early-","evening-")) else ""
            if row["id"].startswith("burst-") and row["scheduled_at"]:
                when = datetime.fromtimestamp(row["scheduled_at"], IST).strftime("%I:%M %p").lstrip("0")+" IST · "
            if row["id"].startswith(("chintu-","script-")) and row["scheduled_at"]:
                when = datetime.fromtimestamp(row["scheduled_at"], IST).strftime("%d %b %H:%M IST · ")
            if status=="needs_art":
                status="cast locked · on hold"
            lines.append(f"{when}{status} · {row['topic'][:72]}" + ("\n" + row["permalink"] if row["permalink"] else ""))
        nxt = series_slot()
        pm = evening_slot()
        delivery.notify(f"8 AM IST · {nxt['name']} {nxt['part']}/5\n7 PM IST · {pm['name']} {pm['part']}/5\n\n" + "\n\n".join(lines))
    elif text=="/script":
        delivery.notify(scripted.HELP)
    elif text.startswith("/script "):
        try:
            params = scripted.parse(text,datetime.now(IST))
            key = f"script-{int(data['update_id'])}"
            code, _ = enqueue(key, params)
        except ValueError as exc:
            delivery.notify(str(exc)+"\n\n"+scripted.HELP)
            return
        if code==202:
            slot = datetime.fromtimestamp(params["scheduled_at"],IST).strftime("%d %b %Y, %H:%M")
            if lookup(key)["status"]=="needs_art":
                delivery.notify(lookup(key)["caption"]+"\n\nCast locked · on hold. No video scheduled for publication.")
                return
            delivery.notify(f"Queued {params['topic']} · {lookup(key)['edit']} for {slot} IST. Approve the video before then to publish.")
    elif text.startswith(("/story ","/reel ")):
        narrative = text.startswith("/story ")
        parts = [p.strip() for p in text.partition(" ")[2].split("|")]
        params = {"topic":parts[0],"style":"story" if narrative else "explainer","duration":22 if narrative else 30}
        for setting in parts[1:]:
            setting=setting.lower()
            if setting in ("madhur", "swara"):
                params["voice"] = "hi-IN-" + setting.title() + "Neural"
            elif setting in stories.STYLES:
                params["edit"]=setting
            elif setting.isdecimal() and len(setting)<=3:
                params["duration"] = int(setting)
            elif narrative:
                delivery.notify(stories.HELP)
                return
            else:
                params["style"] = setting
        try:
            key = ("tale-" if narrative else "manual-")+str(int(data["update_id"]))
            code, _ = enqueue(key, params)
        except ValueError as exc:
            delivery.notify(str(exc)+"\n\n"+stories.HELP)
            return
        if code == 202:
            delivery.notify(f"Queued · {lookup(key)['edit']} edit. A private video preview will follow.")
    elif text.startswith("/"):
        delivery.notify("Use /week for the IST calendar, /draft TOPIC for a script or /status for recent Reels.\n"
                        "Use /story TOPIC | comic, /styles for edit choices or /script for exact dialogue.\n"
                        "Send a topic in Hindi or English:\n"
                        "/reel How does Wi-Fi work?\nOptional: | 30 | explainer | swara")


def week():
    with database() as db:
        db.execute("BEGIN")
        return ig_week.calendar(db,datetime.now(IST))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        payload = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        self.reply(404, {})

    def do_POST(self):
        try:
            expected = "Bearer " + os.environ["CONTROL_TOKEN"]
            token = self.headers.get("Authorization", "")
            if self.path == "/telegram" and LIVE:
                expected = os.environ["WEBHOOK_TOKEN"]
                token = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if self.path in ("/daily", "/evening", "/expire", "/burst-release", "/chintu-release",
                             "/script-release", "/check-cron"):
                expected = "Bearer " + os.environ["CRON_TOKEN"]
            if not hmac.compare_digest(token.encode(), expected.encode()):
                return self.reply(403, {})
            size = int(self.headers.get("Content-Length", "0"))
            if LIVE and self.path=="/script-preview":
                try:
                    metadata = json.loads(self.headers["Script-Metadata"])
                    return self.reply(*script_preview(metadata,self.headers["Digest-Sha256"],self.rfile,size))
                except (OSError,subprocess.SubprocessError) as exc:
                    return self.reply(502,{"error":type(exc).__name__})
            if LIVE and self.path=="/evening-preview":
                try:
                    return self.reply(*evening_preview(int(self.headers["Part"]),self.headers["Day"],
                                                      self.headers["Digest-Sha256"],self.rfile,size))
                except Exception as exc:
                    return self.reply(502,{"error":type(exc).__name__})
            if LIVE and self.path in ("/burst-preview","/chintu-preview"):
                try:
                    offer = chintu_preview if self.path=="/chintu-preview" else burst_preview
                    options = {"renew": self.headers.get("Renew-Launch")=="1"} if offer==chintu_preview else {}
                    return self.reply(*offer(int(self.headers["Part"]),self.headers["Day"],
                                             self.headers["Digest-Sha256"],self.rfile,size,**options))
                except Exception as exc:
                    return self.reply(502,{"error":type(exc).__name__})
            if not 0 <= size <= (65536 if self.path=="/telegram" else 16384):
                return self.reply(413, {})
            data = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/check-cron":
                return self.reply(200, {"ready": True})
            if self.path == "/week":
                return self.reply(200, {"rows":week()})
            if LIVE and self.path == "/withdraw-master":
                return self.reply(*withdraw_master(data["id"],data["message"]))
            if LIVE and self.path == "/restore-draft":
                return self.reply(*restore_draft(data["id"],data["message"],data["digest"],data["names"]))
            if LIVE and self.path == "/script-part":
                return self.reply(*script_part_rows(data["part"],data["scheduled_at"]))
            if LIVE and self.path == "/delete-script-part":
                return self.reply(*delete_script_part(data["part"],data["scheduled_at"],data["before"]))
            if self.path == "/series-sample":
                return self.reply(*series_sample())
            if LIVE and self.path == "/move-to-today":
                return self.reply(*move_to_today(data))
            if LIVE and self.path == "/close-gap":
                with database() as db:
                    result = advance.close_gap(db,STATE,datetime.now(IST).date(),data["posted_id"])
                return self.reply(*result)
            if LIVE and self.path == "/advance":
                if not LOCK.acquire(blocking=False):
                    return self.reply(409, {"error":"busy"})
                try:
                    with database() as db:
                        result = advance.offer(db,STATE,data)
                    return self.reply(*result)
                except Exception as exc:
                    return self.reply(502,{"error":type(exc).__name__})
                finally:
                    LOCK.release()
                    dispatch()
            if self.path == "/preflight":
                try:
                    return self.reply(200, delivery.check_accounts())
                except delivery.requests.RequestException as exc:
                    return self.reply(502, {"error": type(exc).__name__})
            if LIVE and self.path == "/daily":
                return self.reply(*daily())
            if LIVE and self.path == "/evening":
                # The first evening review wake and a Creator Hour release coincide at 18:30.
                timed_release("script-hour-%")
                return self.reply(*evening())
            if LIVE and self.path == "/burst-retime":
                return self.reply(*burst_retime(data["day"]))
            if LIVE and self.path == "/burst-release":
                return self.reply(*burst_release())
            if LIVE and self.path == "/chintu-release":
                return self.reply(*chintu_release())
            if LIVE and self.path == "/script-release":
                return self.reply(*timed_release("script-%"))
            if LIVE and self.path == "/expire":
                return self.reply(*hourly())
            if LIVE and self.path == "/review-test":
                return self.reply(*review_test(data["id"]))
            if LIVE and self.path == "/telegram":
                webhook(data)
                return self.reply(200, {})
            if self.path == "/status":
                peak = Path("/sys/fs/cgroup/memory.peak")
                maximum = Path("/sys/fs/cgroup/memory.max")
                with database() as db:
                    held=bulk.paused(db)
                    casts=db.execute("""SELECT j.id,j.message,j.topic FROM jobs j JOIN script_batches b
                                        ON b.id='held-'||j.id WHERE b.status='original'
                                        AND j.status='rejected' AND j.decision='reject'""").fetchall()
                return self.reply(200, {"live": LIVE, "job": lookup(data["id"]), "next": series_slot(),
                                        "marvel_paused":held,
                                        "alternate_previews":[dict(r) for r in casts],
                                        "evening":evening_slot(),"busy": LOCK.locked(),
                                        "free":shutil.disk_usage(STATE).free,
                                        "peak": int(peak.read_text()) if peak.exists() else None,
                                        "limit": maximum.read_text().strip() if maximum.exists() else None})
            if self.path == "/test" and not LIVE:
                return self.reply(*enqueue("test-" + secrets.token_hex(8), data))
            self.reply(404, {})
        except (ValueError, KeyError, TypeError, AttributeError):
            self.reply(400, {})


def recover():
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, topic TEXT, duration INTEGER, voice TEXT, style TEXT,
            status TEXT, created INTEGER, finished INTEGER, stage TEXT, digest TEXT,
            bytes INTEGER, seconds REAL, caption TEXT, message INTEGER, deadline INTEGER,
            decision TEXT, container TEXT, media TEXT, permalink TEXT)""")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
        for name in ("series_no","part","scheduled_at"):
            if name not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {name} INTEGER")
        db.execute("CREATE TABLE IF NOT EXISTS next_edit(id INTEGER PRIMARY KEY,edit TEXT)")
        if "archived" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN archived INTEGER DEFAULT 0")
        if LIVE:
            for row in db.execute("""SELECT id FROM jobs WHERE archived=0 AND id LIKE 'script-%'
                                     AND status IN ('scheduled','offered','ready','approved') AND digest IS NOT NULL""").fetchall():
                if not (STATE/(row["id"]+".mp4")).exists():
                    db.execute("UPDATE jobs SET archived=1 WHERE id=?",(row["id"],))
        if "script" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN script TEXT")
        if "edit" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN edit TEXT")
        db.execute("CREATE TABLE IF NOT EXISTS series(number INTEGER PRIMARY KEY, script TEXT NOT NULL)")
        advance.setup(db)
        bulk.setup(db)
        pending_imports=db.execute("SELECT id FROM script_batches WHERE status='reading'").fetchall()
        db.execute("UPDATE script_batches SET status='failed' WHERE status='sending'")
        interrupted = db.execute("UPDATE jobs SET status='interrupted' WHERE status='rendering' RETURNING id").fetchall()
        if LIVE:
            db.execute("""UPDATE jobs SET status='queued' WHERE status='interrupted'
                          AND id LIKE 'script-%' AND scheduled_at>unixepoch()+900 AND message IS NULL
                          AND decision IS NULL AND container IS NULL AND media IS NULL
                          AND COALESCE(stage,'') NOT IN ('preview','instagram')""")
            bulk.hold(db)
            for row in db.execute("""SELECT id,topic,script FROM jobs WHERE status IN ('paused','needs_art')
                                     AND script IS NOT NULL AND message IS NULL AND decision IS NULL""").fetchall():
                item=json.loads(row["script"])
                if ensemble.marvel_job(row):
                    db.execute("UPDATE jobs SET caption=? WHERE id=?",(ensemble.caption(row["topic"],item),row["id"]))
        uncertain = db.execute("UPDATE jobs SET status='uncertain' WHERE status='publishing' RETURNING id").fetchall()
        approved = db.execute("SELECT id FROM jobs WHERE status='approved'").fetchone()
    if LIVE:
        for row in pending_imports:
            bulk.IMPORTS.submit(bulk.preview,database,STATE,row["id"])
        for row in interrupted + uncertain:
            if lookup(row["id"])["status"] in ("queued","paused"):
                continue
            delivery.notify("Interrupted Reel. Check the latest Instagram post before retrying: " + row["id"])
        expire()
        if approved:
            LOCK.acquire()
            threading.Thread(target=process, args=(approved["id"],), daemon=True).start()
        else:
            dispatch()


def main():
    if len(os.environ["CONTROL_TOKEN"]) < 32 or not STATE.is_dir():
        raise RuntimeError("Mount persistent state and configure control token")
    if LIVE:
        for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "IG_ACCESS_TOKEN", "IG_USER_ID",
                     "IG_GRAPH_HOST", "IG_GRAPH_VERSION", "SUPABASE_SERVICE_KEY", "SUPABASE_URL", "SUPABASE_BUCKET",
                     "WEBHOOK_TOKEN", "CRON_TOKEN"):
            if not os.environ.get(name):
                raise RuntimeError("Missing " + name)
    if LIVE:
        review_storage.clean_incomplete(STATE,database)
    recover()
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 8080))), Handler).serve_forever()


if __name__ == "__main__":
    main()
