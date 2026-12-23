"""One isolated render. Never load bot, storage or publishing secrets here."""
import json
import os
import shutil
import sys
import time
from pathlib import Path

from purffle_shorts.config import Settings


def main():
    job = json.load(sys.stdin)
    os.environ.update(DATA_DIR="data", OUTPUT_DIR="output", TARGET_SECONDS=str(job["duration"]),
                      TTS_VOICE=job["voice"])
    settings = Settings.from_env()
    last = None
    reported = time.monotonic()

    def progress(stage, percent, _):
        nonlocal last, reported
        if stage != last:
            print(stage, flush=True)
            last = stage
        if stage == "render" and time.monotonic() - reported > 150:
            print(f"progress:{round((percent-72)*5)}", flush=True)
            reported = time.monotonic()

    if job["id"].startswith("script-hour-"):
        import creator_hour
        import gold_render
        progress("script",0,"")
        number = job["part"]-1
        item = creator_hour.write(number,settings,job.get("avoid",[]))
        progress("voice",0,"")
        gold_render.produce(Path.cwd(),item,number,settings,progress=progress)
        return

    if job["id"].startswith("script-inside-"):
        from datetime import date
        import inside
        import inside_render
        progress("script",0,"")
        day = date.fromisoformat(job["id"][-10:])
        item = inside.write(day,settings,job.get("avoid",[]))
        progress("voice",0,"")
        data = inside_render.record(Path.cwd(),item)
        progress("render",72,"")
        inside_render.produce(Path.cwd(),data,low=True)
        return

    if job.get("script"):
        import scripted
        import stories
        from story_render import produce
        item = scripted.captions(json.loads(job["script"]),settings)
        produce(job,settings,progress,stories.from_script(job,item))
        return

    if job["id"].startswith(("script-story-","tale-","manual-")):
        import stories
        from datetime import date
        from story_render import produce
        item = stories.launch(date.fromisoformat(job["id"][-10:])) if job["id"].startswith("script-story-") else None
        produce(job,settings,progress,item)
        return

    if job.get("part"):
        from episodes import write_series, validate
        from series_render import produce
        parts = job.get("parts")
        if not parts:
            progress("script", 0, "")
            parts = validate(write_series(job["series_no"], settings))
            Path("parts.json").write_text(json.dumps(parts,ensure_ascii=False))
            progress("planned", 0, "")
        def update(value):
            if isinstance(value, str):
                progress(value, 0, "")
            else:
                progress("render", 72+20*value, "")
        produce(settings, job["series_no"], parts, job["part"], Path.cwd(), update,
                edit=job.get("edit"),key=job["id"])
        return

    from purffle_shorts.pipeline import Studio
    result = Studio(settings, progress).make(topic=job["topic"], style=job["style"], upload=False)
    if not result.ok:
        raise RuntimeError("Generation failed")
    for name in ("metadata.json", "captions.srt", "short.mp4"):
        shutil.move(result.folder / name, Path(name))


if __name__ == "__main__":
    main()
