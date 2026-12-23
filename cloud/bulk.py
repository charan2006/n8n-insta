"""Private bulk drafts. Only a matching owner decision can atomically reserve jobs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import os
import re
from zoneinfo import ZoneInfo

import delivery
import ensemble
import recast
import scripted
import stories


IST=ZoneInfo("Asia/Kolkata")
START=re.compile(r"(?im)^[ \t]*/script(?:@\w+)?(?=\s|$)")
MAX_BYTES=256*1024
IMPORTS=ThreadPoolExecutor(max_workers=1,thread_name_prefix="script-import")
HELP="""Bulk scripts · IST
Paste 2–30 /script commands together, or attach a UTF-8 .txt file (up to 256 KiB). Start each command on its own line.

/script 1/30 | {first} 16:00 | The missing signal | cinema | 30s
Veyra: Did you hear that?
Orren: The signal is back.

/script 2/30 | {second} 16:00 | Through the gate | comic
Narrator: A second gate opened.

Default 30 seconds. Use 15s–60s for a different length. Dates and times are IST. Use Edit to download and resubmit corrections. Approve All reserves the listed slots for generation. Approve each finished video separately before its deadline. Cancel discards this draft.

/script — individual script and scene syntax
For automatic original artwork, try [CAST] followed by a line like Elwin: blue wizard. If a role is unavailable, review the proposed original cast before generating.
/marvel — check rendering status. /marvel pause or /marvel resume controls new submissions. Old paused jobs stay on hold.
/week — calendar  ·  /status — recent jobs  ·  /styles — editing styles"""


def help_text(now):
    first=now.date()+timedelta(days=1)
    return HELP.format(first=first,second=first+timedelta(days=1))


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS script_batches(
        id TEXT PRIMARY KEY, status TEXT NOT NULL, created INTEGER NOT NULL,
        source TEXT, document TEXT, preview TEXT, message INTEGER)""")
    db.execute("CREATE INDEX IF NOT EXISTS jobs_by_slot ON jobs(scheduled_at)")
    db.execute("CREATE TABLE IF NOT EXISTS render_settings(name TEXT PRIMARY KEY,paused INTEGER NOT NULL)")
    db.execute("INSERT OR IGNORE INTO render_settings VALUES('marvel',1)")


def paused(db):
    return bool(db.execute("SELECT paused FROM render_settings WHERE name='marvel'").fetchone()[0])


def hold(db):
    if not paused(db):
        return 0
    rows=db.execute("""SELECT id,topic,script FROM jobs WHERE status IN ('queued','interrupted','needs_art','rendering')
                      AND COALESCE(stage,'') NOT IN ('preview','instagram')
                      AND message IS NULL AND decision IS NULL AND container IS NULL AND media IS NULL""").fetchall()
    ids=[(row["id"],) for row in rows if ensemble.marvel_job(row)]
    db.executemany("UPDATE jobs SET status='paused',stage='marvel' WHERE id=?",ids)
    return len(ids)


def split(text):
    text=text.lstrip("\ufeff").replace("\r\n","\n").replace("\r","\n").strip()
    matches=list(START.finditer(text))
    if not matches or matches[0].start()!=0:
        raise ValueError("Start the file with /script. Each command must begin on a new line.")
    if len(matches)>30:
        raise ValueError(f"Found {len(matches)} commands. Send at most 30 per batch.")
    return ["/script"+text[m.end():matches[i+1].start() if i+1<len(matches) else None].rstrip()
            for i,m in enumerate(matches)]


def validate_slot(db,params,now):
    when=params["scheduled_at"]
    if when<=now.timestamp():
        raise ValueError("The scheduled time has passed.")
    stamp=datetime.fromtimestamp(when,IST)
    if (stamp.hour,stamp.minute) in ((8,0),(11,45),(15,0),(19,0)):
        raise ValueError("An existing daily series reserves this IST slot.")
    conflict=db.execute("""SELECT id FROM jobs WHERE scheduled_at=? AND status NOT IN
                          ('withdrawn','rejected','expired','failed','paused') LIMIT 1""",(when,)).fetchone()
    if conflict:
        raise ValueError("This IST slot is already reserved.")
    item=json.loads(params["script"])
    # A numbered run has a single active reservation per part. Standalone /script 1
    # episodes can be reused with other titles.
    for row in db.execute("""SELECT script FROM jobs WHERE part=? AND script IS NOT NULL
                          AND id LIKE 'script-%' AND status NOT IN ('withdrawn','rejected','expired','failed','paused')
                          AND (scheduled_at>? OR status='posted')""",(params["part"],int(now.timestamp()))):
        old=json.loads(row["script"])
        if old["part"]==item["part"] and ("/" in item["part"] or old["title"].casefold()==item["title"].casefold()):
            raise ValueError("Episode already submitted.")


