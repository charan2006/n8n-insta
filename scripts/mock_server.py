#!/usr/bin/env python3
"""Local mock of every external service the Reel Factory workflow talks to.

Stdlib only. One HTTP server, four fake backends under path prefixes:

    /purffle   PurffleShorts REST API (doctor, make, jobs, files)
    /telegram  Telegram Bot API (sendVideo/sendMessage/getUpdates/…)
    /supabase  Supabase Storage (private upload + public object URL)
    /ig        Instagram API with Instagram Login (containers, publish, permalink)

plus control endpoints under /_mock/* used by scripts/mock_e2e.py:

    POST /_mock/reset      clear all state, optionally set behaviour flags
    POST /_mock/config     merge behaviour flags
    POST /_mock/callback   queue a Telegram callback_query ("press a button")
    GET  /_mock/state      full snapshot (events, messages, objects, …)
    GET  /_mock/wait       long-poll until an event matching filters appears

Run standalone:  python3 scripts/mock_server.py --port 9999
The JSON bodies/flows mirror the real services closely enough that the
n8n workflow cannot tell the difference except for timing.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURE_DIR = ROOT / "data" / "work" / "mock-fixture-en"
DEFAULT_SAVE_DIR = ROOT / "data" / "work" / "mock"


# ─────────────────────────────────────────────────────────────────────────────
# Small helpers
# ─────────────────────────────────────────────────────────────────────────────
def read_dotenv(path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return vals


def resolve_fixture_dir(preferred: Path | None = None) -> Path:
    candidates: list[Path] = []
    if preferred:
        candidates.append(preferred)
    candidates.append(DEFAULT_FIXTURE_DIR)
    for c in candidates:
        if (c / "short.mp4").is_file() and (c / "metadata.json").is_file():
            return c
    dest = DEFAULT_FIXTURE_DIR
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=blue:s=360x640:r=30:d=4", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=4", "-c:v", "libx264", "-c:a", "aac",
                    str(dest / "short.mp4")], check=True)
    (dest / "metadata.json").write_text(json.dumps({
        "title": "Why astronauts grow taller #shorts",
        "description": "Would you travel to space?\n\n#shorts #Space #Science #Astronauts\n\nEmoji: Twemoji",
        "duration": 4,
    }, ensure_ascii=False))
    return dest


def json_resp(status: int, obj) -> tuple[int, dict, bytes]:
    return status, {"Content-Type": "application/json; charset=utf-8"}, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")


def text_resp(status: int, text: str, ctype: str = "text/plain; charset=utf-8") -> tuple[int, dict, bytes]:
    return status, {"Content-Type": ctype}, text.encode("utf-8")


def bytes_resp(status: int, data: bytes, ctype: str, extra: dict | None = None) -> tuple[int, dict, bytes]:
    headers = {"Content-Type": ctype}
    if extra:
        headers.update(extra)
    return status, headers, data


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, dict]]:
    """Minimal multipart/form-data parser (text fields + file parts)."""
    fields: dict[str, str] = {}
    files: dict[str, dict] = {}
    m = re.search(r'boundary=(?:"([^"]+)"|([^;]+))', content_type or "")
    if not m:
        return fields, files
    boundary = (m.group(1) or m.group(2)).strip().encode()
    for part in body.split(b"--" + boundary)[1:]:
        if part.startswith(b"--"):
            break
        if part.startswith(b"\r\n"):
            part = part[2:]
        elif part.startswith(b"\n"):
            part = part[1:]
        head, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            head, sep, data = part.partition(b"\n\n")
            if not sep:
                continue
            if data.endswith(b"\n"):
                data = data[:-1]
        else:
            if data.endswith(b"\r\n"):
                data = data[:-2]
        hdrs: dict[str, str] = {}
        for line in head.split(b"\r\n"):
            k, _, v = line.partition(b":")
            if k:
                hdrs[k.decode("utf-8", "replace").strip().lower()] = v.decode("utf-8", "replace").strip()
        disp = hdrs.get("content-disposition", "")
        nm = re.search(r'name="([^"]*)"', disp)
        name = nm.group(1) if nm else ""
        fn = re.search(r'filename="([^"]*)"', disp)
        if fn:
            files[name] = {
                "filename": fn.group(1),
                "content_type": hdrs.get("content-type", ""),
                "data": data,
            }
        else:
            fields[name] = data.decode("utf-8", "replace")
    return fields, files


def parse_form(content_type: str, body: bytes) -> dict[str, str]:
    ct = (content_type or "").lower()
    if "application/json" in ct:
        try:
            d = json.loads(body.decode("utf-8") or "{}")
        except Exception:
            return {}
        if not isinstance(d, dict):
            return {}
        out: dict[str, str] = {}
        for k, v in d.items():
            if isinstance(v, str):
                out[k] = v
            elif isinstance(v, (dict, list)):
                out[k] = json.dumps(v, ensure_ascii=False)
            elif v is None:
                out[k] = ""
            else:
                out[k] = str(v)
        return out
    q = parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True)
    return {k: v[-1] for k, v in q.items()}


def as_int(value, default=None):
    try:
        return int(str(value).strip())
    except Exception:
        return default


# ─────────────────────────────────────────────────────────────────────────────
# Mock application state
# ─────────────────────────────────────────────────────────────────────────────
class MockApp:
    def __init__(self, *, fixture_dir: Path | None = None, save_dir: Path | None = None,
                 verbose: bool = False, studio_token: str = ""):
        self.lock = threading.RLock()
        self.verbose = verbose
        self.fixture_dir = resolve_fixture_dir(fixture_dir)
        self.save_dir = Path(save_dir) if save_dir else DEFAULT_SAVE_DIR
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.short_bytes = (self.fixture_dir / "short.mp4").read_bytes()
        self.meta = json.loads((self.fixture_dir / "metadata.json").read_text(encoding="utf-8"))
        self._tiny_bytes: bytes | None = None
        self.next_update_id = 1001  # monotonic across resets (Telegram update ids only grow)
        self.default_config: dict = {
            "studio_token": studio_token,
            "telegram_bot_token": "123456:TESTTOKEN",
            "telegram_chat_id": 111222333,
            "ig_user_id": "17841400000000000",
            "ig_access_token": "IGAA_TEST_TOKEN",
            "ig_graph_version": "v27.0",
            "supabase_service_key": "test-service-key",
            "supabase_bucket": "reels",
            # ── behaviour flags ────────────────────────────────────────────
            "doctor_mode": "ok",              # ok | fail_llm | http_500
            "render_polls_before_done": 0,    # polls returning "running" before done
            "render_fail": False,
            "render_stuck": False,
            "make_fail": False,
            "short_file": "fixture",          # fixture | missing | garbage
            "metadata_mode": "credits",       # credits | plain | missing
            "sendvideo_fail": False,
            "getupdates_fail": False,
            "supabase_fail": False,
            "ig_create_fail": False,
            "ig_status_error": False,
            "ig_polls_before_done": 0,
            "ig_publish_fail": False,
            "longpoll_hold_seconds": 1.0,
        }
        self.reset({})

    # ── state helpers ───────────────────────────────────────────────────────
    def reset(self, overrides: dict | None = None):
        with self.lock:
            cfg = copy.deepcopy(self.default_config)
            cfg.update(overrides or {})
            self.config = cfg
            self.events: list[dict] = []
            self.jobs: dict[int, dict] = {}
            self.containers: dict[str, dict] = {}
            self.media: dict[str, dict] = {}
            self.objects: dict[tuple[str, str], bytes] = {}
            self.updates: list[dict] = []
            self.sent_messages: list[dict] = []
            self.previews: list[dict] = []
            self.callback_answers: list[dict] = []
            self.edits: list[dict] = []
            self.next_job_id = 101
            self.next_message_id = 5001
            self.next_container_seq = 1
            self.next_media_seq = 1
            self.render_id = 777
            self.reset_at = time.time()
            for pat in ("preview-*", "supa-*"):
                for f in self.save_dir.glob(pat):
                    try:
                        f.unlink()
                    except OSError:
                        pass

    def log(self, kind: str, **data):
        with self.lock:
            ev = {"seq": len(self.events) + 1, "ts": round(time.time(), 4), "kind": kind, **data}
            self.events.append(ev)
            if self.verbose:
                preview = json.dumps(data, ensure_ascii=False, default=str)[:260]
                print(f"[mock #{ev['seq']:>4}] {time.strftime('%H:%M:%S')} {kind} {preview}", flush=True)
            return ev

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "config": copy.deepcopy(self.config),
                "reset_at": self.reset_at,
                "events": copy.deepcopy(self.events),
                "updates": copy.deepcopy(self.updates),
                "jobs": {
                    str(k): {**self._job_public(v), "polls": v.get("_polls", 0), "params": copy.deepcopy(v.get("params"))}
                    for k, v in self.jobs.items()
                },
                "containers": copy.deepcopy(self.containers),
                "media": copy.deepcopy(self.media),
                "objects": {
                    f"{b}/{p}": {"size": len(d), "sha256": sha256(d)} for (b, p), d in self.objects.items()
                },
                "telegram": {
                    "sent_messages": copy.deepcopy(self.sent_messages),
                    "previews": copy.deepcopy(self.previews),
                    "callback_answers": copy.deepcopy(self.callback_answers),
                    "edits": copy.deepcopy(self.edits),
                },
                "fixture": {
                    "dir": str(self.fixture_dir),
                    "short_size": len(self.short_bytes),
                    "short_sha256": sha256(self.short_bytes),
                    "title": self.meta.get("title"),
                    "description": self.meta.get("description"),
                },
            }

    # ── dispatch ────────────────────────────────────────────────────────────
    def dispatch(self, method: str, raw_path: str, headers, body: bytes):
        parsed = urlsplit(raw_path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query, keep_blank_values=True)
        h = {k.lower(): v for k, v in headers.items()}
        try:
            if path.startswith("/_mock/"):
                return self._control(method, path[len("/_mock/"):], query, h, body)
            if path.startswith("/purffle"):
                return self._purffle(method, path[len("/purffle"):] or "/", query, h, body)
            if path.startswith("/telegram"):
                return self._telegram(method, path[len("/telegram"):] or "/", query, h, body)
            if path.startswith("/supabase"):
                return self._supabase(method, path[len("/supabase"):] or "/", query, h, body)
            if path.startswith("/ig"):
                return self._ig(method, path[len("/ig"):] or "/", query, h, body)
            return json_resp(404, {"error": "mock: no route", "path": path})
        except Exception as e:  # keep the mock answering even on malformed input
            self.log("mock.error", path=path, error=repr(e))
            return json_resp(500, {"error": f"mock internal error: {e!r}"})

    # ────────────────────────────────────────────────────────────────────────
    # Control endpoints
    # ────────────────────────────────────────────────────────────────────────
    def _control(self, method: str, sub: str, query: dict, headers: dict, body: bytes):
        if sub == "reset" and method == "POST":
            try:
                overrides = json.loads(body.decode("utf-8")) if body else {}
            except Exception:
                overrides = {}
            self.reset(overrides if isinstance(overrides, dict) else {})
            return json_resp(200, {"ok": True, "config": self.config})
        if sub == "config" and method == "POST":
            try:
                overrides = json.loads(body.decode("utf-8")) if body else {}
            except Exception:
                overrides = {}
            with self.lock:
                self.config.update(overrides if isinstance(overrides, dict) else {})
                return json_resp(200, {"ok": True, "config": self.config})
        if sub == "callback" and method == "POST":
            try:
                req = json.loads(body.decode("utf-8")) if body else {}
            except Exception:
                req = {}
            with self.lock:
                action = str(req.get("action") or "approve")
                request_id = req.get("requestId") or ""
                data = req.get("data")
                if data is None:
                    data = f"{action}:{request_id}"
                update_id = req.get("updateId")
                if update_id is not None:
                    update_id = int(update_id)
                    self.next_update_id = max(self.next_update_id, update_id + 1)
                else:
                    update_id = self.next_update_id
                    self.next_update_id += 1
                chat_id = as_int(req.get("chatId", self.config["telegram_chat_id"]), 0)
                user_id = as_int(req.get("userId", 900000001), 900000001)
                msg_id = as_int(req.get("messageId", 0), 0)
                cb = {
                    "update_id": update_id,
                    "callback_query": {
                        "id": f"cbq-{update_id}",
                        "from": {
                            "id": user_id,
                            "is_bot": False,
                            "first_name": str(req.get("firstName") or "Charan"),
                            "username": str(req.get("userName") or "charan"),
                            "language_code": "en",
                        },
                        "message": {
                            "message_id": msg_id,
                            "from": {"id": 500000001, "is_bot": True, "first_name": "Reel Factory", "username": "reel_factory_mock_bot"},
                            "chat": {"id": chat_id, "type": "private", "first_name": str(req.get("firstName") or "Charan"), "username": str(req.get("userName") or "charan")},
                            "date": int(time.time()),
                            "video": {"file_id": "mock-video", "file_unique_id": "mock", "width": 1080, "height": 1920, "duration": 21},
                            "caption": "mock preview",
                        },
                        "chat_instance": "mock-chat-instance",
                        "data": data,
                    },
                }
                self.updates.append(cb)
                self.log("mock.callback", update_id=update_id, data=data, chat_id=chat_id, requestId=request_id, action=action)
                return json_resp(200, {"ok": True, "update": cb})
        if sub == "state" and method == "GET":
            return json_resp(200, self.snapshot())
        if sub == "wait" and method == "GET":
            kinds_raw = (query.get("kind", [""])[0] or "").strip()
            kinds = [k for k in kinds_raw.split(",") if k] if kinds_raw else []
            contains = query.get("contains", [""])[0] or ""
            after_seq = as_int(query.get("after_seq", ["0"])[0], 0) or 0
            timeout = float(query.get("timeout", ["30"])[0] or 30)
            deadline = time.time() + timeout
            while True:
                with self.lock:
                    for ev in self.events:
                        if ev["seq"] <= after_seq:
                            continue
                        if kinds and not any(ev["kind"] == k or (k.endswith(".") and ev["kind"].startswith(k)) for k in kinds):
                            continue
                        if contains and contains not in json.dumps(ev, ensure_ascii=False):
                            continue
                        return json_resp(200, {"ok": True, "event": ev})
                if time.time() >= deadline:
                    return json_resp(408, {"ok": False, "timeout": True, "after_seq": after_seq})
                time.sleep(0.1)
        return json_resp(404, {"error": f"mock: unknown control endpoint {method} {sub}"})

    # ────────────────────────────────────────────────────────────────────────
    # Fake PurffleShorts
    # ────────────────────────────────────────────────────────────────────────
    def _job_public(self, job: dict) -> dict:
        return {
            "id": job["id"],
            "kind": job["kind"],
            "label": job["label"],
            "status": job["status"],
            "stage": job["stage"],
            "pct": job["pct"],
            "message": job["message"],
            "result": copy.deepcopy(job["result"]),
            "created": job["created"],
            "started": job["started"],
            "finished": job["finished"],
            "eta": None,
            "log": list(job["log"]),
        }

    def _doctor_checks(self, mode: str) -> list[dict]:
        checks = [
            {"ok": True, "label": "Python", "detail": "3.13.0 (mock)"},
            {"ok": True, "label": "ffmpeg", "detail": "8.0.1 (mock)"},
            {"ok": True, "label": "libass (complex-script captions)", "detail": "available"},
            {"ok": True, "label": "LLM", "detail": "Google Gemini (mock key)"},
            {"ok": True, "label": "Voice", "detail": "edge"},
            {"ok": True, "label": "Visual source animation", "detail": "no key needed"},
            {"ok": True, "label": "edge-tts", "detail": "installed"},
            # Non-critical failure: must NOT block the workflow.
            {"ok": False, "label": "Music", "detail": "none (add tracks to music/)"},
        ]
        if mode == "fail_llm":
            for c in checks:
                if c["label"] == "LLM":
                    c["ok"] = False
                    c["detail"] = "Google Gemini: set GEMINI_API_KEY or GOOGLE_API_KEY in .env"
        return checks

    def _tiny_fixture(self) -> bytes:
        """A valid but <3 s clip: finalize-video.sh normalises it fine, QC then rejects duration."""
        if self._tiny_bytes is None:
            path = self.save_dir / "tiny-1s.mp4"
            if not path.is_file():
                subprocess.run(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                     "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=1.2",
                     "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.2",
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-shortest", str(path)],
                    check=True,
                )
            self._tiny_bytes = path.read_bytes()
        return self._tiny_bytes

    def _meta_for_mock(self, mode: str) -> tuple[int, dict]:
        if mode == "missing":
            return 404, {"error": "not found"}
        meta = copy.deepcopy(self.meta)
        if mode == "credits":
            desc = str(meta.get("description") or "")
            for para in (
                "Footage: Pexels & Pixabay (mock CC sources)",
                "Music: none",
                "Made with PurffleShorts (mock credit line)",
            ):
                if para not in desc:
                    desc = desc.rstrip() + "\n\n" + para
            meta["description"] = desc
        return 200, meta

    def _purffle(self, method: str, sub: str, query: dict, headers: dict, body: bytes):
        token = str(self.config.get("studio_token") or "")
        given_token = headers.get("x-studio-token", "")
        token_ok = (not token) or (given_token == token)

        if method == "GET" and sub == "/api/doctor":
            mode = str(self.config.get("doctor_mode") or "ok")
            self.log("purffle.doctor", mode=mode, token_ok=token_ok)
            if mode == "http_500":
                return json_resp(500, {"error": "mock doctor failure"})
            return json_resp(200, self._doctor_checks(mode))

        if method == "POST" and sub == "/api/make":
            if not token_ok:
                self.log("purffle.make", token_ok=False)
                return json_resp(403, {"error": "bad token"})
            try:
                req = json.loads(body.decode("utf-8") or "{}")
            except Exception:
                return json_resp(400, {"error": "bad json"})
            self.log("purffle.make", token_ok=True, body=req)
            if self.config.get("make_fail"):
                return json_resp(500, {"error": "mock make failure"})
            with self.lock:
                jid = self.next_job_id
                self.next_job_id += 1
                label = str(req.get("topic") or req.get("script", {}).get("title") or "mock reel")[:120]
                job = {
                    "id": jid,
                    "kind": "make",
                    "label": label,
                    "params": req,
                    "status": "queued",
                    "stage": "",
                    "pct": 0,
                    "message": "Queued",
                    "result": {},
                    "log": [f"mock job {jid} created"],
                    "created": time.time(),
                    "started": None,
                    "finished": None,
                    "_polls": 0,
                    "_render_id": self.render_id,
                }
                self.render_id += 1
                self.jobs[jid] = job
            return json_resp(200, {"job": jid})

        m = re.fullmatch(r"/api/jobs/(\d+)", sub)
        if method == "GET" and m:
            jid = int(m.group(1))
            with self.lock:
                job = self.jobs.get(jid)
                if not job:
                    self.log("purffle.job", job=jid, found=False)
                    return json_resp(404, {"error": "not found"})
                job["_polls"] += 1
                n = job["_polls"]
                if job["status"] in ("done", "failed", "cancelled"):
                    pass
                elif self.config.get("render_stuck"):
                    if job["started"] is None:
                        job["started"] = time.time()
                    job["status"] = "running"
                    job["stage"] = "render"
                    job["pct"] = min(90, 15 + n * 5)
                    job["message"] = "Mock stuck render"
                    job["log"].append(f"poll {n}: still rendering…")
                elif n <= int(self.config.get("render_polls_before_done") or 0):
                    if job["started"] is None:
                        job["started"] = time.time()
                    job["status"] = "running"
                    job["stage"] = "render"
                    job["pct"] = min(95, 20 + 30 * n)
                    job["message"] = f"Rendering scene {n} (mock)"
                    job["log"].append(f"poll {n}: rendering {job['pct']}%")
                elif self.config.get("render_fail"):
                    if job["started"] is None:
                        job["started"] = time.time()
                    job["status"] = "failed"
                    job["stage"] = "render"
                    job["pct"] = 50
                    job["message"] = job["label"]
                    job["result"] = {"error": "All LLM providers failed:\n  gemini:gemini-4-hydrogen: HTTP 503 — high demand"}
                    job["finished"] = time.time()
                    job["log"].append("mock render failed")
                else:
                    if job["started"] is None:
                        job["started"] = time.time()
                    job["status"] = "done"
                    job["stage"] = "done"
                    job["pct"] = 100
                    job["message"] = "Ready"
                    job["result"] = {
                        "ok": True,
                        "title": self.meta.get("title") or str(job["params"].get("topic") or "mock reel"),
                        "status": "done",
                        "youtube_id": None,
                        "error": None,
                        "id": job["_render_id"],
                        "score": None,
                        "language": "hi",
                        "seconds": round(float(self.meta.get("duration") or 20.87), 2),
                        "reason": "",
                        "posts": {},
                        "variants": [],
                    }
                    job["finished"] = time.time()
                    job["log"].append("mock render done")
                ev = self.log("purffle.job", job=jid, poll=n, status=job["status"], stage=job["stage"], pct=job["pct"])
                _ = ev
                return json_resp(200, self._job_public(job))

        m = re.fullmatch(r"/files/(\d+)/([\w.]+)", sub)
        if method == "GET" and m:
            fid, name = m.group(1), m.group(2)
            if name == "short.mp4":
                mode = str(self.config.get("short_file") or "fixture")
                self.log("purffle.file.short", file_id=fid, mode=mode)
                if mode == "missing":
                    return text_resp(404, "not found")
                if mode == "garbage":
                    data = b"this is not an mp4 file, just mock garbage bytes\n" * 64
                    return bytes_resp(200, data, "video/mp4", {"Accept-Ranges": "bytes"})
                if mode == "tiny":
                    return bytes_resp(200, self._tiny_fixture(), "video/mp4", {"Accept-Ranges": "bytes"})
                return bytes_resp(200, self.short_bytes, "video/mp4", {"Accept-Ranges": "bytes"})
            if name == "metadata.json":
                mode = str(self.config.get("metadata_mode") or "credits")
                status, meta = self._meta_for_mock(mode)
                desc = str(meta.get("description") or "")
                self.log("purffle.file.metadata", file_id=fid, mode=mode, status=status, description_len=len(desc))
                if status != 200:
                    return json_resp(status, meta)
                return bytes_resp(200, json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"), "application/json; charset=utf-8")
            self.log("purffle.file.other", file_id=fid, name=name)
            return text_resp(404, "not found")

        self.log("purffle.unknown", method=method, path=sub)
        return json_resp(404, {"error": "mock purffle: no route", "method": method, "path": sub})

    # ────────────────────────────────────────────────────────────────────────
    # Fake Telegram Bot API
    # ────────────────────────────────────────────────────────────────────────
    def _telegram(self, method: str, sub: str, query: dict, headers: dict, body: bytes):
        m = re.fullmatch(r"/bot([^/]+)/([A-Za-z]+)", sub)
        if not m:
            return json_resp(404, {"ok": False, "error_code": 404, "description": "Not Found: mock telegram route"})
        token, api_method = m.group(1), m.group(2)
        if token != str(self.config.get("telegram_bot_token")):
            return json_resp(401, {"ok": False, "error_code": 401, "description": "Unauthorized"})
        ct = headers.get("content-type", "")

        if api_method == "sendMessage" and method == "POST":
            form = parse_form(ct, body)
            chat_id = as_int(form.get("chat_id"), 0)
            text = form.get("text", "")
            with self.lock:
                msg_id = self.next_message_id
                self.next_message_id += 1
                rec = {"message_id": msg_id, "chat_id": chat_id, "text": text, "ts": time.time()}
                self.sent_messages.append(rec)
                self.log("tg.sendMessage", message_id=msg_id, chat_id=chat_id, text=text)
            return json_resp(200, {"ok": True, "result": {"message_id": msg_id, "from": {"id": 500000001, "is_bot": True, "first_name": "Reel Factory"}, "chat": {"id": chat_id, "type": "private"}, "date": int(time.time()), "text": text}})

        if api_method == "sendVideo" and method == "POST":
            fields, files = parse_multipart(ct, body)
            video = files.get("video")
            chat_id = as_int(fields.get("chat_id"), 0)
            caption = fields.get("caption", "")
            rm_raw = fields.get("reply_markup", "")
            rm = None
            try:
                rm = json.loads(rm_raw) if rm_raw else None
            except Exception:
                rm = None
            base = {
                "chat_id": chat_id,
                "caption": caption,
                "caption_len": len(caption),
                "reply_markup": rm,
                "reply_markup_raw": rm_raw,
                "supports_streaming": fields.get("supports_streaming"),
            }
            if self.config.get("sendvideo_fail"):
                self.log("tg.sendVideo", **base, failed=True)
                return json_resp(400, {"ok": False, "error_code": 400, "description": "Bad Request: mock sendVideo failure"})
            if not video or not video["data"]:
                self.log("tg.sendVideo", **base, failed=True, reason="no video part")
                return json_resp(400, {"ok": False, "error_code": 400, "description": "Bad Request: video is missing"})
            data = video["data"]
            with self.lock:
                msg_id = self.next_message_id
                self.next_message_id += 1
                saved = self.save_dir / f"preview-{msg_id}.mp4"
                try:
                    saved.write_bytes(data)
                except OSError:
                    saved = None
                info = {
                    "message_id": msg_id,
                    **base,
                    "video": {
                        "filename": video.get("filename"),
                        "content_type": video.get("content_type"),
                        "size": len(data),
                        "sha256": sha256(data),
                    },
                    "saved_to": str(saved) if saved else None,
                }
                self.previews.append(info)
                self.log("tg.sendVideo", **info)
            return json_resp(200, {"ok": True, "result": {
                "message_id": msg_id,
                "from": {"id": 500000001, "is_bot": True, "first_name": "Reel Factory", "username": "reel_factory_mock_bot"},
                "chat": {"id": chat_id, "type": "private"},
                "date": int(time.time()),
                "caption": caption,
                "video": {"file_id": "mock-video", "file_unique_id": "mock-video-u", "width": 1080, "height": 1920, "duration": 21, "file_size": len(data), "mime_type": "video/mp4"},
            }})

        if api_method == "getUpdates" and method == "GET":
            offset = as_int((query.get("offset") or ["0"])[0], 0) or 0
            timeout = as_int((query.get("timeout") or ["0"])[0], 0) or 0
            limit = as_int((query.get("limit") or ["100"])[0], 100) or 100
            allowed = (query.get("allowed_updates") or [""])[0]
            if self.config.get("getupdates_fail"):
                self.log("tg.getUpdates", offset=offset, timeout=timeout, allowed_updates=allowed, failed=True)
                return json_resp(409, {"ok": False, "error_code": 409, "description": "Conflict: can't use getUpdates method while webhook is active; use deleteWebhook to delete the webhook first"})
            begin = time.time()
            hold = min(float(timeout), float(self.config.get("longpoll_hold_seconds") or 0))
            deadline = begin + max(0.0, hold)
            avail: list[dict] = []
            while True:
                with self.lock:
                    avail = [copy.deepcopy(u) for u in self.updates if int(u["update_id"]) >= offset][:limit]
                if avail or time.time() >= deadline:
                    break
                time.sleep(0.05)
            waited = round(time.time() - begin, 3)
            self.log("tg.getUpdates", offset=offset, timeout=timeout, allowed_updates=allowed,
                     returned=[int(u["update_id"]) for u in avail], waited=waited, empty=not avail)
            return json_resp(200, {"ok": True, "result": avail})

        if api_method == "answerCallbackQuery" and method == "POST":
            form = parse_form(ct, body)
            rec = {
                "callback_query_id": form.get("callback_query_id", ""),
                "text": form.get("text", ""),
                "show_alert": form.get("show_alert"),
                "ts": time.time(),
            }
            with self.lock:
                self.callback_answers.append(rec)
                self.log("tg.answerCallbackQuery", **rec)
            return json_resp(200, {"ok": True, "result": True})

        if api_method == "editMessageCaption" and method == "POST":
            form = parse_form(ct, body)
            rm_raw = form.get("reply_markup", "")
            rm = None
            try:
                rm = json.loads(rm_raw) if rm_raw else None
            except Exception:
                rm = None
            rec = {
                "chat_id": as_int(form.get("chat_id"), 0),
                "message_id": as_int(form.get("message_id"), 0),
                "caption": form.get("caption", ""),
                "reply_markup": rm,
                "reply_markup_raw": rm_raw,
                "ts": time.time(),
            }
            with self.lock:
                self.edits.append(rec)
                self.log("tg.editMessageCaption", **rec)
            return json_resp(200, {"ok": True, "result": {"message_id": rec["message_id"], "chat": {"id": rec["chat_id"], "type": "private"}, "caption": rec["caption"]}})

        self.log("tg.unknown", method=method, api_method=api_method)
        return json_resp(404, {"ok": False, "error_code": 404, "description": f"Not Found: mock telegram {api_method}"})

    # ────────────────────────────────────────────────────────────────────────
    # Fake Supabase Storage
    # ────────────────────────────────────────────────────────────────────────
    def _supabase(self, method: str, sub: str, query: dict, headers: dict, body: bytes):
        key = str(self.config.get("supabase_service_key") or "")
        auth_ok = headers.get("authorization", "") == f"Bearer {key}" and headers.get("apikey", "") == key

        m = re.fullmatch(r"/storage/v1/object/public/([^/]+)/(.+)", sub)
        if method == "GET" and m:
            bucket, obj_path = m.group(1), m.group(2)
            with self.lock:
                data = self.objects.get((bucket, obj_path))
                self.log("supabase.public_get", bucket=bucket, path=obj_path, found=data is not None)
            if data is None:
                return json_resp(404, {"statusCode": "404", "error": "not_found", "message": "Object not found"})
            return bytes_resp(200, data, "video/mp4")

        m = re.fullmatch(r"/storage/v1/object/([^/]+)/(.+)", sub)
        if method == "DELETE" and m and auth_ok:
            with self.lock:
                found = self.objects.pop(m.groups(), None) is not None
                self.log("supabase.remove", path=m.group(2), found=found)
            return json_resp(200 if found else 404, {"message": "Deleted" if found else "Missing"})
        if method in ("POST", "PUT", "PATCH") and m:
            bucket, obj_path = m.group(1), m.group(2)
            full = f"{bucket}/{obj_path}"
            rec = {
                "bucket": bucket,
                "path": obj_path,
                "key": full,
                "size": len(body),
                "sha256": sha256(body),
                "auth_ok": auth_ok,
                "headers": {
                    "content-type": headers.get("content-type"),
                    "x-upsert": headers.get("x-upsert"),
                    "cache-control": headers.get("cache-control"),
                },
            }
            if not auth_ok:
                self.log("supabase.upload", **rec, status=401)
                return json_resp(401, {"statusCode": "401", "error": "Unauthorized", "message": "Invalid API key"})
            if self.config.get("supabase_fail"):
                self.log("supabase.upload", **rec, status=400)
                return json_resp(400, {"statusCode": "400", "error": "InvalidRequest", "message": "Mock upload failure"})
            with self.lock:
                self.objects[(bucket, obj_path)] = body
                try:
                    (self.save_dir / f"supa-{Path(obj_path).name}").write_bytes(body)
                except OSError:
                    pass
                self.log("supabase.upload", **rec, status=200)
            return json_resp(200, {"Key": full, "Id": f"mock-object-{sha256(body)[:12]}"})

        self.log("supabase.unknown", method=method, path=sub)
        return json_resp(404, {"statusCode": "404", "error": "not_found", "message": f"mock supabase: no route {method} {sub}"})

    # ────────────────────────────────────────────────────────────────────────
    # Fake Instagram API with Instagram Login
    # ────────────────────────────────────────────────────────────────────────
    def _ig_error(self, status: int, message: str, *, code: int = 100, subcode=None, user_msg: str | None = None, user_title: str | None = None, etype: str = "OAuthException"):
        err = {"message": message, "type": etype, "code": code, "fbtrace_id": "mockTraceId"}
        if subcode is not None:
            err["error_subcode"] = subcode
        if user_msg:
            err["error_user_msg"] = user_msg
        if user_title:
            err["error_user_title"] = user_title
        return json_resp(status, {"error": err})

    def _ig(self, method: str, sub: str, query: dict, headers: dict, body: bytes):
        m = re.match(r"^/(v\d+(?:\.\d+)?)(/.*)$", sub)
        version = m.group(1) if m else "?"
        rest = m.group(2) if m else sub
        expected_token = str(self.config.get("ig_access_token") or "")
        auth_ok = headers.get("authorization", "") == f"Bearer {expected_token}"
        ig_user = str(self.config.get("ig_user_id") or "")
        ct = headers.get("content-type", "")

        if not auth_ok:
            self.log("ig.auth_failed", method=method, path=rest, version=version)
            return self._ig_error(401, "Invalid OAuth access token - Cannot parse an access token", code=190)

        # POST /<IG_USER_ID>/media
        mm = re.fullmatch(r"/([^/]+)/media", rest)
        if method == "POST" and mm:
            user = mm.group(1)
            form = parse_form(ct, body)
            video_url = form.get("video_url", "")
            fetchable = None
            pm = re.match(r"^/supabase/storage/v1/object/public/([^/]+)/(.+)$", urlsplit(video_url).path) if video_url else None
            if pm:
                with self.lock:
                    fetchable = (unquote(pm.group(1)), unquote(pm.group(2))) in self.objects
            base = {
                "user": user,
                "version": version,
                "fields": form,
                "caption_len": len(form.get("caption", "")),
                "video_url_fetchable": fetchable,
            }
            if self.config.get("ig_create_fail"):
                with self.lock:
                    self.log("ig.create_container", **base, failed=True)
                return self._ig_error(400, "Error validating video", subcode=2207042,
                                      user_msg="Mock: video rejected by Instagram", user_title="Video validation failed")
            if user != ig_user:
                with self.lock:
                    self.log("ig.create_container", **base, failed=True, reason="wrong ig user id")
                return self._ig_error(400, f"Unsupported post request for user {user}")
            if form.get("media_type") != "REELS" or not video_url:
                with self.lock:
                    self.log("ig.create_container", **base, failed=True, reason="missing media_type/video_url")
                return self._ig_error(400, "Mock: media_type=REELS and video_url are required")
            with self.lock:
                seq = self.next_container_seq
                self.next_container_seq += 1
                cid = f"1789{seq:012d}"
                self.containers[cid] = {
                    "id": cid,
                    "user": user,
                    "fields": form,
                    "polls_left": int(self.config.get("ig_polls_before_done") or 0),
                    "checks": 0,
                    "status_code": "IN_PROGRESS",
                    "created": time.time(),
                }
                self.log("ig.create_container", **base, container_id=cid)
            return json_resp(200, {"id": cid})

        # POST /<IG_USER_ID>/media_publish
        mm = re.fullmatch(r"/([^/]+)/media_publish", rest)
        if method == "POST" and mm:
            user = mm.group(1)
            form = parse_form(ct, body)
            creation_id = form.get("creation_id", "")
            base = {"user": user, "version": version, "creation_id": creation_id}
            with self.lock:
                container = self.containers.get(creation_id)
                if self.config.get("ig_publish_fail"):
                    self.log("ig.publish", **base, failed=True)
                    return self._ig_error(400, "Mock publish failure", user_msg="Mock: publish failed", user_title="Publish failed")
                if user != ig_user:
                    self.log("ig.publish", **base, failed=True, reason="wrong user")
                    return self._ig_error(400, f"Unsupported post request for user {user}")
                if not container or container["status_code"] != "FINISHED":
                    self.log("ig.publish", **base, failed=True, reason="container not ready",
                             container_status=container["status_code"] if container else None)
                    return self._ig_error(400, "Mock: container is not ready for publishing", subcode=2207029,
                                          user_msg="Mock: container is not ready")
                seq = self.next_media_seq
                self.next_media_seq += 1
                mid = f"1790{seq:012d}"
                permalink = f"https://www.instagram.com/reel/MOCKREEL{seq:04d}/"
                self.media[mid] = {"id": mid, "user": user, "container_id": creation_id, "permalink": permalink, "created": time.time()}
                self.log("ig.publish", **base, media_id=mid, permalink=permalink)
            return json_resp(200, {"id": mid})

        # GET /<container_id or media_id>?fields=...
        mm = re.fullmatch(r"/([^/]+)", rest)
        if method == "GET" and mm:
            oid = mm.group(1)
            fields = (query.get("fields") or [""])[0]
            with self.lock:
                if oid in self.containers:
                    c = self.containers[oid]
                    c["checks"] += 1
                    if self.config.get("ig_status_error"):
                        c["status_code"] = "ERROR"
                    elif c["status_code"] != "FINISHED":
                        if c["polls_left"] > 0:
                            c["polls_left"] -= 1
                            c["status_code"] = "IN_PROGRESS"
                        else:
                            c["status_code"] = "FINISHED"
                    code_now = c["status_code"]
                    self.log("ig.check_container", container_id=oid, check=c["checks"], status_code=code_now, fields=fields, version=version)
                    return json_resp(200, {"id": oid, "status_code": code_now, "status": code_now})
                if oid in self.media:
                    media = self.media[oid]
                    self.log("ig.permalink", media_id=oid, permalink=media["permalink"], fields=fields, version=version)
                    return json_resp(200, {"id": oid, "permalink": media["permalink"]})
            self.log("ig.unknown_object", oid=oid, fields=fields)
            return self._ig_error(400, "Unsupported get request. Object with ID does not exist", code=100, etype="GraphMethodException")

        self.log("ig.unknown", method=method, path=rest, version=version)
        return self._ig_error(404, f"mock instagram: no route {method} {rest}")


# ─────────────────────────────────────────────────────────────────────────────
# HTTP layer
# ─────────────────────────────────────────────────────────────────────────────
class MockHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "ReelFactoryMock/1.0"

    def log_message(self, fmt, *args):
        if getattr(self.server, "verbose_http", False):
            super().log_message(fmt, *args)

    def _read_body(self) -> bytes:
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            chunks = []
            while True:
                line = self.rfile.readline().strip()
                if not line:
                    continue
                size = int(line.split(b";")[0], 16)
                if size == 0:
                    while True:
                        trailer = self.rfile.readline()
                        if trailer in (b"\r\n", b"\n", b""):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)
            return b"".join(chunks)
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        return self.rfile.read(n) if n > 0 else b""

    def _handle(self):
        body = self._read_body() if self.command in ("POST", "PUT", "PATCH", "DELETE") else b""
        status, headers, out = self.server.app.dispatch(self.command, self.path, self.headers, body)
        try:
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            if self.command != "HEAD" and out:
                self.wfile.write(out)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_PATCH = _handle
    do_DELETE = _handle
    do_HEAD = _handle


class MockServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr: tuple[str, int], app: MockApp, verbose_http: bool = False):
        self.app = app
        self.verbose_http = verbose_http
        super().__init__(addr, MockHandler)


def make_server(host: str = "127.0.0.1", port: int = 9999, *, fixture_dir: Path | None = None,
                save_dir: Path | None = None, verbose: bool = False, studio_token: str | None = None,
                verbose_http: bool = False) -> MockServer:
    if studio_token is None:
        studio_token = "mock-studio"
    app = MockApp(fixture_dir=fixture_dir, save_dir=save_dir, verbose=verbose, studio_token=studio_token)
    return MockServer((host, port), app, verbose_http=verbose_http)


def main():
    ap = argparse.ArgumentParser(description="Mock Purffle/Telegram/Supabase/Instagram server for Reel Factory")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9999)
    ap.add_argument("--fixture-dir", type=Path, default=None)
    ap.add_argument("--save-dir", type=Path, default=None)
    ap.add_argument("--studio-token", default=None, help="expected X-Studio-Token (default: mock-studio)")
    ap.add_argument("--verbose", action="store_true", help="log every mock event")
    ap.add_argument("--verbose-http", action="store_true", help="log every HTTP request line")
    args = ap.parse_args()
    srv = make_server(args.host, args.port, fixture_dir=args.fixture_dir, save_dir=args.save_dir,
                      verbose=args.verbose, studio_token=args.studio_token, verbose_http=args.verbose_http)
    print(f"mock server listening on http://{args.host}:{args.port}  (fixture: {srv.app.fixture_dir})", flush=True)
    try:
        srv.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
