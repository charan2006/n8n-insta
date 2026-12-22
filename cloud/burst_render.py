"""Render the seven rapid Creator Circle episodes with the shared Studio3D encoder."""
import json
from dataclasses import replace
from pathlib import Path

from purffle_shorts import sfx
from purffle_shorts.render import mix_audio
from purffle_shorts.studio3d import encode
from purffle_shorts.timing import srt

from burst import NAME, THEME, caption
from series_render import record, soundtrack
from stage import Stage


def produce(settings, item, part, folder, total=7, progress=print):
    folder = Path(folder).resolve()
    folder.mkdir(exist_ok=True, parents=True)
    progress("voice")
    # 19.32 seconds of dialogue plus the 0.68 second musical tail equals 20.00 seconds.
    voice, seconds, starts, chunks, mouth, voices = record(item, settings, folder, target=19.32)
    music = soundtrack(folder / "score.wav", seconds, 200 + part, starts)
    events = sfx.events_for(scene_starts=starts[1:], hook=True)
    events.extend((starts[2] + i * .6, "pop") for i in range(len(item["rows"])))
    fx = sfx.track(events, seconds, folder / "effects.wav")
    audio = mix_audio(replace(settings, music_volume=.14), voice, seconds, music, folder, fx)
    progress("render")
    encode(folder / "short.mp4", settings, seconds, audio,
           lambda: Stage(NAME, THEME, item, part, starts, seconds, mouth, chunks, total=total), progress)
    progress("check")
    (folder / "captions.srt").write_text(srt(chunks))
    meta = dict(voice="edge:" + voices, title=item["title"], animation_engine="Studio3D", caption_language="en",
                description=caption(part, item), duration=seconds, series=NAME, theme=THEME, part=part,
                total=total, starts=starts, resolution="1080x1920", script=item)
    (folder / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    return meta