def inspect(db,source,now,state):
    entries=[]
    episodes=set()
    slots=set()
    missing=set()
    for index,command in enumerate(split(source),1):
        header=command.split("\n",1)[0]
        ref=header[7:].split("|",1)[0].strip()[:16] or f"command {index}"
        try:
            if len(command)>8192 or "\x00" in command:
                raise ValueError("Use at most 8192 text characters per script.")
            if re.search(r"(?m)^[ \t]*/\w+",command.partition("\n")[2]):
                raise ValueError("Unexpected command in narration; check the next /script header.")
            params=scripted.parse(command,now)
            item=json.loads(params["script"])
            if params["part"] in episodes:
                raise ValueError("Duplicate episode number in this draft.")
            if params["scheduled_at"] in slots:
                raise ValueError("Duplicate IST slot in this draft.")
            validate_slot(db,params,now)
            episodes.add(params["part"])
            slots.add(params["scheduled_at"])
            params["edit"]=params["edit"] or list(stories.STYLES)[(index-1)%len(stories.STYLES)]
            missing.update(ensemble.missing_cast(item,state))
            entries.append(dict(ref=item["part"],title=item["title"],params=params))
        except ValueError as exc:
            entries.append(dict(ref=ref,error=str(exc)))
    held=paused(db) and any(ensemble.marvel_job(dict(r["params"],id="script-bulk"))
                            for r in entries if "params" in r)
    return dict(entries=entries,missing=sorted(missing),held=held,
                replacements=recast.propose(entries,sorted(missing)))


def summary(draft,approved=False):
    rows=draft["entries"]
    failed=sum("error" in r for r in rows)
    label="Episode" if len(rows)==1 else "Batch"
    lines=[label+(" queued · IST" if approved else " preview · IST"),
           f"Total: {len(rows)} · Valid: {len(rows)-failed} · Failed: {failed}",""]
    for row in rows:
        if "error" in row:
            lines.append(f"❌ {row['ref']} · {row['error']}")
        else:
            p=row["params"]
            stamp=datetime.fromtimestamp(p["scheduled_at"],IST)
            lines.append(f"{row['ref']} · {stamp:%Y-%m-%d %H:%M} · {row['title']} · {p['edit']} · {p['duration']}s")
    if draft.get("replacements") and not approved and not failed:
        lines.append("\n"+recast.explanation(draft["replacements"]))
    if draft.get("held") and not approved:
        lines.append("\nMarvel rendering is paused. Use /marvel resume before approving a new Marvel batch.")
    if failed:
        lines.append("\nNothing queued. Edit and resend the corrected file, or cancel.")
    elif approved:
        lines.append("\nSlots reserved. Approve each video separately before its time to publish.")
    elif draft.get("replacements"):
        lines.append("\nChoose the original cast to generate a private preview. Publishing still requires your approval.")
    else:
        lines.append("\nApprove All queues generation only. Each video still needs your approval to publish.")
    return "\n".join(lines)


def send(text,buttons=None):
    chat=os.environ["TELEGRAM_CHAT_ID"]
    while len(text)>3750:
        cut=text.rfind("\n",0,3750)
        cut=3750 if cut<0 else cut+1
        delivery.telegram("sendMessage",chat_id=chat,text=text[:cut])
        text=text[cut:]
    args={"reply_markup":json.dumps({"inline_keyboard":buttons})} if buttons else {}
    return delivery.telegram("sendMessage",chat_id=chat,text=text,**args)


def download(doc):
    if not doc.get("file_name","").lower().endswith(".txt") or not 0<doc.get("file_size",0)<=MAX_BYTES:
        raise ValueError("Upload a non-empty UTF-8 .txt file up to 256 KiB.")
    remote=delivery.telegram("getFile",file_id=doc["file_id"])
    url="https://api.telegram.org/file/bot"+os.environ["TELEGRAM_BOT_TOKEN"]+"/"+remote["file_path"]
    data=bytearray()
    with delivery.requests.get(url,stream=True,timeout=30) as response:
        response.raise_for_status()
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data)>MAX_BYTES:
                raise ValueError("TXT limit is 256 KiB.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Save your TXT file as UTF-8.") from None


def preview(database,state,key):
    try:
        with database() as db:
            row=db.execute("SELECT * FROM script_batches WHERE id=? AND status='reading'",(key,)).fetchone()
        if not row:
            return
        source=download(json.loads(row["document"])) if row["document"] else row["source"]
        with database() as db:
            if key.startswith("held-"):
                job=waiting(db,key[5:])
                if not job or paused(db):
                    db.execute("DELETE FROM script_batches WHERE id=?",(key,))
                    return
                item=ensemble.upgrade(json.loads(job["script"]))
                params={k:job[k] for k in ("part","topic","edit","scheduled_at")}
                params.update(script=json.dumps(item,ensure_ascii=False),duration=item.get("duration",30))
                entries=[dict(ref=item["part"],title=item["title"],params=params)]
                missing=ensemble.missing_cast(item,state)
                if not missing:
                    db.execute("DELETE FROM script_batches WHERE id=?",(key,))
                    return
                draft=dict(entries=entries,missing=missing,replacements=recast.propose(entries,missing))
            else:
                draft=inspect(db,source,datetime.fromtimestamp(row["created"],IST),state)
            db.execute("UPDATE script_batches SET source=?,preview=?,status='sending' WHERE id=?",
                       (source,json.dumps(draft,ensure_ascii=False),key))
        actions=[("cancel","Cancel")]
        if not key.startswith("held-"):
            actions.insert(0,("edit","✏️ Edit"))
        if not any("error" in r for r in draft["entries"]):
            if draft["replacements"]:
                label="Use original cast" if len(draft["entries"])==1 else "Approve All · original cast"
                actions.insert(0,("original",label))
            else:
                actions.insert(0,("approve","✅ Approve All"))
        buttons=[[dict(text=label,callback_data=f"batch:{key}:{action}") for action,label in actions]]
        msg=send(summary(draft),buttons)
        with database() as db:
            db.execute("UPDATE script_batches SET status='draft',message=? WHERE id=?",(msg["message_id"],key))
    except Exception as exc:
        with database() as db:
            db.execute("UPDATE script_batches SET status='failed' WHERE id=?",(key,))
        delivery.notify(str(exc) if isinstance(exc,ValueError) else "Could not read this batch. Resend the TXT or message.")


