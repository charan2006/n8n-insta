"""Export the private /week view as a phone-friendly schedule and spreadsheet."""
import csv
import sys
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

import cloud
import manage

IST = ZoneInfo("Asia/Kolkata")
TYPE = manage.ROOT/"vendor/purffle-shorts/purffle_shorts/type/Outfit.ttf"
INK, WHITE, MUTED = "#151934", "#fbfbff", "#bec7df"
GOLD, MINT, LILAC = "#ffda72", "#60e5cb", "#c6b5ff"


@lru_cache(maxsize=64)
def font(size,weight):
    face = ImageFont.truetype(str(TYPE),size)
    face.set_variation_by_name(weight)
    return face


def poster(days,generated):
    height = 465+sum(42+66*len(rows) for rows in days.values())
    im = Image.new("RGB",(1200,height),INK)
    d = ImageDraw.Draw(im)

    def text(x,y,value,size,fill=WHITE,weight="Medium",width=1120):
        while size>13 and font(size,weight).getlength(value)>width:
            size -= 1
        d.text((x,y),value,font=font(size,weight),fill=fill,anchor="lm")

    text(54,63,"@techwithus2025   /   REELS",34,MINT,"Bold")
    text(1004,63,"IST",34,MINT,"Bold")
    first,last = min(days),max(days)
    text(50,158,f"{first:%d %b}  —  {last:%d %b %Y}",88,WHITE,"Bold")
    text(55,243,"Scheduled = approved. Review = open Telegram for this video.",35,MUTED)
    y = 298
    for day, rows in days.items():
        d.rounded_rectangle((40,y,1160,y+22+66*len(rows)),26,"#232947")
        text(69,y+47,day.strftime("%a").upper(),32,GOLD,"Bold")
        text(68,y+106,day.strftime("%d"),50,WHITE,"Bold")
        for i,(when,title,status) in enumerate(rows):
            top = y+44+i*66
            text(206,top,when.strftime("%H:%M"),31,MUTED)
            text(325,top,title.replace(" · Part "," "),32,WHITE,"SemiBold",555)
            color = {"scheduled":MINT,"posted":MINT,"review":GOLD}.get(status,LILAC)
            text(910,top,status,30,color,"SemiBold",225)
        y += 42+66*len(rows)
    text(56,y+41,"Day-of topics may change. Times are planned starts, not upload guarantees.",29,MUTED)
    text(56,y+101,f"Snapshot {generated:%d %b, %H:%M IST}    /    Send /week for current decisions.",30,MINT)
    return im


def export(domain):
    rows = cloud.admin(domain,"week")["rows"]
    generated = datetime.now(IST)
    days = {}
    for row in rows:
        when = datetime.fromtimestamp(row["when"],IST)
        days.setdefault(when.date(),[]).append((when,row["title"],row["status"]))
    folder = manage.ROOT/"data/out"/("Instagram-"+min(days).isoformat())
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"schedule.csv").open("w",encoding="utf-8-sig",newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["Date","Time IST","Format","Title","Status"])
        for slots in days.values():
            for when,title,status in slots:
                if title.lstrip().startswith(("=","+","-","@")):
                    title = "'"+title
                writer.writerow([when.date(),when.strftime("%H:%M"),"Reel",title,status])
    poster(days,generated).save(folder/"schedule.png")
    return folder


if __name__=="__main__":
    print(export(sys.argv[1]))
