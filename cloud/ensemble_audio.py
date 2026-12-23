"""30 fps performance clock shared by the voices, captions, score and camera."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
import re
import subprocess
import wave

import edge_tts
import numpy as np
from purffle_shorts import sfx
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode
from purffle_shorts.timing import Chunk, estimate_timings, srt
from purffle_shorts.utils import with_retries

RATE=48000


def voices(item):
    hindi=any(re.search(r"[\u0900-\u097f]",row[1]) for row in item["lines"])
    male=["hi-IN-MadhurNeural"] if hindi else ["en-IN-PrabhatNeural","en-US-BrianNeural","en-US-AndrewNeural","en-US-EricNeural"]
    female=["hi-IN-SwaraNeural"] if hindi else ["en-IN-NeerjaNeural","en-US-AvaNeural","en-US-EmmaNeural","en-US-AriaNeural"]
    profiles={}
    for i,name in enumerate(dict.fromkeys([*item["cast"],*[row[0] for row in item["lines"]]])):
        desc=item["cast"].get(name,"").lower()
        feminine=bool(re.search(r"\b(woman|female|girl|she|queen|sister)\b",desc))
        if not re.search(r"\b(male|man|boy|he|king|brother)\b",desc) and not feminine:
            feminine=i%2==1
        pool=female if feminine else male
        j=sum(p["voice"] in pool for p in profiles.values())
        pitch=[0,-16,13,-8,21,-22,7,-12,17,-4,25,-26,4][j]
        profiles[name]=dict(voice=pool[j%len(pool)],pitch=f"{pitch:+}Hz",rate=f"{[3,-3,8,0,6][i%5]:+}%")
    return profiles


def take(folder,voice,text):
    key=hashlib.sha256(json.dumps([voice,text]).encode()).hexdigest()[:24]
    file=folder/(key+".mp3")
    timing=folder/(key+".json")
    def synthesize():
        stream=edge_tts.Communicate(text,boundary="WordBoundary",**voice)
        data,words=bytearray(),[]
        for block in stream.stream_sync():
            if block["type"]=="audio":
                data.extend(block["data"])
            elif block["type"]=="WordBoundary":
                words.append([block["offset"]/1e7,block["duration"]/1e7,block["text"]])
        if not data:
            raise RuntimeError("No speech")
        file.write_bytes(data)
        timing.write_text(json.dumps(words))
    if not file.exists() or not timing.exists():
        with_retries(synthesize,attempts=3,label="Dialogue")
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(file),"-ar",str(RATE),"-ac","1","-f","s16le","-"])
    pcm=np.frombuffer(raw,"<i2").astype("f4")
    audible=np.flatnonzero(abs(pcm)>125)
    start=max(0,audible[0]-2400)
    pcm=pcm[start:audible[-1]+4000]
    pcm*=23800/max(1,np.percentile(abs(pcm),99.95))
    return pcm,[(max(0,a-start/RATE),b,w) for a,b,w in json.loads(timing.read_text())]


def wav(path,pcm):
    with wave.open(str(path),"wb") as dst:
        dst.setparams((1,2,RATE,0,"NONE",""))
        dst.writeframes(pcm.clip(-32000,32000).astype("<i2").tobytes())
    return path


def performance(folder,item):
    seconds=item.get("duration",30)
    profiles=voices(item)
    with ThreadPoolExecutor(2) as pool:
        clips=list(pool.map(lambda row:take(folder,profiles[row[0]],row[1]),item["lines"]))
    total=sum(len(c) for c,_ in clips)/RATE
    tempo=max(.9,total/(seconds-.52-.14*len(clips)))
    if tempo>1.42:
        raise ValueError(f"Shorten the dialogue for {seconds} seconds")
    fitted=[]
    for pcm,marks in clips:
        raw=subprocess.check_output(["ffmpeg","-v","error","-f","f32le","-ar","48000","-i","-",
                                    "-af",f"atempo={tempo}","-f","f32le","-"],input=pcm.astype("<f4").tobytes())
        clip=np.frombuffer(raw,"<f4")
        fitted.append((clip,[(a/tempo,b/tempo,w) for a,b,w in marks]))
    lengths=np.array([len(c)/RATE for c,_ in fitted])
    spare=seconds-lengths.sum()
    if spare<.04*len(clips):
        raise ValueError("Speech overflow")
    weights=np.ones(len(clips))
    weights[-1]=1.6
    beats=lengths+spare*weights/weights.sum()
    frames=np.rint(np.r_[0,beats.cumsum()]*30).astype(int)
    starts=(frames[:-1]/30).tolist()
    track=np.zeros(RATE*seconds,"f4")
    shapes=np.zeros(seconds*30,"f4")
    chunks=[]
    for i,((clip,marks),(name,spoken,caption)) in enumerate(zip(fitted,item["lines"])):
        offset=frames[i]*1600+round(min(.37,(beats[i]-lengths[i])*.24)*RATE)
        if offset+len(clip)>frames[i+1]*1600:
            raise ValueError("Overlapping lines")
        track[offset:offset+len(clip)]=clip
        start=offset/RATE
        end=start+lengths[i]
        words=estimate_timings(caption.split(),lengths[i],0,0)
        for j,word in enumerate(words):
            if len(words)==len(marks) and spoken==caption:
                a,b,_=marks[j]
                word.start,word.end=min(lengths[i],a),min(lengths[i],a+b)
            word.start+=start
            word.end+=start
            word.speaker=name
        chunks.append(Chunk(words,start,end))
        for a,b,w in marks:
            left,right=round((start+a)*30),round(min(end,start+a+b)*30)
            if re.match(r"[bpmबपम]",w,re.I) and left<len(shapes):
                shapes[left]=-1
            if re.search(r"oo|ou|[ूुोौ]",w,re.I):
                shapes[left+1:right]=1
    wav(folder/"conversation.wav",track)
    power=np.sqrt(np.mean(track.reshape(-1,1600)**2,axis=1))
    jaw=np.convolve(np.clip(power/max(1,np.percentile(power,90)),0,1),[.14,.72,.14],"same")
    jaw[(power<115)|(shapes<0)]=0
    return profiles,starts,chunks,jaw,shapes


def score(folder,shots,seed):
    seconds=shots[-1]["end"]
    music=np.zeros(RATE*seconds,"f4")
    rng=np.random.default_rng(seed)
    def play(at,freq,length,level,pluck=False):
        pos=round(at*RATE)
        segment=music[pos:pos+int(length*RATE)]
        t=np.arange(len(segment))/RATE
        phase=2*np.pi*t*freq
        env=np.minimum(1,t*(180 if pluck else 3))*np.exp(-(5 if pluck else 1.9)*t/length)
        segment+=level*(np.sin(phase)+.35*np.sin(phase*1.004)+.21*np.sin(2*phase))*env
    for bar in range((seconds+2)//3):
        root=[73.42,58.27,65.41,55,73.42][bar%5]
        for interval in (0,7,12,15):
            play(3*bar,root*2**(interval/12),3.6,1800)
        for j in range(8):
            play(3*bar+.375*j,root*[2,3,4,3,2,3,6,4][j],.64,3200 if j%2==0 else 2100,True)
            if j in (0,4,7):
                play(3*bar+.375*j,44,.6,7200,True)
    music[-RATE:]*=np.linspace(1,0,RATE)
    events=[(s["start"]+.05,"hit" if s["camera"] in ("duel","wide") else "whoosh") for s in shots]
    effects=sfx.track(events,seconds,folder/"effects.wav",seed=seed)
    with wave.open(str(effects),"rb") as src:
        fx=np.frombuffer(src.readframes(RATE*seconds),"<i2").astype("f4")
    for shot in shots:
        if shot["effect"]:
            j=int((shot["start"]+.28)*RATE)
            seg=fx[j:j+RATE]
            t=np.arange(len(seg))/RATE
            seg+=(rng.normal(0,3600,len(seg))+5800*np.sin(2*np.pi*t*(180+520*t)))*np.exp(-4*t)
    return wav(folder/"score.wav",music),wav(effects,fx)


def produce(job,item,settings,folder,progress):
    from ensemble_stage import Director, plan
    from cast_search import select
    progress("casting",0,"")
    art=job.setdefault("art",{})
    sources=select(item,art,folder,job.get("cast_cache"))
    progress("voice",0,"")
    profiles,starts,chunks,jaw,shapes=performance(folder,item)
    shots=plan(item,starts)
    music,fx=score(folder,shots,item["seed"])
    settings=replace(settings,fps=30,music_volume=.20,sfx_volume=.48)
    seconds=item.get("duration",30)
    audio=mix_audio(settings,folder/"conversation.wav",seconds,music,folder,fx)
    encode(folder/"short.mp4",settings,seconds,audio,
           lambda:Director(item,shots,starts,chunks,jaw,shapes,art),
           lambda u:progress("render",72+20*u,""))
    (folder/"captions.srt").write_text(srt(chunks))
    info=dict(title=item["title"],part=job["part"],script=item,description=item["caption"],duration=seconds,
              animation_engine="Ensemble",voice="edge:ensemble",voices=profiles,caption_language="en",
              starts=starts,shots=shots,art_sources=sources)
    (folder/"metadata.json").write_text(json.dumps(info,ensure_ascii=False,indent=2))