def waiting(db,job_id):
    return db.execute("""SELECT * FROM jobs WHERE id=? AND status='needs_art'
                         AND scheduled_at>unixepoch() AND message IS NULL AND decision IS NULL
                         AND digest IS NULL AND container IS NULL AND media IS NULL""",(job_id,)).fetchone()


def submit(database,state,update_id,source="",document=None,*,existing=False):
    key="held-"+update_id if existing else str(int(update_id))
    with database() as db:
        inserted=db.execute("""INSERT OR IGNORE INTO script_batches(id,status,created,source,document)
                               VALUES(?,'reading',unixepoch(),?,?)""",
                            (key,source,json.dumps(document) if document else None)).rowcount
    if inserted:
        IMPORTS.submit(preview,database,state,key)


def confirm(db,key,message,action,now):
    """Recheck the frozen timestamps and reserve the whole draft under one write lock."""
    db.execute("BEGIN IMMEDIATE")
    row=db.execute("SELECT * FROM script_batches WHERE id=? AND message=? AND status='draft'",(key,message)).fetchone()
    if not row or action not in ("approve","original","edit","cancel"):
        return "This batch is no longer active.",None
    existing=key.startswith("held-")
    if existing and (action not in ("original","cancel") or not waiting(db,key[5:])):
        return "This episode is no longer waiting for a cast.",None
    if action in ("approve","original"):
        draft=json.loads(row["preview"])
        if paused(db) and any(ensemble.marvel_job(dict(r["params"],id="script-bulk"))
                              for r in draft["entries"] if "params" in r):
            return "Marvel rendering is paused. Use /marvel resume when ready.",None
        if draft["missing"] and action!="original":
            return "Review the original cast before generating. Edit and resubmit older drafts.",None
        if action=="original" and not draft.get("replacements"):
            return "This preview has no proposed cast.",None
        for entry in draft["entries"]:
            if "error" in entry:
                return "Correct all invalid commands first.",None
            if action=="original":
                entry["params"]=recast.adapt(entry["params"],draft["replacements"])
                entry["title"]=json.loads(entry["params"]["script"])["title"]
            if existing:
                continue
            try:
                validate_slot(db,entry["params"],now)
            except ValueError as exc:
                return f"{entry['ref']}: {exc} Tap Edit and resubmit.",None
        for entry in draft["entries"]:
            p=entry["params"]
            if existing:
                db.execute("""UPDATE jobs SET topic=?,script=?,duration=?,status='queued',stage='casting'
                              WHERE id=?""",(p["topic"],p["script"],p["duration"],key[5:]))
                continue
            job=f"script-bulk-{key}-{p['part']}"
            db.execute("""INSERT INTO jobs(id,topic,duration,voice,style,status,created,part,script,scheduled_at,edit)
                       VALUES(?,?,?,'hi-IN-MadhurNeural','story','queued',?,?,?,?,?)""",
                       (job,p["topic"],p["duration"],int(now.timestamp()),p["part"],p["script"],p["scheduled_at"],p["edit"]))
        result=("Queued one episode. Review the finished video." if len(draft["entries"])==1
                else f"Queued {len(draft['entries'])} episodes. Review each finished video.")
        payload=draft
    elif action=="edit":
        result="Draft closed. Edit the TXT and send it back for a new preview."
        payload=row["source"]
    else:
        if existing:
            db.execute("UPDATE jobs SET status='withdrawn' WHERE id=?",(key[5:],))
        result,payload="Batch cancelled. Nothing scheduled.",None
    db.execute("UPDATE script_batches SET status=?,source=NULL,document=NULL,preview=NULL WHERE id=?",(action,key))
    return result,payload


def followup(action,payload):
    if action=="edit":
        delivery.telegram("sendDocument",chat_id=os.environ["TELEGRAM_CHAT_ID"],
                          files={"document":("edit-scripts.txt",payload.encode("utf-8"),"text/plain")},
                          caption="Edit this file and upload the corrected version to get a fresh preview.")
    elif action in ("approve","original"):
        send(summary(payload,approved=True))
