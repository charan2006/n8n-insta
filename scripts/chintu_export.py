#!/usr/bin/env python3
"""Render, validate and package the Chintu & Bot season independently of the live bot."""
import argparse
import io
import json
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"cloud"))
import chintu
from server import inspect_video

WORK = ROOT/"data/work/chintu"


def render(parts):
    WORK.mkdir(exist_ok=True,parents=True)
    subprocess.run([
        "docker","run","--rm","-v",f"{ROOT}/cloud:/show:ro","-v",f"{WORK}:/work",
        "-v",f"{ROOT}/vendor/purffle-shorts:/src:ro","-e","PYTHONPATH=/src","-e","LANGUAGE=hi",
        "-e","OPENBLAS_NUM_THREADS=1","-e","LP_NUM_THREADS=1","-e","STUDIO3D_LOW_MEMORY=1",
        "--entrypoint","python","reel-factory-purffle:local","-u","/show/chintu_render.py",*map(str,parts)
    ],check=True)


def checked(part):
    folder = WORK/str(part)
    meta = json.loads((folder/"metadata.json").read_text())
    item = chintu.EPISODES[part-1]
    copy = chintu.caption(part)
    result = inspect_video(folder/"short.mp4",copy,True,duration_range=(20,25))
    subtitles = (folder/"captions.srt").read_text().strip().split("\n\n")
    if (meta["digest"]!=result["digest"] or meta["series"]!=chintu.NAME or meta["part"]!=part
            or meta["total"]!=chintu.TOTAL or meta["script"]!=item or meta["description"]!=copy
            or result["caption"]!=copy or meta["animation_engine"]!="Studio3D"
            or meta["caption_language"]!="en" or not meta["voice"].startswith("edge:hi-IN-")
            or abs(result["seconds"]-meta["duration"])>.05
            or [c.splitlines()[-1] for c in subtitles]!=[line[2] for line in item["lines"]]):
        raise ValueError(f"Episode {part} failed continuity or master checks")
    return folder, meta, result


def export(launch):
    dest = ROOT/"data/out/Chintu-and-Bot"
    dest.mkdir(exist_ok=True, parents=True)
    sheet = Image.new("RGB",(270*chintu.TOTAL,480*6))
    files, captions, slots, hashes = [], [], [], []
    for part in range(1,chintu.TOTAL+1):
        folder, meta, result = checked(part)
        source = folder/"short.mp4"
        video = dest/f"Chintu-and-Bot-{part:02d}.mp4"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(source),"-f","null","-"],check=True)
        cover = video.with_suffix(".jpg")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-ss","1.0","-i",str(source),
                        "-frames:v","1","-q:v","2",str(cover)],check=True)
        for i,start in enumerate(meta["starts"]):
            end = (meta["starts"]+[meta["duration"]])[i+1]
            at = start+(end-start)*(.67 if i==4 else .48)
            frame = subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",str(source),
                                             "-vf","scale=270:480","-frames:v","1","-f","image2pipe",
                                             "-vcodec","png","-"])
            sheet.paste(Image.open(io.BytesIO(frame)),((part-1)*270,i*480))
        shutil.copyfile(source,video)
        shutil.copyfile(folder/"captions.srt",video.with_suffix(".srt"))
        files.extend([video,video.with_suffix(".srt"),cover])
        captions.append(result["caption"])
        hashes.append(f"{result['digest']}  {video.name}")
        when = "On Telegram approval" if part==1 else "5:00 PM IST"
        slots.append(f"{launch+timedelta(days=part-1)} · {when} · EP {part}: {meta['title']}")
        print(video.name,result["seconds"],result["bytes"],result["digest"][:12],flush=True)
    for name, text in [("Instagram-captions.txt","\n\n-------------------\n\n".join(captions)),
                       ("Release-Schedule.txt","Each episode requires Telegram approval.\n\n"+"\n".join(slots)),
                       ("SHA256SUMS.txt","\n".join(hashes))]:
        path = dest/name
        path.write_text(text+"\n")
        files.append(path)
    sheet.save(dest/"Storyboards.jpg",quality=96)
    sheet.crop((0,0,sheet.width,480)).save(dest/"Series.jpg",quality=95)
    files.extend([dest/"Storyboards.jpg",dest/"Series.jpg"])
    archive = dest.with_suffix(".zip")
    with ZipFile(archive,"w") as z:
        for path in files:
            z.write(path,path.name)
    with ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("Damaged archive")
    print(archive, archive.stat().st_size)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launch",type=date.fromisoformat,default=datetime.now(ZoneInfo("Asia/Kolkata")).date())
    parser.add_argument("--render-missing",action="store_true")
    args = parser.parse_args()
    if args.render_missing:
        missing = [p for p in range(1,chintu.TOTAL+1) if not all(
            (WORK/str(p)/name).exists() for name in ("metadata.json","short.mp4","captions.srt"))]
        if missing:
            render(missing)
    export(args.launch)
