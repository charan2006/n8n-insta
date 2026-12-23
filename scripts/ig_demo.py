"""Produce the study-break demo in the existing Studio3D image, using the IG draft."""
import json
import sys
from math import sin, pi
from pathlib import Path

from PIL import Image, ImageDraw
from purffle_shorts import sfx
from purffle_shorts.config import Settings
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import ease, encode, stamp
from purffle_shorts.timing import srt

import ig_agent
from chintu_cast import Duo, GOLD, CREAM, LED
from chintu_render import record
from chintu_stage import room, label, star, subtitle, NIGHT, INK
from series_render import soundtrack

CANDIDATE = {
    "title":"The Stack Test",
    "hooks":[
        [2,"bot","Stop rereading your 12 pages of notes.","12 pages. Zero recall?"],
        [14,"bot","Still blank after 12 pages?","Exam tomorrow?"],
        [24,"bot","Your 12 pages of notes just failed you.","Close the notebook."],
    ],
    "body":[
        ["chintu","My exam's tomorrow, Bot!","EXAM IN THE MORNING"],
        ["bot","What's a stack?","What’s a stack?"],
        ["chintu","This?","A pile of notes?"],
        ["bot","Put the red plate on top of these 2 plates.","Red goes on last."],
        ["bot","Which comes off first?","Which one comes off first?"],
        ["chintu","Red! Wait. Last in, first out!","LAST IN, FIRST OUT"],
        ["bot","You just explained a stack without even opening your notes, Chintu.","STACK = LIFO"],
        ["chintu","Great. How many pages left?","Pages left to revise?"],
        ["bot","12.","Save this for exam week."],
    ],
}
SPEECH = [None,"कल एग्ज़ाम है, बॉट!", "स्टैक क्या है?", "ये?",
          "इन दो प्लेटों पर लाल प्लेट रखो।","पहले कौन सी उठेगी?",
          "लाल! लास्ट इन, फर्स्ट आउट!","बिना नोट्स देखे स्टैक समझा दिया, चिंटू।",
          "बढ़िया! कितने पन्ने बचे?", "बारह।"]
ACTING = [("smug","idle"),("panic","head"),("blank","idle"),("worry","shrug"),("smug","point"),
          ("worry","idle"),("grin","cheer"),("smug","idle"),("grin","point"),("panic","head")]
COPY = ("12 pages of notes. One question. Chintu freezes.\n\n"
        "Try this before your next exam: close the book and ask AI, "
        "“Quiz me on one concept at a time. Wait for my answer. If I get stuck, give me one hint.”\n\n"
        "Save this for exam week.\n\n#ChintuAndBot #StudyTips #ActiveRecall #DataStructures #CSStudent")


def plates(d, i, u, t):
    for j,(base,top) in enumerate([("#3439a7","#8897ff"),("#bb691d","#ffd96d"),("#af193b","#ff4960")]):
        lift = 0
        x = 483
        if j==2:
            if i==4:
                lift = 114*(1-ease((u-.25)*2))
                x += 343*(1-ease(u*1.8))
            if i==5:
                lift = 8+8*sin(t*7)
            if i>=6:
                off = ease(u*4) if i==6 else 1
                lift = off*(95+7*sin(t*5))
                x += 145*off
        y = 1142-j*62-lift
        for k in range(31,0,-3):
            d.ellipse((x-183+k,y-42+k,x+183-k,y+42+k),base)
        d.ellipse((x-187,y-45,x+187,y+45),top,CREAM,5)
        d.ellipse((x-147,y-32,x+147,y+32),base)
        d.ellipse((x-139,y-25,x+139,y+31),top)
        if j==2 and i>=6:
            for s in (-1,1):
                star(d,x+s*210,y,21+9*sin(t*8),GOLD)
    if i>=6:
        label(d,278,955,"FIRST OUT",38,LED,229,stroke=3)


def notes(d, i, u, t):
    for j in range(12):
        x = 240+13*sin(j*7)+10*sin(t*3)
        y = 1041-10*j
        if i==3:
            y -= 26*ease(u*5)
        d.rounded_rectangle((x,y,x+480,y+132),12,CREAM,"#c98c68",4)
    label(d,x+240,y+55,"12 PAGES" if i!=8 else "? PAGES",65,INK)
    d.line((x+85,y+103,x+390,y+103),"#ff5363",9)


