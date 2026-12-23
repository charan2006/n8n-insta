"""Render, check and privately offer Inside Out launch episodes. No approval action."""
import argparse
import csv
import hashlib
from datetime import timedelta
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"cloud"))
import inside


def review(domain, day, folder, item):
    import re
    import requests
    import server
    if not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app",domain):
        raise ValueError("Railway hostname required")
    result = server.qc(folder,dict(id="script-inside-"+str(day)))
    meta = dict(title=item["title"],caption=item["caption"],inside=True,when=f"{day} 11:45")
    headers = {"Script-Metadata":json.dumps(meta),"Digest-Sha256":result["digest"],
               "Content-Type":"video/mp4","Authorization":"Bearer "+Path("data/cloud-control.key").read_text().strip()}
    with (folder/"short.mp4").open("rb") as f:
        response = requests.post("https://"+domain+"/script-preview",headers=headers,
                                 data=f,allow_redirects=False,timeout=180)
        response.raise_for_status()
        print(day,response.json(),flush=True)


def package():
    from PIL import Image, ImageDraw, ImageFont
    import server
    target = Path("data/out/Inside-Out")
    target.mkdir(parents=True,exist_ok=True)
    lineup = Image.new("RGB",(1280,2020),"#0c2230")
    draw = ImageDraw.Draw(lineup)
    def text(x,y,title,size,color="#fff4d6",style="Bold",width=1110):
        font = ImageFont.truetype("vendor/purffle-shorts/purffle_shorts/type/Outfit.ttf",size)
        font.set_variation_by_name(style)
        if font.getlength(title)>width:
            return text(x,y,title,size-1,color,style,width)
        draw.text((x,y),title,font=font,anchor="lm",fill=color)
    text(58,71,"@techwithus2025     /     SOUND EXPERIMENTS",35,"#8de7cc")
    text(52,172,"Inside Out",110)
    text(60,264,"23–29 DEC 2026    •    11:45 AM IST    •    30 seconds each",41,"#ffce70")
    files=[]
    with (target/"calendar.csv").open("w",newline="") as f:
        table=csv.writer(f)
        table.writerow(["Date","IST","Episode","Setting","Duration","SHA256"])
        for i in range(7):
            day=inside.START+timedelta(days=i)
            item=inside.write(day)
            folder=Path("data/work/inside")/str(i+1)
            qc=server.qc(folder,dict(id="script-inside-"+str(day)))
            table.writerow([day,"11:45",item["title"],item["setting"],qc["seconds"],qc["digest"]])
            dest=target/f"{i+1:02d}-{item['title'].replace(' ','-').replace('?','').replace(',','')}"
            dest.mkdir(exist_ok=True)
            for name,out in [("short.mp4","reel.mp4"),("cover.jpg","cover.jpg"),
                             ("board.jpg","storyboard.jpg"),("captions.srt","English.srt")]:
                shutil.copyfile(folder/name,dest/out)
            (dest/"Instagram.txt").write_text(qc["caption"]+"\n")
            (dest/"Script.txt").write_text("\n\n".join("\n".join(row) for row in item["lines"]))
            if hashlib.sha256((dest/"reel.mp4").read_bytes()).hexdigest()!=qc["digest"]:
                raise ValueError("Packaged video mismatch")
            files.extend(dest/name for name in ("reel.mp4","cover.jpg","storyboard.jpg","English.srt","Instagram.txt","Script.txt"))
            y=330+i*226
            draw.rounded_rectangle((43,y,1237,y+210),radius=23,fill="#183446")
            with Image.open(folder/"board.jpg") as board:
                for j,n in enumerate([(0,2),(0,2),(0,6),(0,4),(1,5),(0,3),(0,4)][i]):
                    x0,y0=(n%4)*252,(n//4)*448+109
                    panel=board.crop((x0,y0,x0+252,y0+252)).resize((202,202))
                    lineup.paste(panel,(56+207*j,y+4))
            text(505,y+43,f"DEC {day.day}    /    EPISODE {i+1}",30,"#ffce70")
            text(505,y+107,item["title"],54,width=700)
            text(505,y+167,item["setting"],38,"#b3ddd7","Medium",width=700)
    text(52,1965,"Hindi narration   /   Roman Hindi captions   /   English SRT included",34,"#8de7cc")
    lineup.save(target/"lineup.jpg",quality=95)
    files.extend([target/"lineup.jpg",target/"calendar.csv"])
    with zipfile.ZipFile(target.with_suffix(".zip"),"w") as z:
        for file in files:
            z.write(file,file.relative_to(target))
    with zipfile.ZipFile(target.with_suffix(".zip")) as z:
        if z.testzip():
            raise ValueError("Invalid archive")
        print(len(z.namelist()),"files in",target.with_suffix(".zip"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("voice","preview","render","review","package"))
    parser.add_argument("episodes", nargs="*", type=int)
    parser.add_argument("--domain")
    args=parser.parse_args()
    if args.action=="package":
        package()
        sys.exit()
    for n in args.episodes or range(1,8):
        if not 1 <= n <= 7:
            parser.error("Select episodes 1-7")
        day = inside.START+timedelta(days=n-1)
        folder = Path("data/work/inside")/str(n)
        item = inside.write(day)
        if args.action=="review":
            review(args.domain,day,folder,item)
            continue
        import inside_render
        if args.action=="voice":
            inside_render.record(folder,item)
        else:
            session=json.loads((folder/"session.json").read_text())
            if any(session[k]!=v for k,v in item.items()):
                raise ValueError("Re-record this episode before rendering")
            inside_render.produce(folder,session,preview=args.action=="preview")
