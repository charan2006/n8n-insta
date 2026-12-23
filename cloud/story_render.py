"""One-pass portrait animation, timed to the actual Hindi performance."""
import json
from pathlib import Path
from dataclasses import replace

from purffle_shorts import sfx
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode
from purffle_shorts.timing import srt
from chintu_render import record
from series_render import soundtrack
import stories


def perform(item,folder,voice=None):
    female = voice=="hi-IN-SwaraNeural" if voice else item["seed"]%2
    actor = "narrator_f" if female else "narrator_m"
    roles = {"narrator":actor,"chintu":"narrator_m","bot":"narrator_f","teacher":"teacher"}
    lines = [[roles[role],hi,en] for role,hi,en in item["lines"]]
    return record(folder,dict(lines=lines))


def produce(job,settings,progress,item=None,folder=None):
    from story_art import Director
    folder = folder or Path.cwd()
    if item is None:
        progress("script",0,"")
        item = stories.write(job,settings)
    if item.get("ensemble"):
        from ensemble_audio import produce as animate
        return animate(job,item,settings,folder,progress)
    progress("voice",0,"")
    seconds,starts,chunks,mouth = perform(item,folder,job.get("voice") if not job.get("scheduled_at") else None)
    if seconds>60:
        raise ValueError("Story too long")
    seed = item["seed"]
    music = soundtrack(folder/"score.wav",seconds,seed,starts)
    kind = item["edit"]
    hits = {"comic","masala"}
    events = [(0.04,"hit")]+[(mark,"whoosh" if i%2 else "pop") for i,mark in enumerate(starts[1:])]
    if kind in hits:
        events.extend((s+.21,"hit") for s in starts[2::3])
    fx = sfx.track(events,seconds,folder/"effects.wav",seed=seed)
    audio = mix_audio(replace(settings,music_volume=.135,sfx_volume=.73 if kind in hits else .46),
                      folder/"conversation.wav",seconds,music,folder,fx)
    encode(folder/"short.mp4",settings,seconds,audio,lambda:Director(item,starts+[seconds],chunks,mouth),
           lambda u:progress("render",72+u*20,""))
    (folder/"captions.srt").write_text(srt(chunks))
    meta = dict(title=item["title"],part=job.get("part"),script=item,description=item["caption"],
                duration=seconds,animation_engine="StoryMotion",caption_language="en",starts=starts,
                voice="edge:hi-IN-MadhurNeural/hi-IN-SwaraNeural")
    (folder/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2))
