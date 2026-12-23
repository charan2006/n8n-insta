"""Cinematic portrait stage. Blocking is independent of both speech and edit presets."""
from bisect import bisect_right
from math import ceil, cos, pi, sin, tau
from random import Random
import re

from PIL import Image, ImageColor, ImageDraw

import ensemble
from ensemble_cast import design, rig, load_art
from story_art import backdrop, captions, optics, title
from story_cast import Pen


def plan(item,starts):
    duration=item.get("duration",30)
    cues=[]
    for note in item["directions"]:
        at=note["at"] if note["at"] is not None else starts[min(note["line"],len(starts)-1)]
        text=ensemble.KNOWN.sub(lambda m:ensemble.canonical(m[0]),note["text"])
        cues.append((at,note["end"],text))
    cues.sort(key=lambda c:c[0])
    boundaries=[0]
    for at in sorted({n for cue in cues for n in cue[:2] if n is not None}):
        if at-boundaries[-1]>=2 and duration-at>=2:
            boundaries.append(at)
    boundaries.append(duration)
    cuts=[]
    for a,b in zip(boundaries,boundaries[1:]):
        count=max(ceil((b-a)/4),round((b-a)/3))
        cuts.extend(a+i*(b-a)/count for i in range(count))
    shots=[]
    place=item["place"]
    order=list(item["cast"])
    for i,(a,b) in enumerate(zip(cuts,cuts[1:]+[duration])):
        text="; ".join(s for t,end,s in cues if a<=t<b or end and t<a<end)
        explicit=ensemble.match(ensemble.CAMERAS,text)
        camera=explicit or ("wide","close","shoulder","reaction","two","duel","wide","reaction","close","wide")[i%10]
        if not explicit and shots and camera==shots[-1]["camera"]:
            camera="two" if camera!="two" else "wide"
        line=max(0,bisect_right(starts,(a+b)*.5)-1)
        role,spoken,sub=item["lines"][line]
        location=ensemble.match(ensemble.LOCATIONS,text)
        if location=="portal" and not re.search(r"\bportal\b",text,re.I):
            location=None
        place=location or (ensemble.match(ensemble.LOCATIONS,spoken+" "+sub)
                                                         if not item["directions"] else None) or place
        effect=ensemble.match({"lightning":"lightning|thunder|बिजली","energy":"spell|energy|spark|magic|beam|शक्ति"},text)
        for name in list(order):
            for idx,position in ((0,"left"),(-1,"right"),(len(order)//2,"cent(?:er|re)")):
                if re.search(rf"\b{re.escape(name)}\s+(?:(?:on|at|stands|stage|the)\s+)*{position}\b|\b{position}:\s*{re.escape(name)}\b",text,re.I):
                    old=order.index(name)
                    order[old],order[idx]=order[idx],order[old]
        lead=role if role in order else item["addresses"][line] or next(iter(order),None)
        listener=next((k for k in [item["addresses"][line],*order] if k and k!=lead),None)
        group=order.copy() if camera=="wide" or not listener else sorted([lead,listener],key=order.index)
        shots.append(dict(start=a,end=b,camera=camera,place=place,lead=lead,listener=listener,
                          group=group,order=order.copy(),effect=effect,direction=text))
    return shots


PALETTES={
    "lab":("#050e28","#165379","#63f6fa","#16435d"),
    "hq":("#070f30","#243569","#ff9571","#312955"),
    "ruins":("#20102b","#ac3446","#ffbc51","#3f1c36"),
    "battleworld":("#110527","#962052","#ffb353","#391634"),
    "cosmos":("#050a27","#3a288a","#f877ba","#331541"),
    "portal":("#17062d","#57208b","#ff97ed","#3e175e"),
}


def set_art(place,seed):
    if place not in PALETTES:
        return backdrop(place,seed)
    rng=Random(seed)
    colors=PALETTES[place]
    strip=Image.new("RGB",(1,6))
    strip.putdata([ImageColor.getrgb(c) for c in (*colors,colors[-1],"#060922")])
    im=strip.resize((1080,1920),Image.Resampling.BICUBIC)
    p=Pen(ImageDraw.Draw(im,"RGBA"))
    for j in range(150):
        p.oval(rng.randrange(540),rng.randrange(540),j%3*.56+.3,j%3*.56+.3,"#fffbec80")
    if place in ("cosmos","battleworld","portal"):
        for n in range(9):
            p.oval(385,249,149+n*3,149+n*3,"#ffc8960c")
        p.oval(385,249,149,149,"#ffcea2")
        p.oval(369,259,145,145,"#4b1d68" if place=="cosmos" else "#652552")
        for n in range(23):
            x,y=rng.randrange(550),rng.randint(195,590)
            r=rng.randint(5,24)
            p.poly([(x-r,y),(x+r*.75,y-r*.46),(x+r,y),(x,y+r*1.6)],"#281641","#c65d99",1)
    if place in ("ruins","hq","battleworld"):
        for j in range(2):
            for x in range(-12,560,37):
                y=rng.randint(245,483)+j*72
                p.poly([(x,y),(x+12,y+19),(x+21,y-8),(x+36,y+3),(x+36,702),(x,700)],
                       ("#392549","#171734")[j])
                for z in range(y+36,609,15):
                    if rng.random()<.52:
                        p.box(x+13,z,8,2,0,rng.choice(("#ffa743","#f67846","#8d5e75")))
    if place in ("lab","hq"):
        for side in (-1,1):
            pt=lambda x,y:(270+x*side,y)
            for j in range(4):
                x=102+j*66
                p.poly([pt(x,60),pt(x+35,0),pt(x+33,590),pt(x,614)],"#142541")
                p.line([pt(x,67),pt(x,562)],"#82effb",3)
                p.line([pt(x+9,85),pt(x+9,580)],"#375277",7)
            for j in range(3):
                y=219+j*104
                x=270+side*181
                p.box(x,y,72,43,6,"#082040cf","#7eecff",1)
                for z in range(6):
                    p.box(x-34,y-23+z*9,rng.randint(4,30),1,0,"#78f5ff99")
                p.oval(x+30,y,21,21,None,"#7cf3ff",2)
                p.sun(x+30,y,14,6,"#d1ffff")
        p.poly([(0,0),(540,0),(540,102),(365,169),(174,169),(0,102)],"#101b35")
        for j in range(5):
            p.line([(0,16+j*16),(178,98+j*16),(362,98+j*16),(540,16+j*16)],"#6df9ff" if j==3 else "#29466b",3)
    for j in range(3):
        p.poly([(x,560+41*j+25*sin(x*.019+j)+rng.random()*17) for x in range(-1,552,12)]+[(550,960),(0,960)],
               ("#3e295b","#202044","#15172f")[j])
    for j in range(-7,8):
        p.line([(270+18*j,623),(270+j*138,960)],colors[2]+"52",1.2)
    for j in range(9):
        y=625+j*j*5
        p.line([(0,y),(540,y)],colors[2]+"36",2)
    for r in (234,248,318):
        p.oval(270,733,r,r*.29,None,colors[2]+"7a",2)
    for j in range(100):
        x,y=rng.randrange(540),rng.randrange(600,959)
        p.box(x,y,rng.randint(1,22),1,0,"#dbeeff15")
    return im


def atmosphere(p,shot,t,local):
    place=shot["place"]
    c=PALETTES.get(place,PALETTES["lab"])[2]
    if place in ("lab","portal","battleworld") or "portal" in shot["direction"].lower():
        for r in range(6):
            p.oval(270,399,141+7*r,171+8*r,c+"0d")
        p.oval(270,399,137,166,"#111335ba",c,4)
        for j in range(3):
            phase=t*(.43 if j%2 else -.32)
            r=144+12*j+sin(t*3)*3
            for n in range(30):
                a=phase+n*tau/30
                p.line([(270+sin(a+v)*r,399+cos(a+v)*r*1.19) for v in (0,.06,.14)],c if n%3 else "#fff7ce",2+j)
        p.line([(270,175),(270,642)],c+"54",15)
        p.line([(270,175),(270,642)],"#fffde6bb",3)
    if "starlight" in shot["direction"].lower():
        for j in range(42):
            x=(67*j+11*sin(j+t))%540
            y=(129*j-18*t)%550
            r=(5+4*sin(t*5+j))*min(1,local*2)
            p.oval(x,y,2*r,2*r,"#ffbf491f")
            p.sun(x,y,r,4,"#fff6b6",.26,t*.5)
    if shot["effect"]=="lightning":
        rng=Random(int(t*12))
        for j in (-1,1):
            pts=[(270+j*(155-8*n+rng.randint(-33,33)),96+n*28) for n in range(18)]
            p.line(pts,"#66dfff83",12)
            p.line(pts,"#fbf6ff",3)
    for j in range(51):
        x=(j*237+sin(t+j)*29)%550
        y=(j*49-t*(29+4*(j%9)))%940
        p.line([(x,y),(x+1,y+3+j%6)],c+"ac",1+j%2)


def positions(shot,speaker,target):
    kind=shot["camera"]
    order=shot["order"]
    group=shot["group"].copy()
    if speaker in order and (speaker not in group or target and target not in group):
        group=sorted([speaker,target],key=order.index) if target else order
    if not group:
        return []
    if len(group)==1:
        return [(group[0],270,401,1.35 if kind=="wide" else 2.45,1,False)]
    if kind=="wide" or len(group)>2:
        size=min(1.32,3.06/len(group))
        return [(name,(i+.5)*540/len(group),409-32*(i%2),size,1 if i<len(group)/2 else -1,False)
                for i,name in enumerate(group)]
    if kind in ("duel","two"):
        return [(name,123+294*i,411+i*19,1.85 if kind=="duel" else 1.51,1-2*i,False)
                for i,name in enumerate(group)]
    focal=shot["listener"] if kind=="reaction" else shot["lead"]
    if focal not in group:
        focal=group[0]
    left=group.index(focal)==0
    side=1 if left else -1
    return [(focal,270-side*75,430,2.68 if kind=="close" else 2.15,side,False),
            (group[1-group.index(focal)],270+side*(222 if kind=="shoulder" else 178),
             526 if kind=="shoulder" else 448,2.37 if kind=="shoulder" else 1.11,-side,kind=="shoulder" and speaker==focal)]


class Director:
    def __init__(self,item,shots,starts,chunks,jaw,shapes,art):
        self.item,self.shots,self.starts,self.chunks=item,shots,starts,chunks
        self.jaw,self.shapes=jaw,shapes
        self.specs={n:design(n,s,i) for i,(n,s) in enumerate(item["cast"].items())}
        self.sprites={n:load_art(path) for n,path in art.items()}
        self.place=None
        self.cuts=[s["start"] for s in shots]

    def frame(self,t):
        i=max(0,bisect_right(self.cuts,t)-1)
        s=self.shots[i]
        local=t-s["start"]
        u=local/(s["end"]-s["start"])
        item=self.item
        j=max(0,bisect_right(self.starts,t)-1)
        role,spoken,sub=item["lines"][j]
        target=item["addresses"][j]
        chunk=self.chunks[j]
        beat=min(1,max(0,(t-chunk.start)/(chunk.end-chunk.start)))
        if s["place"]!=self.place:
            self.place=s["place"]
            self.bg=set_art(self.place,item["seed"])
        im=self.bg.copy()
        atmosphere(Pen(ImageDraw.Draw(im,"RGBA")),s,t,local)
        if "two suns" in sub.lower():
            p=Pen(ImageDraw.Draw(im,"RGBA"))
            for side in (-1,1):
                for r in range(9):
                    p.oval(270+side*118,383-121*beat,42+r*5,42+r*5,"#ffb5271f")
                p.oval(270+side*118,383-121*beat,42,42,"#fff4a3","#ffd14a",4)
        frame=min(len(self.jaw)-1,round(t*30))
        for name,x,y,k,flip,back in positions(s,role,target):
            sprite=self.sprites.get(name)
            if s["camera"]=="wide" and hasattr(sprite,"kind"):
                scale={"wizard":.76,"owl":.80,"robot":.87}[sprite.kind]
                x=270+(x-270)*.88
                y+=-46 if sprite.kind=="owl" else 285*k*(1-scale)
                k*=scale
            talking=role==name and chunk.start<=t<chunk.end
            mood="shock" if "?" in sub or (name==target and "!" in sub) else "angry" if "!" in sub else "smile" if i%3==0 else "calm"
            cues=[piece.lower() for piece in re.split(r"[,.;]",s["direction"]) if name.casefold() in piece.casefold()]
            action=" ".join(cues) or ("point" if talking and j%3==1 else "guard" if name==target and mood=="shock" else "")
            rig(im,name,self.specs[name],sprite,x,y,k,flip,t,talking,
                self.jaw[frame] if talking else 0,self.shapes[frame]>0,mood,action,beat,back)
        im=optics(im,item["edit"],i,t,local,u,item["seed"],panels=True)
        d=ImageDraw.Draw(im,"RGBA")
        p=Pen(d)
        if s["effect"] and local<.52:
            p.box(270,480,271,481,0,(182,245,255,round(75*sin(local*pi/.52)**2)))
        if item["fan"]:
            p.box(270,89,144,18,18,"#0c1125ec","#ffc96f",1)
            title(d,270,88,"FAN THEORY   /   FICTIONAL",15,"#ffda8a",261)
        heading=re.sub(r"\s*[-·:]\s*fan theory$","",item["title"],flags=re.I)
        title(d,270,136,"PART "+item["part"]+"    •    "+heading,21,"white",456,820,3)
        if chunk.start<=t<=chunk.end:
            captions(d,chunk,t,item["edit"])
            if role!="narrator":
                p.box(270,744,107,19,16,"#0d0d25e0",self.specs[role]["light"],1)
                title(d,270,743,role.upper(),19,self.specs[role]["light"],195)
        title(d,270,833,"@techwithus2025",15,"#fff4de",250,690,2)
        return im

    def close(self):
        self.sprites.clear()
