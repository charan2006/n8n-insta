#!/usr/bin/env python3
"""Check and export all seven Creator Circle masters, captions and storyboard."""
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cloud"))
import burst
from server import inspect_video

SCHEDULE = ["7:30 PM", "8:00 PM", "8:30 PM", "9:00 PM", "9:30 PM", "10:00 PM", "10:30 PM"]


def export():
    name = burst.NAME.replace(" ", "-")
    dest = ROOT / "data/out" / name
    dest.mkdir(exist_ok=True, parents=True)
    sheet = Image.new("RGB", (1890, 1920))
    files, copy, schedule = [], [], []
    for part, item in enumerate(burst.BURST, 1):
        folder = ROOT / "data/work/burst" / str(part)
        source = folder / "short.mp4"
        video = dest / f"{name}-{part}.mp4"
        meta = json.loads((folder / "metadata.json").read_text())
        if (meta.get("script") != item or meta.get("part") != part or meta.get("total") != 7
                or meta.get("series") != burst.NAME or meta.get("animation_engine") != "Studio3D"
                or meta.get("caption_language") != "en" or not meta.get("voice", "").startswith("edge:hi-IN-")):
            raise ValueError("Master metadata does not match the script")
        result = inspect_video(source, burst.caption(part, item), True)
        if abs(float(result["seconds"]) - 20.0) > .25 or result["caption"] != burst.caption(part, item):
            raise ValueError("Master must be a 20 second episode with its English caption")
        subtitles = (folder / "captions.srt").read_text()
        if not subtitles.strip() or any("\u0900" <= c <= "\u097f" for c in subtitles):
            raise ValueError("Captions must be non-empty English subtitles")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(source),
                        "-f", "null", "-"], check=True)
        if meta.get("starts"):
            for k, start in enumerate(meta["starts"][:4]):
                end = (meta["starts"] + [result["seconds"]])[k + 1]
                offset = start + (end - start) * .45
                frame = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{offset:.3f}",
                                                 "-i", str(source), "-vf", "scale=270:480",
                                                 "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"])
                sheet.paste(Image.open(io.BytesIO(frame)), ((part - 1) * 270, k * 480))
        shutil.copyfile(source, video)
        shutil.copyfile(folder / "captions.srt", video.with_suffix(".srt"))
        files.extend([video, video.with_suffix(".srt")])
        copy.append(result["caption"])
        schedule.append(f"Part {part} · {SCHEDULE[part - 1]} IST · {item['title']}")
        print(video.name, result["seconds"], result["bytes"], result["digest"][:12])
    captions = dest / "Instagram-captions.txt"
    captions.write_text("\n\n-------------------\n\n".join(copy) + "\n")
    plan = dest / "Release-Schedule.txt"
    plan.write_text("Creator Circle · 22 December 2026 · one part every 30 minutes\n\n"
                    + "\n".join(schedule) + "\n")
    sheet.save(dest / "Storyboards.jpg", quality=96)
    sheet.crop((0, 0, 1890, 480)).save(dest / "Series.jpg", quality=95)
    files.extend([captions, plan, dest / "Storyboards.jpg", dest / "Series.jpg"])
    archive = dest.with_suffix(".zip")
    with ZipFile(archive, "w", ZIP_STORED) as z:
        for path in files:
            z.write(path, path.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None
    print("Archive", archive, archive.stat().st_size)


if __name__ == "__main__":
    export()
