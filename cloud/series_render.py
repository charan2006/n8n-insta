"""Two-voice studio sessions and original plucked music for the daily serial."""
import json
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np
from purffle_shorts import ffmpeg, sfx, tts
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode
from purffle_shorts.timing import estimate_timings, caption_chunks, srt

from episodes import caption, concept


def record(item, settings, work, solo=False, target=None):
    voices = replace(settings, tts_voice="hi-IN-MadhurNeural", tts_voice_b="hi-IN-SwaraNeural",
                     tts_rate="+7%", voice_cache=True)
    dialogue = [("B" if solo else "ABAB"[i], pair[0]) for i, pair in enumerate(item["lines"])]
    speech = tts.synthesize_lines(dialogue, work / "lines", voices)
    duration = target if target is not None else min(18.85, max(15.75, speech.duration))
    scale = duration / speech.duration
    if not .81 <= scale <= 1.19:
        # Keep the voices natural: ask the speech engine to pace unusually short/long dialogue again.
        pace = min(35, max(-18, round((1.07 / scale - 1)*100)))
        speech = tts.synthesize_lines(dialogue, work / "lines", replace(voices,tts_rate=f"{pace:+d}%"))
        scale = duration / speech.duration
        if not .77 <= scale <= 1.29:
            raise ValueError(f"Dialogue outside clear speech range: {speech.duration}s")
    path = work / "conversation.wav"
    ffmpeg.run(["-i", str(speech.audio), "-af", f"atempo={1/scale:.6f}", "-ar", "48000", str(path)])
    starts = [t * scale for t in speech.line_starts]
    chunks = []
    for i, (_, text) in enumerate(item["lines"]):
        start = starts[i]
        end = starts[i+1] if i < 3 else duration
        words = estimate_timings(text.split(), end-start, 0, .09)
        for w in words:
            w.start += start
            w.end += start
        chunks.extend(caption_chunks(words, 4, total=end))
    with wave.open(str(path)) as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype("f4")
    level = np.sqrt(np.mean(samples[:len(samples)//1600*1600].reshape(-1, 1600)**2, axis=1))
    envelope = np.convolve(np.clip(level / max(1, np.percentile(level, 87)), 0, 1), [.22,.56,.22], "same")
    return path, round((duration + .68)*30)/30, starts, chunks, envelope, speech.voice


def soundtrack(path, seconds, seed, starts):
    rate = 24000
    track = np.zeros(int(seconds*rate), dtype="f4")
    beat = 60 / [112, 104, 107, 126, 98, 116][seed % 6]
    scale = [0, 2, 4, 7, 9, 12, 14, 16]
    rng = np.random.default_rng(seed)
    def note(start, pitch, length, gain):
        pos = int(start*rate)
        dst = track[pos:pos+int(length*rate)]
        t = np.arange(len(dst))/rate
        phase = 2*np.pi*440*2**((pitch-69)/12)*t
        dst += gain*(np.sin(phase)+.24*np.sin(phase*2.003))*np.exp(-5*t/length)*np.minimum(t*160,1)
    for b in range(int(seconds/beat)+1):
        root = [48, 45, 41, 43][(b//4+seed)%4]
        if b%2 == 0:
            note(b*beat, root, beat*1.8, .35)
        if b%4 != 3:
            note((b+.5)*beat, 60+scale[rng.integers(1,7)], beat*.83, .16)
        if b%4 == 0:
            for semitone in (12,19,26):
                note(b*beat, root+semitone, beat*3.5, .07)
        t = int(beat*b*rate)
        dst = track[t:t+1800]
        dst += .05*rng.normal(size=len(dst))*np.exp(-np.arange(len(dst))/265)
    for start in starts[1:]:
        note(start, 79, .37, .24)
        note(start+.09, 84, .44, .17)
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes((track.clip(-1, 1)*29000).astype("<i2").tobytes())
    return path


def produce(settings, number, parts, part, folder, progress=print, *, edit=None,key=None):
    name, theme, _ = concept(number)
    if theme=="paper":
        from paper import Paper as Stage
    else:
        from stage import Stage
    item = parts[part-1]
    folder = Path(folder).resolve()
    folder.mkdir(exist_ok=True, parents=True)
    progress("voice")
    voice, seconds, starts, chunks, mouth, voices = record(item, settings, folder, solo=theme=="paper")
    from stories import identity
    seed=identity(key) if key else number if number>=0 else 100-number
    music = soundtrack(folder/"score.wav",seconds,seed,starts)
    events = sfx.events_for(scene_starts=starts[1:], hook=True)
    if theme=="paper":
        events.extend((starts[2]+i*.6,"pop") for i in range(len(item["rows"])))
    fx = sfx.track(events, seconds, folder/"effects.wav")
    audio = mix_audio(replace(settings, music_volume=.14), voice, seconds, music, folder, fx)
    progress("render")
    def director():
        stage=Stage(name,theme,item,part,starts,seconds,mouth,chunks)
        if edit:
            stage.edit=edit
            stage.seed=seed
            if hasattr(stage,"g"):
                stage.g.look=seed
        return stage
    encode(folder/"short.mp4",settings,seconds,audio,director,progress)
    progress("check")
    (folder/"captions.srt").write_text(srt(chunks))
    meta = dict(voice="edge:"+voices, title=item["title"], animation_engine="Studio3D", caption_language="en",
                description=caption(name, part, item), duration=seconds, series=name, theme=theme, part=part,
                starts=starts, resolution="1080x1920", script=item)
    (folder/"metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    return meta
