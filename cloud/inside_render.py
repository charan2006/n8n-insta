"""Performance and audio passes for the daily Inside Out miniature studio."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import wave
from math import tau
import numpy as np

RATE = 48000


def record(folder, item):
    from chintu_render import take
    folder.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(2) as pool:
        takes = list(pool.map(lambda i: take(folder, ("narrator_m", *item["lines"][i][:2]), i),
                              range(len(item["lines"]))))
    lengths = np.array([len(c)/RATE for c in takes])
    gaps = np.array([.23, .37, .24, .31, .59, .28, .33, .76])
    obj = item["obj"]
    gaps[{0:4, 1:5, 2:6, 3:6, 4:5, 5:7, 6:7}[obj]] += [1, 1, 3.1, 1.6, 1.1, 1.55, 1.6][obj]
    tempo = max(1, sum(lengths)/(30-gaps.sum()))
    if tempo > 1.34:
        raise ValueError("Voice take too long")
    lengths /= tempo
    durations = lengths+gaps+max(0, 30-lengths.sum()-gaps.sum())/8
    frames = np.round(np.cumsum(np.r_[0, durations])*30).astype(int)
    times = (frames/30).tolist()
    ends = []
    track = np.zeros(frames[-1]*1600, dtype="<i2")
    for j, clip in enumerate(takes):
        if tempo > 1:
            clip = np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-f","f32le",
                "-ar","48000","-i","-","-af",f"atempo={tempo}","-f","f32le","-"],
                input=clip.astype("<f4").tobytes()), "<f4")
        start = frames[j]*1600+2400
        track[start:start+len(clip)] = np.clip(clip, -32000, 32000)
        ends.append((start+len(clip))/RATE)
    with wave.open(str(folder/"speech.wav"), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes(track.tobytes())
    data = dict(item, times=times, ends=ends)
    (folder/"session.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(item["title"], times, round(tempo, 2), flush=True)
    return data


def score(data):
    s, e, obj = data["times"], data["ends"], data["obj"]
    # Time, pitch, physical target, force. The same events also drive the animation.
    events = []

    def play(t, notes, step, force=1):
        for n, (freq, k) in enumerate(notes):
            events.append((t+n*step, freq, k, force))

    if obj == 0:
        play(s[3]+.63, [(587, 1), (740, 2), (587, 1)], .62)
        play(s[4]+.98, [(440, 0)], 0)
        play(e[4]-.02, [(988, 3)], 0)
        play(s[5]+.37, [(988, 3), (440, 0)], .71, .65)
        play(e[7]-.56, [(440, 0), (587, 1), (740, 2), (988, 3)], .38)
    elif obj == 1:
        for t in (.36, s[3]+.58, s[4]+.3, e[5], e[6], e[7]):
            play(t, [(1060, int(t>=e[6]))], 0)
    elif obj == 2:
        def bars(t, sequence, step):
            play(t,[([523,659,784][k], k) for k in sequence],step)
        bars(e[1]-.11, [0], 0)
        bars(s[2]+.53, [0], 0)
        bars(s[4]+.44, [0, 1], .59)
        bars(s[5]+1.15, [2], 0)
        melody = [1,1,1,None,1,1,1,None,1,2,0]
        if data["index"]>=7:
            melody = np.random.default_rng(data["index"]).integers(0,3,10).tolist()
        for j, k in enumerate(melody):
            if k is not None:
                bars(e[6]+.11+j*.285, [k], 0)
    elif obj == 3:
        for j in (0, 4, 6):
            play(e[j]-.7 if j!=6 else e[j], [(f*(1.35 if j==6 else 1),0)
                 for f in (330,392,494,440,392)], .164 if j==6 else .222, .67)
    elif obj == 4:
        for j, force in [(2,.52),(3,.45),(4,.61),(5,1),(6,.78),(7,.95)]:
            play((e[j]-.22 if j in (2,5,7) else s[j]+.41),[(160,0)],0,force)
    elif obj == 5:
        start = s[5]
        for step, a, b in [(.65, .2, start), (.335, start, 30)]:
            for n, t in enumerate(np.arange(a,b,step)):
                play(t, [(998 if n%2 else 1250,n%2)],0,.68)
    elif obj == 6:
        for j in (0,1,2,5,6):
            play(e[j]-.26, [(440 if j>=5 else 220,int(j>=5))],0)
        play(e[7]-.32,[(220,0),(440,1),(220,0),(440,1)],.56)
    return sorted(events)


def mix(folder, data, events):
    rng = np.random.default_rng(170+data["index"])
    samples = np.zeros(RATE*30, dtype="f4")
    obj = data["obj"]
    def add(t, sound):
        p = round(t*RATE)
        segment = samples[p:p+len(sound)]
        segment += sound[:len(segment)]

    for t, f, k, force in events:
        u = np.arange(2*RATE)/RATE
        envelope = [2, 2.5 if not k else 52, 3, 8, 12, 61, 3][obj]
        r = [2.75, 1.645, 3.96, 2, 1.61, 1.92, 2][obj]
        tone = np.sin(tau*f*u)+.4*np.sin(tau*f*r*u)*np.exp(-3*u)
        tone += .24*np.sin(tau*f*(3 if obj in (3,6) else 4.73)*u)*np.exp(-6*u)
        noise = rng.normal(size=len(u))
        if obj == 4:
            tone += .46*noise*np.exp(-6*u)+np.sin(tau*(f*.51+45*np.exp(-u*50))*u)
        if obj == 5:
            tone += .62*noise
        gain = .23 if obj!=4 else .15
        add(t, force*(gain*tone*np.minimum(u*1270,1)*np.exp(-u*envelope)+.11*noise*np.exp(-u*199)))
        if obj == 1:
            add(t-.069,.17*np.sin(tau*510*u)*np.exp(-u*120))
    for j, t in enumerate(data["times"][:-1]):
        u = np.arange(22000)/RATE
        hiss = np.convolve(rng.normal(size=len(u)),np.ones(80)/80,"same")
        add(t,.26*hiss*np.sin(np.pi*u/.46)**2)
    if obj == 0:
        wind = np.convolve(rng.normal(size=samples.size),np.ones(155)/155,"same")
        samples += wind*(.051+.042*np.sin(np.arange(samples.size)*tau/RATE*.41))
    with wave.open(str(folder/"effects.wav"),"wb") as out:
        out.setparams((1,2,RATE,0,"NONE",""))
        out.writeframes(np.clip(samples*32767,-32500,32500).astype("<i2").tobytes())
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(folder/"speech.wav"),"-i",str(folder/"effects.wav"),
        "-filter_complex","amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.7:LRA=9",
        "-ar","48000",str(folder/"mix.wav")],check=True)


def produce(folder, data, preview=False, low=False):
    from inside_stage import Studio
    from PIL import Image
    events = score(data)
    if not preview:
        mix(folder,data,events)
    studio = Studio(data,events,low)
    try:
        if preview:
            board = Image.new("RGB",(4*252,2*448))
            for i,(a,b) in enumerate(zip(data["times"],data["times"][1:])):
                im = studio.frame(a+(b-a)*.56)
                board.paste(im.resize((252,448)),(i%4*252,i//4*448))
                if i == 0:
                    im.save(folder/"cover.jpg",quality=95)
            board.save(folder/"board.jpg",quality=93)
            return
        w,h = studio.size
        cmd = ["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}",
            "-r","30","-i","-","-i",str(folder/"mix.wav"),"-vf","scale=1080:1920:flags=bicubic",
            "-c:v","libx264","-preset","veryfast" if low else "fast","-crf","17",
            "-maxrate","5700k","-bufsize","6500k","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k",
            "-movflags","+faststart"]
        if low:
            cmd += ["-threads","1","-x264-params","rc-lookahead=3:ref=1:bframes=0"]
        with subprocess.Popen(cmd+[str(folder/"short.mp4")],stdin=subprocess.PIPE) as proc:
            for j in range(900):
                proc.stdin.write(studio.frame(j/30).tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Inside Out encode failed")
    finally:
        studio.ctx.release()
    def stamp(t):
        seconds, millis = divmod(round(t*1000),1000)
        return f"00:00:{seconds:02},{millis:03}"
    subs = "".join(f"{i+1}\n{stamp(data['times'][i])} --> {stamp(data['ends'][i])}\n{en}\n\n"
                   for i, (_,_,en) in enumerate(data["lines"]))
    (folder/"captions.srt").write_text(subs)
    info = dict(animation_engine="InsideOut",script=data,voice="edge:hi-IN-MadhurNeural",
                description=data["caption"],caption_language="en",duration=30)
    (folder/"metadata.json").write_text(json.dumps(info,ensure_ascii=False,indent=2))
