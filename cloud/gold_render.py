"""Creator Hour audio, word timing, contact sheets and vertical H.264 delivery."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import wave
from dataclasses import replace

import numpy as np
from PIL import Image
from purffle_shorts import sfx
from purffle_shorts.config import Settings
from purffle_shorts.render import mix_audio
from chintu_render import take, RATE
from series_render import soundtrack
from gold_stage import Cards


def performance(folder, item):
    with ThreadPoolExecutor(2) as pool:
        clips = list(pool.map(lambda j: take(folder, ("narrator_f", *item["lines"][j][:2]), j),range(10)))
    gaps = np.array([.19,.19,.16,.22,.13,.13,.15,.19,.21,.55])
    durations = np.array([len(c)/RATE for c in clips])
    seconds = max(32,min(40,37.1 if durations.sum()>31 else durations.sum()+3.6))
    rate = max(.94,durations.sum()/(seconds-gaps.sum()))
    if rate>1.31:
        raise ValueError("Narration too long")
    durations /= rate
    frames = np.rint(np.cumsum(np.r_[0,durations+gaps+(seconds-durations.sum()-gaps.sum())/10])*30).astype(int)
    times = (frames/30).tolist()
    pcm = np.zeros(frames[-1]*1600,dtype="<i2")
    ends=[]
    for j, clip in enumerate(clips):
        samples = subprocess.check_output(["ffmpeg","-v","error","-f","f32le","-ar","48000","-i","-",
            "-af",f"atempo={rate}","-f","f32le","-"],input=clip.astype("<f4").tobytes())
        clip = np.frombuffer(samples,"<f4")
        pos=frames[j]*1600+1950
        if pos+len(clip)>frames[j+1]*1600:
            raise ValueError("Overlapping speech")
        pcm[pos:pos+len(clip)] = clip.clip(-32000,32000)
        ends.append((pos+len(clip))/RATE)
    with wave.open(str(folder/"speech.wav"),"wb") as out:
        out.setparams((1,2,RATE,0,"NONE",""))
        out.writeframes(pcm.tobytes())
    return times, ends


def produce(folder, item, number, settings, preview=False, progress=None):
    folder.mkdir(parents=True,exist_ok=True)
    times,ends=performance(folder,item)
    seconds=times[-1]
    director=Cards(item,times,ends,number)
    sheet=Image.new("RGB",(1080,768))
    for j in range(10):
        im = director.frame(times[j]+.67*(times[j+1]-times[j]))
        if not j:
            im.save(folder/"cover.jpg",quality=94)
        sheet.paste(im.resize((216,384)),(216*(j%5),384*(j//5)))
    sheet.save(folder/"board.jpg",quality=92)
    if preview:
        return
    if progress:
        progress("render",72,"")
    seed=1110+number
    events=[(.03,"hit"),(times[1]*.39,"pop"),(times[2]+.23,"pop"),(times[3]+.29,"whoosh")]
    events.extend((times[j]+(times[j+1]-times[j])*.36,"pop") for j in range(4,8))
    events.extend([(times[8],"whoosh"),(times[9],"hit")])
    score=soundtrack(folder/"score.wav",seconds,seed,times[4:8])
    effects=sfx.track(events,seconds,folder/"effects.wav",seed=seed)
    audio=mix_audio(replace(settings,music_volume=.092,sfx_volume=.38),folder/"speech.wav",
                    seconds,score,folder,effects)
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-r","30",
         "-s","720x1280","-i","-","-i",str(audio),"-vf","scale=1080:1920:flags=bicubic",
         "-c:v","libx264","-preset","veryfast","-crf","22","-maxrate","1100k","-bufsize","1800k",
         "-threads","1","-x264-params","rc-lookahead=4:ref=1:bframes=2","-pix_fmt","yuv420p",
         "-c:a","aac","-ar","48000","-b:a","128k","-movflags","+faststart",str(folder/"short.mp4")]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for j in range(round(seconds*30)):
            proc.stdin.write(director.frame(j/30).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Creator Hour encode failed")
    def stamp(t):
        sec,ms=divmod(round(t*1000),1000)
        return f"00:00:{sec:02},{ms:03}"
    (folder/"captions.srt").write_text("".join(
        f"{j+1}\n{stamp(times[j])} --> {stamp(ends[j])}\n{line[1]}\n\n" for j,line in enumerate(item["lines"])))
    meta=dict(animation_engine="CreatorHour",number=number,script=item,description=item["caption"],
              duration=seconds,voice="edge:hi-IN-SwaraNeural",caption_language="hi-Latn",times=times)
    (folder/"metadata.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False))


if __name__=="__main__":
    import sys
    from creator_hour import LAUNCH
    for arg in sys.argv[1:]:
        if arg.isdecimal():
            n=int(arg)-1
            produce(Path.cwd()/arg,LAUNCH[n],n,Settings.from_env(),"--preview" in sys.argv)
            print("Completed",n+1,flush=True)
