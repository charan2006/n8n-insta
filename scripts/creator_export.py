"""Check, package and optionally submit only the four Creator Hour originals."""
import argparse
import csv
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

import requests

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cloud"))
import creator_hour as show
import server


def review(host, slot, item, video, digest):
    if not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app",host):
        raise ValueError("Railway hostname required")
    if slot<=datetime.now(show.IST):
        print(slot,"past slot; skipped")
        return
    meta=dict(title=item["title"],caption=item["caption"],creator_hour=True,when=f"{slot:%Y-%m-%d %H:%M}")
    headers={"Script-Metadata":json.dumps(meta),"Digest-Sha256":digest,"Content-Type":"video/mp4",
             "Authorization":"Bearer "+(ROOT/"data/cloud-control.key").read_text().strip()}
    with video.open("rb") as src:
        resp=requests.post("https://"+host+"/script-preview",headers=headers,data=src,
                           allow_redirects=False,timeout=180)
        resp.raise_for_status()
        result=resp.json()
        if result.get("id")!=show.identity(slot):
            raise ValueError("Unexpected review slot")
        print(slot,result,flush=True)


def export(host):
    target=ROOT/"data/out/Creator-Hour"
    target.mkdir(parents=True,exist_ok=True)
    files=[]
    reviews=[]
    calendar=target/"launch.csv"
    with calendar.open("w",newline="") as stream:
        table=csv.writer(stream)
        table.writerow(["Date","IST","Title","Duration","SHA256"])
        for n,item in enumerate(show.LAUNCH):
            slot=show.START+timedelta(hours=n)
            src=ROOT/"data/work/hourly"/str(n+1)
            result=server.qc(src,dict(id=show.identity(slot)))
            table.writerow([slot.date(),slot.strftime("%H:%M"),item["title"],result["seconds"],result["digest"]])
            dest=target/f"{slot:%H%M}"
            dest.mkdir(exist_ok=True)
            for name in ("short.mp4","board.jpg","cover.jpg","captions.srt"):
                shutil.copyfile(src/name,dest/name)
                files.append(dest/name)
            (dest/"Instagram.txt").write_text(result["caption"]+"\n")
            (dest/"Script.txt").write_text("\n\n".join("\n".join(line[:2]) for line in item["lines"]))
            files.extend([dest/"Instagram.txt",dest/"Script.txt"])
            reviews.append((slot,item,dest/"short.mp4",result["digest"]))
    archive=target/"Launch.zip"
    with zipfile.ZipFile(archive,"w") as z:
        for path in [calendar,*files]:
            z.write(path,path.relative_to(target))
    with zipfile.ZipFile(archive) as z:
        if z.testzip():
            raise ValueError("Archive checksum mismatch")
    print(archive,archive.stat().st_size,flush=True)
    if host:
        for args in reviews:
            review(host,*args)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--review",metavar="HOST")
    export(parser.parse_args().review)
