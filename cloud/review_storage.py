"""Overflow for owner-reviewed videos. Only the approved delivery step uses public storage."""
import hashlib
import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import requests

import delivery

BUCKET="reel-factory-private"


def request(method, suffix, **kwargs):
    token=os.environ["SUPABASE_SERVICE_KEY"]
    response=requests.request(method,os.environ["SUPABASE_URL"].rstrip("/")+"/storage/v1/"+suffix,
                              headers={"apikey":token,"Authorization":"Bearer "+token,
                                       "Content-Type":"video/mp4","x-upsert":"true"},timeout=120,**kwargs)
    response.raise_for_status()
    return response


def path(job):
    return f"object/{BUCKET}/{job['id']}-{job['digest']}.mp4"


def clean_incomplete(state,database):
    # A failed direct upload can run out of disk before its first database insert.
    for file in state.glob("script-master-*.mp4"):
        if re.fullmatch(r"script-master-[a-f0-9]{32}",file.stem):
            with file.open("rb") as src:
                digest=hashlib.file_digest(src,"sha256").hexdigest()
            if not digest.startswith(file.stem[-32:]):
                file.unlink()
    if not (state/"jobs.sqlite").exists() or shutil.disk_usage(state).free>12_000_000:
        return
    with database() as db:
        rows=db.execute("""SELECT * FROM jobs WHERE message IS NULL AND digest IS NULL
                          AND status IN ('rendering','interrupted','failed') AND decision IS NULL""").fetchall()
        for row in rows:
            (state/(row["id"]+".mp4")).unlink(missing_ok=True)
        # Even the ALTER TABLE needs journal space. Offload one verified master
        # before migration if necessary; recover() reconciles its pointer on boot.
        if shutil.disk_usage(state).free<8_000_000:
            for row in db.execute("""SELECT * FROM jobs WHERE id LIKE 'script-%'
                                  AND status IN ('scheduled','offered') ORDER BY scheduled_at DESC"""):
                file=state/(row["id"]+".mp4")
                if file.is_file():
                    offload(row,file)
                    file.unlink()
                    if shutil.disk_usage(state).free>=8_000_000:
                        break


def offload(job,file):
    delivery.verify(job,file)
    if request("GET","bucket/"+BUCKET).json().get("public") is not False:
        raise ValueError("Private bucket required")
    with file.open("rb") as src:
        request("POST",path(job),data=src)
    digest=hashlib.sha256()
    with request("GET",path(job),stream=True) as resp:
        for chunk in resp.iter_content(131072):
            digest.update(chunk)
    if digest.hexdigest()!=job["digest"]:
        raise ValueError("Review storage mismatch")


@contextmanager
def master(job,state):
    file=state/(job["id"]+".mp4")
    if file.is_file() or not job.get("archived"):
        yield file
        return
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"review.mp4"
        with request("GET",path(job),stream=True) as resp,file.open("wb") as dst:
            for chunk in resp.iter_content(131072):
                dst.write(chunk)
        delivery.verify(job,file)
        yield file


def reserve(state,database):
    """Move far-future, already reviewed files first. Run under the single worker lock."""
    if shutil.disk_usage(state).free>=65_000_000:
        return
    with database() as db:
        rows=db.execute("""SELECT * FROM jobs WHERE id LIKE 'script-%' AND status IN ('scheduled','offered')
                           AND scheduled_at>unixepoch()+7200 AND archived=0 ORDER BY scheduled_at DESC""").fetchall()
    for row in rows:
        file=state/(row["id"]+".mp4")
        if not file.is_file():
            continue
        offload(row,file)
        with database() as db:
            saved=db.execute("""UPDATE jobs SET archived=1 WHERE id=? AND digest=?
                                AND status IN ('scheduled','offered','ready')""",(row["id"],row["digest"])).rowcount
        if saved:
            file.unlink(missing_ok=True)
        else:
            request("DELETE",path(row))
        if shutil.disk_usage(state).free>=95_000_000:
            break


def cleanup(database):
    with database() as db:
        rows=db.execute("""SELECT * FROM jobs WHERE archived=1 AND status IN
                           ('posted','rejected','expired','withdrawn')""").fetchall()
    for row in rows:
        request("DELETE",path(row))
        with database() as db:
            db.execute("UPDATE jobs SET archived=0 WHERE id=?",(row["id"],))
