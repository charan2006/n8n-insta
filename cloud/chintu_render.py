"""Record each performance independently so silent reactions have their own timing."""
import hashlib
import json
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import edge_tts
import numpy as np
from purffle_shorts import sfx
from purffle_shorts.config import Settings
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode
from purffle_shorts.timing import Chunk, estimate_timings, srt
from purffle_shorts.utils import with_retries

from chintu import EPISODES, TOTAL, NAME, caption
from series_render import soundtrack

RATE = 48000


def take(folder, line, index):
    role, dialogue, _ = line
    voice, rate, pitch = {
        "narrator_m": ("hi-IN-MadhurNeural", "+5%", "-5Hz"),
        "narrator_f": ("hi-IN-SwaraNeural", "+4%", "+1Hz"),
        "chintu": ("hi-IN-MadhurNeural", "+7%", ["+18Hz", "+13Hz", "+25Hz", "+10Hz", "+17Hz", "+12Hz"][index%6]),
        "teacher": ("hi-IN-SwaraNeural", "-5%", "-13Hz"),
        "bot": ("hi-IN-SwaraNeural", "+4%", "+22Hz"),
    }[role]
    key = hashlib.sha256(json.dumps([dialogue, voice, rate, pitch]).encode()).hexdigest()[:16]
    path = folder / f"{index}-{key}.mp3"

    def speak():
        speech = edge_tts.Communicate(dialogue, voice, rate=rate, pitch=pitch)
        audio = b"".join(c["data"] for c in speech.stream_sync() if c["type"] == "audio")
        if not audio:
            raise RuntimeError("Missing voice")
        path.write_bytes(audio)

    if not path.exists():
        with_retries(speak, attempts=3, label=voice)
    raw = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ar", str(RATE),
                                   "-ac", "1", "-f", "s16le", "-"])
    pcm = np.frombuffer(raw, "<i2").astype("f4")
    voiced = np.flatnonzero(abs(pcm) > 140)
    pcm = pcm[max(0, voiced[0]-3600):voiced[-1]+5800]
    if role == "bot":
        # Short metallic double with a subtle amplitude flutter.
        pcm *= .88 + .12*np.sin(2*np.pi*57*np.arange(len(pcm))/RATE)
        pcm[810:] += .21*pcm[:-810]
    return pcm * (23500/max(1, np.percentile(abs(pcm), 99.95)))


