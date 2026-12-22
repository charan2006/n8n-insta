"""Phone-directed sketches: use supplied lines, infer only staging and reactions."""
import json
from dataclasses import replace
from math import sin
from pathlib import Path

from PIL import ImageDraw
from purffle_shorts import sfx
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode, stamp
from purffle_shorts.timing import srt

import chintu
import scripted
from chintu_cast import Duo, CREAM, GOLD, LED
from chintu_render import record
from chintu_stage import NIGHT, label, room, subtitle
from series_render import soundtrack


def reaction(text, index):
    words = text.lower().split()
    if any(w.strip(".,?!") in ("error","crash","panic","failed","late","dead","deadline") for w in words):
        return "panic","head"
    if "?" in text:
        return "worry","shrug"
    if "!" in text:
        return "grin","cheer"
    return [("grin","point"),("shock","idle"),("smug","type"),("blank","shrug")][index%4]


class Performance:
    def __init__(self, item, times, mouth, chunks):
        self.item, self.times, self.mouth, self.chunks = item, times, mouth, chunks
        self.bg = room((int(item["part"].split("/")[0])-1)%7+1, False)
        self.g = Duo()

    def frame(self, t):
        i = max(j for j,start in enumerate(self.times[:-1]) if t>=start)
        u = (t-self.times[i])/(self.times[i+1]-self.times[i])
        speaker, _, text = self.item["lines"][i]
        im = self.bg.copy()
        d = ImageDraw.Draw(im)
        volume = float(self.mouth[round(30*t)])
        people = self.g.play(0,i,t,u,speaker,volume,reaction(text,i))
        im.paste(people,(0,145),people)
        label(d,512,181,"PART  "+self.item["part"],42,LED,830,stroke=4)
        label(d,512,274,self.item["title"],85,GOLD,858,stroke=5)
        d.rectangle((0,1178,1080,1920),NIGHT)
        d.rectangle((0,1178,1080,1191),"#ec9965")
        for k in range(45):
            x = 147+17*k
            h = 7+volume*38*(1+sin(t*13+k*.71))*.5
            d.rounded_rectangle((x,1260-h,x+9,1260+h),4,LED if speaker=="bot" else GOLD)
        chunk = self.chunks[i]
        active = max((k for k,w in enumerate(chunk.words) if w.start<=t),default=0)
        stamp(im,subtitle(tuple(w.text for w in chunk.words),active,speaker),515,1433)
        if i==len(self.chunks)-1:
            label(d,515,1584,"Like & share  •  Follow for more parts",36,CREAM,798)
        return im


def produce(job, settings, progress):
    folder = Path.cwd()
    progress("captions",0,"")
    item = scripted.captions(json.loads(job["script"]),settings)
    progress("voice",0,"")
    seconds, starts, chunks, mouth = record(folder,item)
    music = soundtrack(folder/"score.wav",seconds,job["part"],starts)
    fx = sfx.track(sfx.events_for(scene_starts=starts[1:],hook=True),seconds,folder/"effects.wav")
    audio = mix_audio(replace(settings,music_volume=.12),folder/"conversation.wav",seconds,music,folder,fx)
    encode(folder/"short.mp4",settings,seconds,audio,
           lambda: Performance(item,starts+[seconds],mouth,chunks),lambda u: progress("render",72+u*20,""))
    (folder/"captions.srt").write_text(srt(chunks))
    description = f"{job['topic']}\n\n{chintu.CTA}\n\n#ChintuAndBot #AnimatedReels #ReelsIndia"
    meta = dict(part=job["part"],script=item,description=description,animation_engine="Studio3D",
                caption_language="en",voice="edge:hi-IN-MadhurNeural/hi-IN-SwaraNeural")
    (folder/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False))
