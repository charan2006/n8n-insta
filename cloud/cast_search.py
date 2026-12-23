"""Select public-domain illustrations for original roles, inside the render worker."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import time
from urllib.parse import urlsplit

import requests
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageStat

import ensemble


# Only role nouns go to the search provider. Names, scripts and costumes stay local.
ROLES=ensemble.ROLES
ART=Path(__file__).resolve().parent/"art"
# Hand-checked Openverse selections. Keep their precise source geometry for
# the articulated eyes, mouths, wings and joints in storybook.py.
STORYBOOK={
    "blue wizard":("wizard","2dedb9d5-44f5-4b75-98b3-a0ae60973355","7118835/png-sticker-public-domain"),
    "orange robot":("robot","9c3a4d45-86b2-41fd-9f2b-73017a965fb2","6727533/png-sticker-tape"),
    "brown owl":("owl","06d90919-16ca-44fa-98a5-51a2cdbb4bea","10093095/png-people-cartoon"),
}
COLORS = set("red blue green yellow amber golden silver black white purple violet pink orange cyan".split())
REJECT = re.compile(r"\b(?:logo|icon|flag|poster|pattern|alphabet|emoji|group|set|silhouette|photo|"
                    r"celebrity|portrait|head|face|helmet only|toy|doll|mask|watermark|costume party|"
                    r"disney|pixar|marvel|dc comics|star wars|batman|superman|harry potter|gandalf|"
                    r"cartoon network|pokemon|nintendo|franchise|fan art|cosplay|glitch|alice|"
                    r"crest|ornament|ship|boat|pumpkin)\b",re.I)


def role_for(name,description):
    if ensemble.marvel(name+" "+description) or name in ("narrator","chintu","bot"):
        return None
    words=set(re.findall(r"[\w\u0900-\u097f]+",(name+" "+description).casefold()))
    return next((role for role,aliases in ROLES.items() if words.intersection((role,*aliases))),None)


def relevance(row,role,description):
    if (row.get("source")!="rawpixel" or row.get("license") not in ("cc0","pdm")
            or row.get("mature") is not False or not row.get("id")):
        return 0
    title=(row.get("title") or "").lower()
    tags=" ".join(t["name"] for t in row.get("tags") or []).lower()
    if REJECT.search(title+" "+tags) or ensemble.marvel(title):
        return 0
    terms=set(re.findall("[a-z]+",title))
    if not terms.intersection((role,*ROLES[role])) or not terms.intersection({"sticker","illustration","clipart","cartoon"}):
        return 0
    wanted=set(re.findall("[a-z]+",description.lower()))
    details=terms.union(re.findall("[a-z]+",tags))
    if wanted & COLORS and terms & COLORS and not wanted & terms & COLORS:
        return 0
    for group,opposite in [({"female","woman","girl"},{"bearded","male","man","boy"}),
                           ({"male","man","boy"},{"female","girl","woman"})]:
        if wanted & group and (details & opposite or not details & group):
            return 0
    return 10+4*len(wanted & terms)+2*len(wanted & details)+int("cartoon" in details)


def cutout(data):
    with Image.open(BytesIO(data)) as src:
        if (src.format not in ("PNG","JPEG","WEBP") or src.width*src.height>3_200_000
                or src.height<800 or src.width<360 or src.width>src.height*1.25):
            raise ValueError("Insufficient portrait detail")
        im=src.convert("RGBA")
    if im.getchannel("A").getextrema()[0]==255:
        # Some previews flatten alpha onto a pale checkerboard. Only remove
        # near-white pixels connected to the outside; keep white costume details.
        r,g,b=im.convert("RGB").split()
        neutral=ImageChops.darker(ImageChops.darker(r,g),b).point(lambda x:255 if x>=218 else 0)
        mask=ImageOps.expand(neutral,border=1,fill=255)
        ImageDraw.floodfill(mask,(0,0),128)
        alpha=mask.crop((1,1,im.width+1,im.height+1)).point(lambda v:0 if v==128 else 255)
        im.putalpha(alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.7)))
    box=im.getchannel("A").point(lambda x:255 if x>120 else 0).getbbox()
    if not box:
        raise ValueError("Empty illustration")
    im=im.crop(box)
    if im.height<720 or not .24<=im.width/im.height<=.91:
        raise ValueError("Not a standing portrait")
    alpha=im.getchannel("A")
    coverage=ImageStat.Stat(alpha.resize((64,96))).mean[0]/255
    if not .20<coverage<.78:
        raise ValueError("Background or sparse subject")
    sample=im.resize((240,384),Image.Resampling.LANCZOS)
    grey=sample.convert("L")
    interior=sample.getchannel("A").filter(ImageFilter.MinFilter(5))
    contrast=ImageStat.Stat(grey,interior).stddev[0]
    detail=ImageStat.Stat(grey.filter(ImageFilter.FIND_EDGES),interior).mean[0]
    if contrast<23 or detail<4:
        raise ValueError("Low contrast or soft detail")
    quality=min(detail/10,3)+min(contrast/40,2)+min(im.height/500,3)
    # A figure leaning forward typically has its head ahead of its torso.
    silhouette=alpha.resize((64,64))
    def center(y1,y2):
        weights=[sum(silhouette.getpixel((x,y)) for y in range(y1,y2)) for x in range(64)]
        return sum(x*w for x,w in enumerate(weights))/max(1,sum(weights))
    if center(0,12)<center(17,38)-4:
        im=ImageOps.mirror(im)
    im.thumbnail((740,1080),Image.Resampling.LANCZOS)
    return quality,im


def fetch(url):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc!="images.rawpixel.com":
        raise ValueError("Unknown image origin")
    with requests.get(url,timeout=(3,5),stream=True,allow_redirects=False) as response:
        if response.status_code!=200 or not response.headers.get("Content-Type","").startswith("image/"):
            raise ValueError("No image")
        data=bytearray()
        for block in response.iter_content(65536):
            data.extend(block)
            if len(data)>4_000_000:
                raise ValueError("Image too large")
        return cutout(data)


def best(role,description,used,deadline):
    response=requests.get("https://api.openverse.org/v1/images/",timeout=(3,6),allow_redirects=False,
                          params=dict(q=role,source="rawpixel",license="cc0,pdm",extension="png",
                                      page_size=12,mature="false"))
    response.raise_for_status()
    rows=response.json()["results"]
    ranked=sorted(((relevance(r,role,description),r) for r in rows if r.get("id") not in used),
                  key=lambda pair:pair[0],reverse=True)
    winner=None
    for score,row in ranked[:4]:
        if not score or time.monotonic()>=deadline:
            break
        try:
            quality,im=fetch(row["url"])
        except (OSError,ValueError,KeyError,Image.DecompressionBombError,requests.RequestException):
            continue
        if not winner or score+quality>winner[0]:
            winner=(score+quality,im,{k:row.get(k) for k in ("id","title","license","foreign_landing_url")})
    return winner


def select(item,art,folder,cache=None):
    """Reuse a winning design across scenes and episodes. Never assign a weak match."""
    sources={}
    used=set()
    deadline=time.monotonic()+30
    for name,desc in item["cast"].items():
        if name in art:
            continue
        role=role_for(name,desc)
        if not role:
            continue
        selected=next((label for label in STORYBOOK if label in desc.casefold()),None)
        if selected:
            kind,uid,source=STORYBOOK[selected]
            if uid not in used and role==kind:
                art[name]=str(ART/f"storybook-{kind}.png")
                sources[name]=dict(id=uid,title=selected,license="cc0",
                                   foreign_landing_url="https://www.rawpixel.com/image/"+source)
                used.add(uid)
                continue
        key=sha256((name.casefold()+"\n"+desc.casefold()).encode()).hexdigest()[:32]
        path=Path(folder)/("cast-"+key+".png")
        try:
            if cache:
                dest=Path(cache)/path.name
                if dest.is_file() and dest.with_suffix(".json").is_file():
                    meta=json.loads(dest.with_suffix(".json").read_text())
                    if meta["id"] not in used:
                        sources[name]=meta
                        art[name]=str(dest)
                        used.add(meta["id"])
                        continue
            if time.monotonic()>=deadline:
                continue
            winner=best(role,desc,used,deadline)
            if not winner:
                continue
            _,im,meta=winner
            im.save(path)
            art[name]=str(path)
            sources[name]=meta
            used.add(meta["id"])
            if cache:
                dest.parent.mkdir(exist_ok=True)
                if (shutil.disk_usage(cache).free>65_000_000 and not dest.exists()
                        and sum(p.stat().st_size for p in dest.parent.glob("cast-*.png"))+path.stat().st_size<=12_000_000):
                    shutil.copyfile(path,dest)
                    dest.with_suffix(".json").write_text(json.dumps(meta))
        except (OSError,ValueError,KeyError,TypeError,requests.RequestException):
            continue
    return sources