def record(folder, item):
    with ThreadPoolExecutor(3) as pool:
        clips = list(pool.map(lambda pair: take(folder, pair[1], pair[0]), enumerate(item["lines"])))
    lengths = np.array([len(c)/RATE for c in clips])
    if "beats" in item and len(clips)==6:
        beats = np.array(item["beats"], dtype=float)
        # Reserve a reaction after every line, especially the slow turn and the closing gag.
        gaps = np.array([.28, .3, .25, .4, .85, 1.12])
        limit = 24.8
    elif "beats" in item:
        beats = np.array(item["beats"],dtype=float)
        gaps = np.full(len(clips),.2)
        gaps[-1] = .86
        limit = 24.8
    else:
        gaps = np.full(len(clips), .38)
        gaps[-1] = 1.25
        beats = np.maximum(2.5, lengths+gaps)
        beats[-1] = max(4, beats[-1])
        limit = 59.8
    tempo = max(1., lengths.sum()/(limit-gaps.sum()))
    if tempo > 1.23:
        raise ValueError(f"Retake required: {lengths}")
    minimum = lengths/tempo + gaps
    room = np.maximum(0, beats-minimum)
    beats = minimum + room*min(1, max(0, limit-minimum.sum())/max(.01, room.sum()))
    frames = np.round(np.cumsum([0, *beats])*30).astype(int)
    starts = (frames[:-1]/30).tolist()
    seconds = frames[-1]/30
    track = np.zeros(frames[-1]*1600, dtype="f4")
    chunks = []
    for i, (clip, (role, _, text)) in enumerate(zip(clips, item["lines"])):
        if tempo > 1:
            raw = subprocess.check_output(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(RATE),
                                           "-i", "-", "-af", f"atempo={tempo}", "-f", "f32le", "-"],
                                          input=clip.astype("<f4").tobytes())
            clip = np.frombuffer(raw, "<f4")
        delay = min((beats[i]-len(clip)/RATE)*.32, .55 if i in (3, 5) else .22)
        pos = frames[i]*1600 + round(delay*RATE)
        track[pos:pos+len(clip)] = clip
        words = estimate_timings(text.split(), len(clip)/RATE, 0, 0)
        for w in words:
            w.start += pos/RATE
            w.end += pos/RATE
            w.speaker = role
        chunks.append(Chunk(words, starts[i], min(frames[i+1]/30, (pos+len(clip))/RATE+.82)))
    with wave.open(str(folder/"conversation.wav"), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes(track.clip(-32000, 32000).astype("<i2").tobytes())
    level = np.sqrt(np.mean(track.reshape(-1, 1600)**2, axis=1))
    mouth = np.convolve(np.clip(level/np.percentile(level, 91), 0, 1), [.18, .64, .18], "same")
    print(folder.name, "takes", lengths.round(2), "tempo", round(tempo, 2), "shots", beats.round(2), flush=True)
    return seconds, starts, chunks, mouth


def produce(part, audio_only=False):
    folder = Path.cwd()/str(part)
    folder.mkdir(exist_ok=True)
    item = EPISODES[part-1]
    seconds, starts, chunks, mouth = record(folder, item)
    settings = replace(Settings.from_env(), music_volume=.12, fps=30, sfx_volume=.78)
    music = soundtrack(folder/"score.wav", seconds, 300+part, starts[:4])
    events = [(0, "hit"), (starts[1], "pop"), (starts[3], "whoosh"), (starts[5], "pop")]
    cues = {
        1: [(1, .4, "whoosh"), (4, .33, "whoosh"), (4, .54, "hit")],
        2: [(1, .22, "pop"), (3, .22, "pop"), (4, .55, "whoosh")],
        3: [(2, .28, "pop"), (3, .3, "pop"), (3, .64, "pop")],
        4: [(1, .18, "pop"), (4, .12, "pop")],
        5: [(2, .02, "hit"), (4, .19, "whoosh")],
        6: [(1, .02, "hit"), (3, .52, "pop")],
        7: [(3, .13, "pop"), (4, .2, "whoosh"), (5, .87, "hit")],
    }
    for i, fraction, effect in cues[part]:
        events.append((starts[i]+fraction*((starts+[seconds])[i+1]-starts[i]), effect))
    fx = sfx.track(events, seconds, folder/"effects.wav", seed=part)
    audio = mix_audio(settings, folder/"conversation.wav", seconds, music, folder, fx)
    (folder/"captions.srt").write_text(srt(chunks))
    np.save(folder/"mouth.npy", mouth)
    info = dict(series=NAME, part=part, total=TOTAL, title=item["title"], script=item,
                description=caption(part), animation_engine="Studio3D", caption_language="en",
                voice="edge:hi-IN-MadhurNeural/hi-IN-SwaraNeural", starts=starts, duration=seconds)
    (folder/"session.json").write_text(json.dumps(info, ensure_ascii=False, indent=2))
    if audio_only:
        return
    from chintu_stage import Sketch
    video = folder/"short.mp4"
    encode(video, settings, seconds, audio, lambda: Sketch(part, starts+[seconds], mouth, chunks),
           lambda _: None)
    with video.open("rb") as source:
        info["digest"] = hashlib.file_digest(source, "sha256").hexdigest()
    (folder/"metadata.json").write_text(json.dumps(info, ensure_ascii=False, indent=2))
    print("Finished", part, flush=True)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        if arg.isdigit():
            produce(int(arg), "--audio" in sys.argv)
