"""Read-only, seven-day IST view of real releases and the next tutorial slots."""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import chintu
import episodes
import evenings
import stories
import inside

IST = ZoneInfo("Asia/Kolkata")


def tutorial(db, index, evening):
    number, offset = divmod(index,5)
    series = -number-1 if evening else number
    name = episodes.concept(series)[0]
    shows = [evenings.RESCUE] if evening else [episodes.TRIP,episodes.KITCHEN]
    saved = db.execute("SELECT script FROM series WHERE number=?",(series,)).fetchone()
    if saved:
        angle = json.loads(saved["script"])[offset]["title"]
    else:
        angle = shows[number][offset]["title"] if number<len(shows) else "New episode"
    return f"{name} {offset+1}/5 · {angle}"


def calendar(db, now):
    start = now.replace(hour=0,minute=0,second=0,microsecond=0)
    stop = start+timedelta(days=7)
    rows = []

    def add(when,title,state,deadline=None):
        if state in ("waiting","offered","open"):
            state = "review" if deadline and deadline>now.timestamp() else "expired"
        if state=="needs_art":
            state="waiting for cast choice"
        rows.append(dict(when=int(when.timestamp()),title=title,status=state))

    for job in db.execute("""SELECT * FROM jobs WHERE scheduled_at>=? AND scheduled_at<? AND status!='withdrawn'
                             AND (id LIKE 'script-%' OR id LIKE 'chintu-%' OR id LIKE 'burst-%')""",
                          (start.timestamp(),stop.timestamp())):
        title = job["topic"]
        if job["id"].startswith("chintu-"):
            title += " · "+chintu.EPISODES[job["part"]-1]["title"]
        add(datetime.fromtimestamp(job["scheduled_at"],IST),title,job["status"],job["deadline"])

    # Same counting rules as the two independent episode cursors, as of yesterday.
    today = start.date().isoformat()
    am = db.execute("""SELECT COUNT(*) FROM jobs WHERE id LIKE 'daily-%' AND substr(id,-10)<?
                       AND part IS NOT NULL AND message IS NOT NULL""",(today,)).fetchone()[0]
    pm = db.execute("""SELECT COALESCE(MAX((-series_no-1)*5+part),0) FROM jobs
                       WHERE series_no<0 AND substr(id,-10)<? AND
                       ((id LIKE 'early-%' AND decision IS NOT NULL) OR
                        (id LIKE 'evening-%' AND message IS NOT NULL))""",(today,)).fetchone()[0]
    for i in range(7):
        day = start+timedelta(days=i)
        tag = day.date().isoformat()
        if day.date()>=inside.START and not db.execute("SELECT 1 FROM jobs WHERE id=?",
                                                       ("script-inside-"+tag,)).fetchone():
            slot=day.replace(hour=11,minute=45)
            add(slot,inside.episode(day.date())["topic"],"planned review" if slot>now else "skipped")
        if day.date()>=stories.START and not db.execute("SELECT 1 FROM jobs WHERE id=?",
                                                        ("script-story-"+tag,)).fetchone():
            item=stories.launch(day.date())
            title=item["title"] if item else "New short story"
            add(day.replace(hour=15),title+" · "+stories.daily_style(day.date()),
                "day-of review" if day.replace(hour=15)>now else "skipped")
        morning = db.execute("SELECT * FROM jobs WHERE id=?",("daily-"+tag,)).fetchone()
        advance = db.execute("SELECT * FROM advance WHERE run_day=? AND claimed=0",(tag,)).fetchone()
        if morning:
            add(day.replace(hour=8),tutorial(db,am,False),morning["status"],morning["deadline"])
        elif advance and advance["status"] in ("scheduled","rejected"):
            add(day.replace(hour=8),tutorial(db,advance["part"]-1,False),advance["status"])
        else:
            add(day.replace(hour=8),tutorial(db,am,False),"day-of review")
        if not morning or morning["message"] or morning["status"] in ("queued","rendering"):
            am += 1
        evening = db.execute("""SELECT * FROM jobs WHERE id=? OR (id=? AND
                             (decision IS NOT NULL OR (status='offered' AND deadline>?)))
                             ORDER BY id DESC LIMIT 1""",
                             ("evening-"+tag,"early-"+tag,now.timestamp())).fetchone()
        if evening:
            pm = (-evening["series_no"]-1)*5+evening["part"]-1
            add(day.replace(hour=19),tutorial(db,pm,True),evening["status"],evening["deadline"])
        else:
            add(day.replace(hour=19),tutorial(db,pm,True),"18:30 review")
        if not evening or evening["message"] or evening["status"] in ("queued","rendering"):
            pm += 1
    return sorted(rows,key=lambda r:r["when"])


def summary(rows):
    lines = ["@techwithus2025 · 7 days · IST","Scheduled = approved. Review = needs your approval. Future topics may change."]
    if any(row["title"].startswith("Creator Hour · ") for row in rows):
        lines.append("Creator Hour runs at :30 every hour. New slots appear as the videos are prepared.")
    last = None
    for row in rows:
        when = datetime.fromtimestamp(row["when"],IST)
        if last!=when.date():
            lines.append("\n"+when.strftime("%a %d %b"))
            last = when.date()
        lines.append(f"{when:%H:%M} · {row['title']} · {row['status']}")
    return "\n".join(lines)
