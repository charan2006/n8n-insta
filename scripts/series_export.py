#!/usr/bin/env python3
"""Check and export all five master files, Instagram copy and a contact sheet."""
import argparse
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
from server import qc
from episodes import TRIP, caption
from evenings import RESCUE


def render_missing(folder, part, number):
    if all((folder/name).is_file() for name in ("metadata.json", "short.mp4", "captions.srt")):
        return
    folder.mkdir(exist_ok=True, parents=True)
    job = dict(series_no=number, part=part, duration=18, voice="hi-IN-MadhurNeural")
    subprocess.run([
        "docker", "run", "--rm", "-i", "-v", f"{ROOT/'cloud'}:/show:ro", "-v", f"{folder}:/work",
        "-e", "LANGUAGE=hi", "-e", "TTS_ENGINE=edge", "-e", "SOUND_EFFECTS=true", "-e", "FPS=30",
        "-e", "LP_NUM_THREADS=2", "-e", "OPENBLAS_NUM_THREADS=1", "--entrypoint", "python",
        "reel-factory-purffle:local", "-u", "/show/generate.py",
    ], input=json.dumps(job), text=True, check=True)


def export(render=False, evening=False):
    number,parts,name,work=(-1,RESCUE,"AI Day Rescue","rescue") if evening else (0,TRIP,"AI Trip Club","trip")
    dest = ROOT / "data/out" / name.replace(" ","-")
    dest.mkdir(exist_ok=True, parents=True)
    sheet = Image.new("RGB", (1350, 1920))
    files, copy = [], []
    for part, item in enumerate(parts,1):
        folder = ROOT / "data/work" / work / str(part)
        if render:
            render_missing(folder,part,number)
        source = folder / "short.mp4"
        video = dest / f"{dest.name}-{part}.mp4"
        meta = json.loads((folder/"metadata.json").read_text())
        result = qc(folder, {"series_no":number, "part":part})
        if meta["script"] != item or result["caption"] != caption(name,part,item):
            raise ValueError("Master does not match the daily script")
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(source),
                        "-f","null","-"],check=True)
        for k,start in enumerate(meta["starts"]):
            end = (meta["starts"] + [result["seconds"]])[k+1]
            frame = subprocess.check_output(["ffmpeg","-v","error","-ss",str(start+(end-start)*[.38,.82,.71,.43][k]),
                                             "-i",str(source),"-vf","scale=270:480","-frames:v","1",
                                             "-f","image2pipe","-vcodec","png","-"])
            sheet.paste(Image.open(io.BytesIO(frame)), ((part-1)*270,k*480))
        shutil.copyfile(source,video)
        shutil.copyfile(folder/"captions.srt",video.with_suffix(".srt"))
        files.extend([video, video.with_suffix(".srt")])
        copy.append(result["caption"])
        print(video.name, result["seconds"],result["bytes"],result["digest"][:12])
    files.extend([dest/"Instagram-captions.txt",dest/"Storyboards.jpg"])
    files[-2].write_text("\n\n-------------------\n\n".join(copy)+"\n")
    sheet.save(files[-1],quality=96)
    sheet.crop((0,0,1350,480)).save(dest/"Series.jpg",quality=95)
    files.append(dest/"Series.jpg")
    archive=dest.with_suffix(".zip")
    with ZipFile(archive,"w",ZIP_STORED) as z:
        for path in files:
            z.write(path,path.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-missing",action="store_true",help="Render missing parts with Docker first")
    parser.add_argument("--evening",action="store_true",help="Export the evening AI Day Rescue launch")
    args=parser.parse_args()
    export(args.render_missing,args.evening)