class Study:
    def __init__(self, lines, times, mouth, chunks):
        self.g, self.bg = Duo(), room(3,False)
        self.lines, self.times, self.mouth, self.chunks = lines, times, mouth, chunks

    def frame(self,t):
        i = max(k for k,start in enumerate(self.times[:-1]) if t>=start)
        u = (t-self.times[i])/(self.times[i+1]-self.times[i])
        role,_,card = self.lines[i]
        im = self.bg.copy()
        d = ImageDraw.Draw(im)
        if i==9:
            for j in range(16):
                x,y = (j*245+55*sin(j+t*3))%1080, (j*313+640*t)%1260
                d.rectangle((x,y,x+105,y+142),CREAM)
                label(d,x+52,y+58,"12",55,INK)
        actors = self.g.play(0,i,t,u,role,float(self.mouth[round(t*30)]),ACTING[i])
        im.paste(actors,(-42,50),actors)
        d.rectangle((0,1116,1080,1920),NIGHT)
        d.rectangle((0,1116,1080,1129),"#ff935d")
        if 4<=i<=7:
            plates(d,i,u,t)
        else:
            notes(d,i,u,t)
        c = self.chunks[i]
        active = max((j for j,w in enumerate(c.words) if w.start<=t),default=0)
        stamp(im,subtitle(tuple(w.text for w in c.words),active,role),456,1332,.88)
        if i in (1,6,9):
            zoom = 1+.07*sin(pi*u)
            im = im.transform(im.size,Image.Transform.AFFINE,
                              (1/zoom,0,455*(1-1/zoom),0,1/zoom,836*(1-1/zoom)),Image.Resampling.BILINEAR)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((67,232,841,347),36,NIGHT)
        label(d,454,284,card,71 if i!=9 else 51,LED if i in (2,5,7,9) else GOLD,728)
        return im


def main():
    folder = Path.cwd()
    draft = ig_agent.check(CANDIDATE)
    lines = draft["lines"]
    item = dict(lines=[[role,hi or en,en] for hi,(role,en,_) in zip(SPEECH,lines,strict=True)],
                beats=[2.8,2.1,1.9,1.3,3.5,2.1,3.3,3.6,2.5,1.7])
    seconds,starts,chunks,mouth = record(folder,item)
    print("Duration",seconds,"Shots",starts,flush=True)
    settings = Settings.from_env()
    score = soundtrack(folder/"score.wav",seconds,422,starts[:4])
    events = [(0,"hit"),(starts[1],"pop"),(starts[3],"whoosh"),(starts[6],"pop"),(starts[9],"hit")]
    events.append((starts[4]+.75*(starts[5]-starts[4]),"pop"))
    fx = sfx.track(events,seconds,folder/"effects.wav",seed=42)
    audio = mix_audio(settings,folder/"conversation.wav",seconds,score,folder,fx)
    times = starts+[seconds]
    (folder/"captions.srt").write_text(srt(chunks))
    (folder/"instagram.txt").write_text(COPY+"\n")
    (folder/"script.txt").write_text(ig_agent.report(draft)+"\n\nRecorded dialogue and screen cues\n"+
        "\n".join(f"{start:.2f}s {role}: {speech} | {card}" for start,(role,speech,_),(_,_,card)
                  in zip(starts,item["lines"],lines,strict=True)))
    (folder/"draft.json").write_text(json.dumps(dict(draft=draft,times=times),ensure_ascii=False,indent=2))
    if "--preview" in sys.argv:
        stage = Study(lines,times,mouth,chunks)
        sheet = Image.new("RGB",(1350,960))
        for i,start in enumerate(starts):
            shot = stage.frame(start+(times[i+1]-start)*.58)
            sheet.paste(shot.resize((270,480)),((i%5)*270,(i//5)*480))
        sheet.save("storyboard.jpg",quality=95)
        stage.g.close()
        return
    encode(folder/"short.mp4",settings,seconds,audio,lambda:Study(lines,times,mouth,chunks),lambda _:None)


if __name__=="__main__":
    main()
