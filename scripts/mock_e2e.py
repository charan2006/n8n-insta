#!/usr/bin/env python3
"""End-to-end mock test suite for Reel Factory (01 + 02 workflows).

What it does
------------
1. Imports the workflows into an isolated n8n Compose project.
2. Starts scripts/mock_server.py in-process on 127.0.0.1:9999.
3. Drives the real workflow through http://127.0.0.1:15678/form/reel-factory:
     - approve (happy path: render → Telegram preview → getUpdates → Supabase
       upload → IG container → poll → publish → permalink → success message)
       including ignored stale / wrong-chat callbacks
     - reject, approval timeout
     - render failure, make 500, finalize failure, QC failure, metadata missing
     - render timeout (stuck job)
     - Supabase failure, IG container failure, IG processing ERROR, IG publish
       failure, getUpdates 409, sendVideo failure
     - two requests at once → queued → strictly serialised
     - unhandled error → error workflow alert (02)
4. Asserts the exact mock call sequence + payloads, final MP4/QC files, lock
   ownership/release, getUpdates offsets (no duplicate delivery), Telegram
   messages, and the n8n execution rows / static data.
5. Writes data/work/mock-e2e-report.json and prints PASS/FAIL per scenario.

Prerequisites
-------------
    python3 scripts/manage.py init
    docker compose build n8n
    python3 scripts/mock_e2e.py --restore
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import mock_server  # noqa: E402

N8N = "http://127.0.0.1:15678"
FORM_URL = f"{N8N}/form/reel-factory"
MOCK_PORT = 9999
MOCK_RUN = ROOT / "data" / "work" / "mock-run"
OUT_DIR = MOCK_RUN / "out"
STATE_DIR = MOCK_RUN / "state"
LOCK_DIR = STATE_DIR / "reel.lock"
REPORT_PATH = ROOT / "data" / "work" / "mock-e2e-report.json"

MAIN_WF_ID = "rfMainWf00000001"
ERR_WF_ID = "rfErrorWf0000001"
TG_TOKEN = "123456:TESTTOKEN"
TG_CHAT = 111222333
IG_USER = "17841400000000000"
SUPA_BUCKET = "reels"
PURFFLE_HOST = f"http://host.docker.internal:{MOCK_PORT}"

PASS = "PASS"
FAIL = "FAIL"


class CheckFailed(AssertionError):
    pass


def check(cond, msg):
    if not cond:
        raise CheckFailed(msg)


def check_eq(actual, expected, msg):
    if actual != expected:
        raise CheckFailed(f"{msg}: expected {expected!r}, got {actual!r}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def http(method: str, url: str, data: bytes | None = None, headers: dict | None = None, timeout: float = 15):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def post_json(url: str, obj: dict):
    return http("POST", url, json.dumps(obj, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"})


def multipart_body(fields: dict[str, str]):
    boundary = "----reelfactorymockboundary7d91"
    chunks = []
    for k, v in fields.items():
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n')
    chunks.append(f"--{boundary}--\r\n")
    return "".join(chunks).encode("utf-8"), f"multipart/form-data; boundary={boundary}"


def submit_form(topic: str, style: str = "Facts", duration="20", voice: str = "Male — Madhur"):
    body, ctype = multipart_body({"field-0": topic, "field-1": style, "field-2": str(duration), "field-3": voice})
    return http("POST", FORM_URL, body, {"Content-Type": ctype}, timeout=20)


def query(sql, *args):
    # Never open the running Docker SQLite database from macOS (different WAL locks).
    js = """
    const db = new (require('node:sqlite').DatabaseSync)('/home/node/.n8n/database.sqlite', {readOnly:true});
    console.log(JSON.stringify(db.prepare(process.argv[1]).all(...JSON.parse(process.argv[2]))));
    db.close();
    """
    return json.loads(subprocess.check_output(["docker", "exec", "reel-factory-test-n8n",
        "node", "-e", js, sql, json.dumps(args)]))


def db_rows_after(min_id: int):
    return query("SELECT id,workflowId,status FROM execution_entity WHERE id > ? ORDER BY id", min_id)


def db_max_exec_id() -> int:
    return query("SELECT coalesce(max(id),0) AS n FROM execution_entity")[0]["n"]


def db_static_data() -> dict:
    return json.loads(query("SELECT staticData FROM workflow_entity WHERE id = ?", MAIN_WF_ID)[0]["staticData"] or "{}")


def fixture_expected():
    meta = json.loads((mock_server.resolve_fixture_dir() / "metadata.json").read_text(encoding="utf-8"))
    title = re.sub(r"\s*#shorts\s*$", "", str(meta.get("title") or ""), flags=re.I).strip()
    ig_caption = "Would you travel to space?\n\n#Space #Science #Astronauts"
    return {"title": title, "ig_caption": ig_caption, "meta": meta}


class E2E:
    def __init__(self, *, recreate_docker: bool, verbose_mock: bool):
        self.recreate_docker = recreate_docker
        self.verbose_mock = verbose_mock
        self.srv = None
        self.app: mock_server.MockApp | None = None
        self.results: list[dict] = []
        self.run_started = time.time()

    # ── infrastructure ─────────────────────────────────────────────────────
    def start_mock(self):
        self.srv = mock_server.make_server("127.0.0.1", MOCK_PORT, verbose=self.verbose_mock)
        self.app = self.srv.app
        # Telegram update_ids only ever grow; keep the mock ahead of whatever n8n has stored.
        stored_last = int(db_static_data().get("global", {}).get("lastUpdateId") or 0)
        cursor = STATE_DIR / "telegram-123456.offset"
        self.app.next_update_id = max(1001, stored_last + 1, int(cursor.read_text()) + 1 if cursor.exists() else 0)
        print(f"[e2e] mock next_update_id starts at {self.app.next_update_id} (stored lastUpdateId={stored_last})", flush=True)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    def start_docker_mock(self):
        env = dict(os.environ)
        cmd = ["bash", "scripts/import-workflows.sh", "--mock"]
        print(f"[e2e] {' '.join(cmd)}", flush=True)
        subprocess.run(cmd, cwd=str(ROOT), env=env, check=True)
        deadline = time.time() + 90
        while time.time() < deadline:
            try:
                s1, _ = http("GET", f"{N8N}/healthz", timeout=2)
                s2, _ = http("GET", FORM_URL, timeout=2)
                if s1 == 200 and s2 == 200:
                    print(f"[e2e] n8n ready ({int(time.time() - self.run_started)}s)", flush=True)
                    return
            except Exception:
                pass
            time.sleep(1.0)
        raise RuntimeError("n8n did not become ready with the mock env in 90s")

    def restore_docker(self):
        subprocess.run(["docker", "compose", "-p", "reel-factory-test", "-f", "docker-compose.yml", "-f", "docker-compose.mock.yml", "stop", "n8n"],
                       cwd=str(ROOT), check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def shutdown(self):
        if self.srv:
            try:
                self.srv.shutdown()
                self.srv.server_close()
            except Exception:
                pass

    # ── mock state helpers ─────────────────────────────────────────────────
    def reset(self, **flags):
        self.app.reset(flags)

    def events(self, kind: str | None = None, after_seq: int = 0):
        with self.app.lock:
            evs = list(self.app.events)
        if kind:
            evs = [e for e in evs if e["kind"] == kind or (kind.endswith(".") and e["kind"].startswith(kind))]
        return [e for e in evs if e["seq"] > after_seq]

    def wait_event(self, pred, timeout: float, what: str, after_seq: int = 0):
        deadline = time.time() + timeout
        while True:
            with self.app.lock:
                evs = [e for e in self.app.events if e["seq"] > after_seq]
                for ev in evs:
                    if pred(ev):
                        return ev
            if time.time() >= deadline:
                tail = [(e["seq"], e["kind"]) for e in evs[-25:]]
                raise CheckFailed(f"timed out after {timeout}s waiting for {what}; recent events: {tail}")
            time.sleep(0.05)

    def wait_kind(self, kind: str, timeout: float, what: str | None = None, after_seq: int = 0, **match):
        def pred(ev):
            if ev["kind"] != kind and not (kind.endswith(".") and ev["kind"].startswith(kind)):
                return False
            for k, v in match.items():
                if ev.get(k) != v:
                    return False
            return True
        return self.wait_event(pred, timeout, what or f"event {kind} {match}", after_seq)

    def wait_sent(self, needle: str, timeout: float, after_seq: int = 0):
        def pred(ev):
            return ev["kind"] == "tg.sendMessage" and needle in ev.get("text", "")
        return self.wait_event(pred, timeout, f"Telegram message containing {needle!r}", after_seq=after_seq)

    def wait_db(self, prev_max: int, count: int, timeout: float, statuses: tuple[str, ...] = ("success",)):
        deadline = time.time() + timeout
        last = []
        while True:
            rows = [r for r in db_rows_after(prev_max) if r["workflowId"] == MAIN_WF_ID]
            last = rows
            if len(rows) >= count and all(r["status"] in statuses for r in rows[:count]):
                return rows[:count]
            if time.time() >= deadline:
                raise CheckFailed(f"execution rows not saved as expected after {timeout}s (wanted {count} rows with status in {statuses}); got {last}")
            time.sleep(0.25)

    def lock_exists(self) -> bool:
        return LOCK_DIR.exists()

    def lock_owner(self) -> dict | None:
        try:
            return json.loads((LOCK_DIR / "owner.json").read_text(encoding="utf-8"))
        except Exception:
            return None

    # ── scenario plumbing ──────────────────────────────────────────────────
    def scenario(self, name: str, fn):
        print(f"\n[e2e] ── {name} ──", flush=True)
        t0 = time.time()
        result = {"name": name, "status": PASS, "seconds": 0, "error": None, "notes": {}}
        prev_max = db_max_exec_id()
        try:
            fn(result, prev_max)
        except Exception as e:
            result["status"] = FAIL
            result["error"] = f"{type(e).__name__}: {e}"
            print(f"[e2e] FAIL {name}: {result['error']}", flush=True)
            try:
                tail = [(ev["seq"], ev["kind"], {k: v for k, v in ev.items() if k in ("status", "status_code", "offset", "returned")}) for ev in self.events()[-14:]]
                print(f"[e2e]   recent events: {tail}", flush=True)
            except Exception:
                pass
            if self.verbose_mock:
                traceback.print_exc()
        result["seconds"] = round(time.time() - t0, 1)
        if result["status"] == PASS:
            print(f"[e2e] PASS {name} ({result['seconds']}s)", flush=True)
        self.results.append(result)
        return result

    # ── shared flow helpers ────────────────────────────────────────────────
    def preview_request_id(self, preview: dict) -> str:
        try:
            data = preview["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        except Exception:
            raise CheckFailed(f"preview reply_markup missing approve button: {preview.get('reply_markup')!r}")
        check(data.startswith("approve:"), f"first button callback_data should be approve:<id>, got {data!r}")
        return data.split(":", 1)[1]

    def callback(self, request_id: str, action: str = "approve", **kw):
        payload = {"requestId": request_id, "action": action, **kw}
        status, body = post_json(f"http://127.0.0.1:{MOCK_PORT}/_mock/callback", payload)
        check_eq(status, 200, "mock callback control")
        return json.loads(body)["update"]

    def approve_preview(self, preview: dict, timeout: float = 75):
        """Push an approve callback for the preview and wait for the success message."""
        req_id = self.preview_request_id(preview)
        upd = self.callback(req_id, "approve", messageId=preview["message_id"])
        msg = self.wait_sent("Posted to Instagram", timeout)
        return req_id, upd, msg

    def assert_exactly_one_success_and_no_failure(self, req_id: str):
        sent = self.events("tg.sendMessage")
        ok = [e for e in sent if "Posted to Instagram" in e["text"]]
        bad = [e for e in sent if "Reel failed" in e["text"] or "❌" in e["text"]]
        check_eq(len(ok), 1, "one success message")
        check(not bad, f"unexpected failure messages: {[b['text'] for b in bad]}")

    # ── scenarios ──────────────────────────────────────────────────────────
    def sc_fail_llm(self, result, prev_max):
        self.reset(doctor_mode="fail_llm")
        topic = "प्रीफ्लाइट टेस्ट — Gemini key नहीं है"
        s, body = submit_form(topic, "Story", "25", "Female — Swara")
        check_eq(s, 200, "form POST")
        msg = self.wait_sent("Reel failed", 20)
        text = msg["text"]
        check(text.startswith("❌ Reel failed\nRequest: reel-"), f"unexpected failure text: {text!r}")
        check(topic in text, "failure message mentions topic")
        check("LLM" in text and "GEMINI_API_KEY" in text and "Footage" not in text,
              f"only the missing Gemini key should block keyless footage: {text!r}")
        check_eq(msg["chat_id"], TG_CHAT, "failure message chat id")
        kinds = [e["kind"] for e in self.events()]
        check("purffle.make" not in kinds, "render must not start when preflight fails")
        check("tg.sendVideo" not in kinds, "no preview on preflight failure")
        check("supabase.upload" not in kinds and "ig.create_container" not in kinds, "nothing uploaded/published")
        rows = self.wait_db(prev_max, 1, 10, statuses=("success",))
        check(not self.lock_exists(), "lock must be released after preflight failure")
        result["notes"] = {"failure_message": text}

    def sc_approve(self, result, prev_max):
        self.reset(render_polls_before_done=1, ig_polls_before_done=1)
        fx = fixture_expected()
        sd_before = db_static_data().get("global", {}).get("lastUpdateId")
        expected_first_offset = (int(sd_before) + 1) if sd_before else 0
        topic = "अंतरिक्ष में इंसानी शरीर"
        s, body = submit_form(topic, "Facts", "20", "Male — Madhur")
        check_eq(s, 200, "form POST")
        preview = self.wait_kind("tg.sendVideo", 75, "Telegram preview video")
        req_id = self.preview_request_id(preview)
        result["notes"]["requestId"] = req_id

        # ── initial call sequence up to the preview ──
        evs = self.events()
        kinds = [e["kind"] for e in evs]
        check_eq(kinds[0], "purffle.doctor", "first call is /api/doctor")
        check_eq(kinds[1], "purffle.make", "second call is /api/make")
        doc = evs[0]
        check(doc["token_ok"], "doctor called with the studio token")
        make = evs[1]
        check(make["token_ok"], "/api/make called with X-Studio-Token")
        expected_body = {
            "topic": topic, "style": "facts", "language": "hi", "duration": 20, "aspect": "9:16",
            "tts": "edge", "voice": "hi-IN-MadhurNeural", "review": "off",
            "visuals": ["animation"], "upload": False,
        }
        check_eq(make["body"], expected_body, "/api/make body")
        jobs = self.events("purffle.job")
        check(len(jobs) >= 2, "render polled through the running loop at least twice")
        check_eq(jobs[0]["status"], "running", "first poll running")
        check_eq(jobs[-1]["status"], "done", "last poll done")
        short_files = self.events("purffle.file.short")
        check_eq(len(short_files), 1, "one short.mp4 download for finalize")
        check_eq(short_files[0]["file_id"], "777", "finalize downloads result.id 777")
        meta_ev = self.events("purffle.file.metadata")
        check_eq(len(meta_ev), 1, "metadata.json fetched once for caption")

        # ── preview message, video and caption ──
        check_eq(preview["chat_id"], TG_CHAT, "preview chat id")
        kb = preview["reply_markup"]
        check(isinstance(kb, dict) and "inline_keyboard" in kb, f"reply_markup must be inline keyboard JSON: {kb!r}")
        row = kb["inline_keyboard"][0]
        check_eq(len(row), 2, "two buttons in the preview keyboard")
        check_eq(row[0]["callback_data"], f"approve:{req_id}", "approve button data")
        check_eq(row[1]["callback_data"], f"reject:{req_id}", "reject button data")
        check(row[0]["text"].startswith("✅") and row[1]["text"].startswith("❌"), "button labels")

        qc_path = OUT_DIR / f"{req_id}.qc.json"
        mp4_path = OUT_DIR / f"{req_id}.mp4"
        check(mp4_path.is_file() and qc_path.is_file(), "final MP4 and QC json exist in data/out")
        qc = json.loads(qc_path.read_text(encoding="utf-8"))
        check_eq(qc["ok"], True, "QC ok")
        check_eq((qc["width"], qc["height"]), (1080, 1920), "QC 1080x1920")
        check_eq((qc["vcodec"], qc["acodec"], qc["pix_fmt"]), ("h264", "aac", "yuv420p"), "QC codecs/pix_fmt")
        check_eq(qc["sample_rate"], 48000, "QC sample rate")
        check(qc["faststart"] is True, "QC faststart")
        check(3 <= qc["duration"] <= 900, f"QC duration sane: {qc['duration']}")

        check(preview["video"]["content_type"].startswith("video/mp4"), f"preview multipart content-type: {preview['video']}")
        check_eq(preview["video"]["filename"], "reel.mp4", "preview filename")
        check_eq(preview["video"]["size"], qc["bytes"], "preview video size == finalized QC bytes")
        check_eq(preview["video"]["sha256"], sha256_file(mp4_path), "preview video bytes == finalized MP4")
        saved_preview = Path(preview["saved_to"])
        check(saved_preview.is_file() and sha256_file(saved_preview) == preview["video"]["sha256"], "mock saved preview equals finalized MP4")

        qc_line = f"📱 9:16 · {qc['duration']:.1f}s · {qc['bytes'] / 1048576:.1f} MB"
        expected_caption = f"🎬 {fx['title']}\n\n{fx['ig_caption']}\n\n{qc_line}\n\n⏳ Review and approve or reject below."
        check(len(expected_caption) <= 1024, "fixture preview caption fits Telegram's 1024 limit")
        check_eq(preview["caption"], expected_caption, "preview caption (title stripped, credits stripped, QC line, instruction)")
        for bad in ("Emoji:", "Footage:", "Music:", "Made with PurffleShorts", "#shorts\n"):
            check(bad not in preview["caption"], f"preview caption must not contain {bad!r}")
        check(preview["supports_streaming"] == "true", "supports_streaming sent")

        # ── while waiting: lock held by this execution ──
        owner = self.lock_owner()
        check(owner is not None, "lock owner.json exists while waiting for approval")
        check_eq(owner["requestId"], req_id, "lock owner requestId")
        check_eq(owner["executionId"], str(preview.get("executionId") or owner["executionId"]), "lock owner executionId present")
        exec_id = str(owner["executionId"])
        result["notes"]["executionId"] = exec_id

        # ── stale / wrong-chat callbacks must be ignored ──
        u_wrong_chat = self.callback(req_id, "approve", chatId=999999, messageId=preview["message_id"])
        u_stale = self.callback("reel-old-000", "approve", messageId=preview["message_id"])
        ids_ignored = [u_wrong_chat["update_id"], u_stale["update_id"]]

        seen_ignored: set[int] = set()

        def got_ignored(ev):
            if ev["kind"] != "tg.getUpdates":
                return False
            seen_ignored.update(ev.get("returned", []))
            return all(i in seen_ignored for i in ids_ignored)

        self.wait_event(got_ignored, 20, "getUpdates delivering the ignored callbacks")
        check(not self.events("tg.answerCallbackQuery"), "ignored callbacks must not be answered")
        check(not self.events("tg.editMessageCaption"), "ignored callbacks must not edit the preview")
        check(not self.events("supabase.upload") and not self.events("ig."), "ignored callbacks must not publish")
        check(self.lock_exists(), "lock still held after ignored callbacks")

        # ── real approve ──
        upd = self.callback(req_id, "approve", messageId=preview["message_id"])
        real_update_id = upd["update_id"]
        success = self.wait_sent("Posted to Instagram", 75)

        # ── Telegram feedback ──
        answers = self.events("tg.answerCallbackQuery")
        check_eq(len(answers), 1, "exactly one answerCallbackQuery")
        check_eq(answers[0]["callback_query_id"], f"cbq-{real_update_id}", "answered the real callback")
        check_eq(answers[0]["text"], "✅ Approved — publishing to Instagram…", "approve answer text")
        edits = self.events("tg.editMessageCaption")
        check_eq(len(edits), 1, "exactly one caption edit")
        check_eq(edits[0]["chat_id"], TG_CHAT, "edit chat id")
        check_eq(edits[0]["message_id"], preview["message_id"], "edit message id == preview message")
        check_eq(edits[0]["caption"], f"✅ Approved — publishing to Instagram…\n\n{fx['title']}", "approved caption")
        check_eq(edits[0]["reply_markup"], {"inline_keyboard": []}, "keyboard removed on edit")
        # order: answer → mark → upload → IG
        seq_of = {e["kind"]: e["seq"] for e in self.events()}
        check(answers[0]["seq"] < edits[0]["seq"] < seq_of["supabase.upload"] < seq_of["ig.create_container"], "approve feedback precedes upload/IG calls")

        # ── Supabase upload ──
        ups = self.events("supabase.upload")
        check_eq(len(ups), 1, "exactly one Supabase upload")
        up = ups[0]
        check_eq(up["bucket"], SUPA_BUCKET, "supabase bucket")
        check_eq(up["path"], f"reels/{req_id}.mp4", "supabase object path")
        check_eq(up["key"], f"{SUPA_BUCKET}/reels/{req_id}.mp4", "supabase object key")
        check(up["auth_ok"] is True, "supabase service key headers")
        check_eq(up["size"], qc["bytes"], "uploaded bytes == finalized MP4")
        check_eq(up["sha256"], sha256_file(mp4_path), "uploaded sha256 == finalized MP4")
        check_eq(up["headers"]["x-upsert"], "true", "x-upsert header")
        check_eq(up["headers"]["cache-control"], "max-age=3600", "cache-control header")
        check("video/mp4" in (up["headers"]["content-type"] or ""), f"uploaded content-type: {up['headers']['content-type']}")

        # ── Instagram container + poll + publish + permalink ──
        ics = self.events("ig.create_container")
        check_eq(len(ics), 1, "exactly one IG container created")
        ic = ics[0]
        check(ic.get("failed") is not True, f"IG container creation failed: {ic}")
        check_eq(ic["user"], IG_USER, "IG user id in path")
        check_eq(ic["version"], "v27.0", "IG graph version")
        f = ic["fields"]
        expected_video_url = f"{PURFFLE_HOST}/supabase/storage/v1/object/public/{SUPA_BUCKET}/reels/{req_id}.mp4"
        check_eq(f.get("video_url"), expected_video_url, "IG video_url")
        check_eq(f.get("media_type"), "REELS", "IG media_type")
        check_eq(f.get("caption"), fx["ig_caption"], "IG caption (stripped credits, body + hashtags, <=2200)")
        check_eq(f.get("share_to_feed"), "true", "IG share_to_feed")
        check_eq(f.get("is_ai_generated"), "true", "IG is_ai_generated")
        check_eq(f.get("thumb_offset"), "0", "IG thumb_offset")
        check_eq(ic["video_url_fetchable"], True, "IG video_url resolves to the uploaded public object")
        check(len(f.get("caption", "")) <= 2200, "IG caption <= 2200 chars")
        check(len(re.findall(r"#[^#\s]+", f.get("caption", ""))) <= 30, "IG hashtags <= 30")

        checks_ig = self.events("ig.check_container")
        check(len(checks_ig) >= 2, f"IG container polled at least twice (got {len(checks_ig)})")
        check_eq([c["status_code"] for c in checks_ig[:2]], ["IN_PROGRESS", "FINISHED"], "IG poll statuses")
        check(all(c["container_id"] == ic["container_id"] for c in checks_ig), "IG polls use the container id")
        check(all(c["fields"] == "status_code,status" for c in checks_ig), "IG poll fields query")

        pubs = self.events("ig.publish")
        check_eq(len(pubs), 1, "exactly one media_publish")
        pub = pubs[0]
        check(pub.get("failed") is not True, f"IG publish failed: {pub}")
        check_eq(pub["creation_id"], ic["container_id"], "publish creation_id == container id")
        check_eq(pub["user"], IG_USER, "publish user id")
        perms = self.events("ig.permalink")
        check_eq(len(perms), 1, "one permalink fetch")
        check_eq(perms[0]["media_id"], pub["media_id"], "permalink fetched for published media id")
        check_eq(perms[0]["fields"], "permalink,id", "permalink fields query")
        expected_permalink = f"https://www.instagram.com/reel/MOCKREEL0001/"
        check_eq(perms[0]["permalink"], expected_permalink, "mock permalink")
        check(perms[0]["seq"] > pub["seq"], "permalink fetched after publish")

        # ── success message ──
        expected_success = f"✅ Posted to Instagram!\n\n{fx['title']}\n{expected_permalink}\n\nRequest: {req_id}"
        check_eq(success["text"], expected_success, "success Telegram message")
        check_eq(success["chat_id"], TG_CHAT, "success chat id")
        check(self.events("ig.publish")[0]["seq"] < success["seq"], "success message after publish")
        self.assert_exactly_one_success_and_no_failure(req_id)
        check(self.events("tg.sendVideo")[0]["seq"] < answers[0]["seq"], "approval answer only after the preview was sent")

        # ── getUpdates polling hygiene ──
        gus = self.events("tg.getUpdates")
        check(len(gus) >= 2, "getUpdates polled more than once")
        for g in gus:
            check(isinstance(g["offset"], int), f"offset is integer: {g['offset']!r}")
            check_eq(g["timeout"], 50, "getUpdates long-poll timeout=50")
            check_eq(g["allowed_updates"], '["callback_query"]', "allowed_updates")
        check_eq(gus[0]["offset"], expected_first_offset,
                 "first getUpdates offset = stored lastUpdateId + 1 (0 when none stored)")
        # No update id may be delivered twice; offsets must advance past everything returned.
        seen_returned: list[int] = []
        prev_expected = None
        for g in gus:
            ret = g["returned"]
            for uid in ret:
                check(uid not in seen_returned, f"update {uid} delivered twice (offsets: {[(x['offset'], x['returned']) for x in gus]})")
                seen_returned.append(uid)
            if prev_expected is not None:
                check_eq(g["offset"], prev_expected, "next getUpdates offset == last max update id + 1")
            prev_expected = (max(ret) + 1) if ret else g["offset"]
        check(ids_ignored[0] in seen_returned and ids_ignored[1] in seen_returned, "ignored updates were fetched at least once")
        check(real_update_id in seen_returned, "real approval update fetched")
        # all getUpdates calls happened after preview and before the success message
        check(all(preview["seq"] < g["seq"] < success["seq"] for g in gus), "getUpdates only while waiting for approval")

        # ── persistence: static data, execution row, lock ──
        rows = self.wait_db(prev_max, 1, 15, statuses=("success",))
        check_eq(str(rows[0]["id"]), exec_id, "saved execution id == lock owner executionId")
        sd = db_static_data()
        check_eq(sd.get("global", {}).get("lastUpdateId"), real_update_id, "workflow static data lastUpdateId")
        check(not self.lock_exists(), "lock released after publish")
        removed = self.events("supabase.remove")
        check(len(removed) == 1 and removed[0]["found"] and removed[0]["seq"] > pub["seq"]
              and not self.app.objects, "public object deleted only after publication")
        result["notes"]["preview_message_id"] = preview["message_id"]
        result["notes"]["permalink"] = expected_permalink
        result["notes"]["captions"] = {"preview": preview["caption"], "ig": f.get("caption")}

    def sc_reject(self, result, prev_max):
        self.reset(render_polls_before_done=0)
        topic = "रोचक तथ्य: शहद कभी खराब नहीं होता"
        s, _ = submit_form(topic, "Myth vs Fact", "999", "Female — Swara")
        check_eq(s, 200, "form POST")
        preview = self.wait_kind("tg.sendVideo", 60, "Telegram preview")
        req_id = self.preview_request_id(preview)
        make = self.events("purffle.make")[0]["body"]
        check_eq(make["style"], "myth", "style 'Myth vs Fact' → 'myth'")
        check_eq(make["duration"], 60, "duration 999 clamped to 60")
        check_eq(make["voice"], "hi-IN-SwaraNeural", "female voice → Swara")
        check_eq(make["topic"], topic, "topic passed through")
        upd = self.callback(req_id, "reject", messageId=preview["message_id"])
        edit = self.wait_kind("tg.editMessageCaption", 25, "reject caption edit")
        check_eq(edit["caption"], f"❌ Rejected — nothing was posted.\n\n{fixture_expected()['title']}", "reject caption")
        check(edit["caption"].startswith("❌ Rejected — nothing was posted.\n\n"), "reject caption prefix")
        check_eq(edit["reply_markup"], {"inline_keyboard": []}, "keyboard removed on reject")
        check_eq(edit["message_id"], preview["message_id"], "reject edits the preview message")
        ans = self.events("tg.answerCallbackQuery")
        check_eq(len(ans), 1, "one callback answer")
        check_eq(ans[0]["text"], "❌ Rejected — nothing was posted.", "reject answer text")
        check_eq(ans[0]["callback_query_id"], f"cbq-{upd['update_id']}", "reject answered real callback")
        rows = self.wait_db(prev_max, 1, 15, statuses=("success",))
        kinds = [e["kind"] for e in self.events()]
        check("supabase.upload" not in kinds and "ig.create_container" not in kinds and "ig.publish" not in kinds, "rejected reel never uploaded/published")
        check(not [e for e in self.events("tg.sendMessage") if "Posted to Instagram" in e["text"]], "no success message after reject")
        check(not self.lock_exists(), "lock released after reject")
        check((OUT_DIR / f"{req_id}.mp4").is_file(), "rendered MP4 stays local for rejected reel")
        check_eq(db_static_data().get("global", {}).get("lastUpdateId"), upd["update_id"], "lastUpdateId after reject")
        result["notes"] = {"executionId": rows[0]["id"]}

    def sc_timeout(self, result, prev_max):
        self.reset(render_polls_before_done=0)
        sd_before = db_static_data().get("global", {}).get("lastUpdateId")
        topic = "टाइमआउट टेस्ट — कोई मंज़ूरी नहीं"
        s, _ = submit_form(topic, "Facts", "7", "Male — Madhur")
        check_eq(s, 200, "form POST")
        preview = self.wait_kind("tg.sendVideo", 60, "Telegram preview")
        req_id = self.preview_request_id(preview)
        make = self.events("purffle.make")[0]["body"]
        check_eq(make["duration"], 15, "duration 7 clamped to 15")
        edit = self.wait_event(lambda e: e["kind"] == "tg.editMessageCaption" and "timed out" in e.get("caption", ""), 55, "timeout caption edit")
        elapsed = edit["ts"] - preview["ts"]
        check(elapsed >= 9.0, f"timeout fired too early ({elapsed:.1f}s after preview)")
        check(elapsed <= 45.0, f"timeout fired too late ({elapsed:.1f}s after preview)")
        check_eq(edit["caption"], f"⌛ Approval timed out — nothing was posted.\n\n{fixture_expected()['title']}", "timeout caption")
        check_eq(edit["message_id"], preview["message_id"], "timeout edits the preview message")
        check_eq(edit["chat_id"], TG_CHAT, "timeout edit chat id")
        check_eq(edit["reply_markup"], {"inline_keyboard": []}, "keyboard removed on timeout")
        self.wait_db(prev_max, 1, 15, statuses=("success",))
        kinds = [e["kind"] for e in self.events()]
        for forbidden in ("supabase.upload", "ig.create_container", "ig.publish", "tg.answerCallbackQuery", "tg.sendVideo_fail"):
            check(forbidden not in kinds, f"{forbidden} must not happen on timeout")
        check(not [e for e in self.events("tg.sendMessage")], "no chat message on timeout, only the caption edit")
        check(not self.lock_exists(), "lock released after timeout")
        gus = self.events("tg.getUpdates")
        check(len(gus) >= 3 and all(g["empty"] for g in gus), "getUpdates polled empty while waiting")
        sd = db_static_data()
        check_eq(sd.get("global", {}).get("lastUpdateId"), sd_before, "lastUpdateId unchanged after timeout with no updates")
        result["notes"] = {"timeout_after_s": round(elapsed, 1), "getUpdates_calls": len(gus)}

    def _expect_handled_failure(self, prev_max: int, topic: str, must_contain: list[str], timeout: float = 45):
        msg = self.wait_sent("Reel failed", timeout)
        text = msg["text"]
        check(text.startswith("❌ Reel failed\nRequest: reel-"), f"failure text prefix: {text!r}")
        check(topic in text, f"failure text mentions topic: {text!r}")
        for needle in must_contain:
            check(needle in text, f"failure text should contain {needle!r}: {text!r}")
        rows = self.wait_db(prev_max, 1, 15, statuses=("success",))
        check(not self.lock_exists(), "lock released after failure")
        return text, rows

    def sc_render_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, render_fail=True)
        topic = "रेंडर फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Gemini is temporarily busy (503)", "resubmit"])
        check(text.count(topic) == 1 and "mock render failed" not in text, "no duplicate topic or raw logs")
        kinds = [e["kind"] for e in self.events()]
        check("purffle.file.short" not in kinds, "no finalize download on render failure")
        check("tg.sendVideo" not in kinds and "supabase.upload" not in kinds and "ig.create_container" not in kinds, "nothing sent/published")
        result["notes"] = {"failure_message": text}

    def sc_make_fail(self, result, prev_max):
        self.reset(make_fail=True)
        topic = "मेक 500 टेस्ट"
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Reel failed"], timeout=25)
        kinds = [e["kind"] for e in self.events()]
        check("purffle.make" in kinds and "purffle.job" not in kinds, "render never polled after /api/make 500")
        check("tg.sendVideo" not in kinds, "no preview")
        result["notes"] = {"failure_message": text}

    def sc_finalize_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, short_file="garbage")
        topic = "फाइनलाइज़ फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Finalize failed"], timeout=45)
        kinds = [e["kind"] for e in self.events()]
        check("purffle.file.short" in kinds, "downloaded garbage render")
        check("tg.sendVideo" not in kinds and "supabase.upload" not in kinds, "no preview/upload on finalize failure")
        result["notes"] = {"failure_message": text}

    def sc_qc_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, short_file="tiny")
        topic = "क्यूसी फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Final video QC failed", "duration="], timeout=45)
        kinds = [e["kind"] for e in self.events()]
        check("tg.sendVideo" not in kinds and "supabase.upload" not in kinds, "no preview/upload on QC failure")
        # the qc json exists and says ok=false
        qcs = sorted(OUT_DIR.glob("reel-*.qc.json"), key=lambda p: p.stat().st_mtime)
        qc = json.loads(qcs[-1].read_text(encoding="utf-8"))
        check_eq(qc["ok"], False, "QC file says ok=false")
        check("duration=" in qc["failures"], f"QC failure mentions duration: {qc['failures']}")
        result["notes"] = {"failure_message": text, "qc_failures": qc["failures"]}

    def sc_render_timeout(self, result, prev_max):
        self.reset(render_stuck=True)
        topic = "रेंडर टाइमआउट टेस्ट"
        t0 = time.time()
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Render timed out after"], timeout=50)
        took = time.time() - t0
        check(6 <= took <= 25, f"render timeout should fire after ~7s, took {took:.1f}s")
        jobs = self.events("purffle.job")
        check(len(jobs) >= 3 and all(j["status"] == "running" for j in jobs), f"stuck job polled running {len(jobs)} times")
        check("tg.sendVideo" not in [e["kind"] for e in self.events()], "no preview")
        result["notes"] = {"failure_message": text, "after_s": round(took, 1)}

    def sc_sendvideo_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, sendvideo_fail=True)
        topic = "प्रीव्यू फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        text, _ = self._expect_handled_failure(prev_max, topic, ["Reel failed"], timeout=45)
        check("tg.getUpdates" not in [e["kind"] for e in self.events()], "approval loop not entered when preview send fails")
        check("supabase.upload" not in [e["kind"] for e in self.events()], "nothing uploaded")
        result["notes"] = {"failure_message": text}

    def sc_getupdates_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, getupdates_fail=True)
        topic = "गेटअपडेट्स 409 टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        msg = self.wait_sent("Reel failed", 20)
        dt = msg["ts"] - preview["ts"]
        check(dt < 12, f"getUpdates failure should fail fast, took {dt:.1f}s after preview")
        text = msg["text"]
        check("Telegram getUpdates failed (409)" in text, f"failure text should mention getUpdates 409: {text!r}")
        check("webhook" in text.lower(), "failure text advises about webhook conflict")
        self.wait_db(prev_max, 1, 15, statuses=("success",))
        check(not self.lock_exists(), "lock released")
        check(not self.events("supabase.upload") and not self.events("ig.create_container"), "nothing uploaded/published")
        result["notes"] = {"failure_message": text, "after_preview_s": round(dt, 1)}

    def sc_supabase_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, supabase_fail=True, ig_polls_before_done=0)
        topic = "सुपाबेस फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        req_id = self.preview_request_id(preview)
        self.callback(req_id, "approve", messageId=preview["message_id"])
        text, _ = self._expect_handled_failure(prev_max, topic, ["Reel failed"], timeout=30)
        ups = self.events("supabase.upload")
        check_eq(len(ups), 1, "one upload attempt")
        check(ups[0]["status"] == 400, "mock rejected upload with 400")
        check("ig.create_container" not in [e["kind"] for e in self.events()], "IG container not created when upload fails")
        check(self.events("tg.answerCallbackQuery") and self.events("tg.editMessageCaption"), "callback still answered/edited")
        result["notes"] = {"failure_message": text}

    def sc_ig_create_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, ig_create_fail=True, ig_polls_before_done=0)
        topic = "आईजी कंटेनर फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        req_id = self.preview_request_id(preview)
        self.callback(req_id, "approve", messageId=preview["message_id"])
        text, _ = self._expect_handled_failure(prev_max, topic, ["Mock: video rejected by Instagram"], timeout=30)
        kinds = [e["kind"] for e in self.events()]
        check("supabase.upload" in kinds and "supabase.public_get" not in kinds, "upload happened")
        check("ig.check_container" not in kinds and "ig.publish" not in kinds, "no poll/publish after container failure")
        result["notes"] = {"failure_message": text}

    def sc_ig_status_error(self, result, prev_max):
        self.reset(render_polls_before_done=0, ig_status_error=True, ig_polls_before_done=0)
        topic = "आईजी प्रोसेसिंग ERROR टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        req_id = self.preview_request_id(preview)
        self.callback(req_id, "approve", messageId=preview["message_id"])
        text, _ = self._expect_handled_failure(prev_max, topic, ["Instagram could not process the video (ERROR"], timeout=40)
        kinds = [e["kind"] for e in self.events()]
        check("ig.check_container" in kinds and "ig.publish" not in kinds, "ERROR stops before publish")
        result["notes"] = {"failure_message": text}

    def sc_ig_publish_fail(self, result, prev_max):
        self.reset(render_polls_before_done=0, ig_publish_fail=True, ig_polls_before_done=0)
        topic = "आईजी पब्लिश फेल टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        req_id = self.preview_request_id(preview)
        self.callback(req_id, "approve", messageId=preview["message_id"])
        text, _ = self._expect_handled_failure(prev_max, topic, ["Mock: publish failed"], timeout=40)
        kinds = [e["kind"] for e in self.events()]
        check("ig.publish" in kinds and "ig.permalink" not in kinds, "permalink not fetched when publish fails")
        check(not [e for e in self.events("tg.sendMessage") if "Posted to Instagram" in e["text"]], "no success message")
        result["notes"] = {"failure_message": text}

    def sc_metadata_missing(self, result, prev_max):
        self.reset(render_polls_before_done=0, metadata_mode="missing", ig_polls_before_done=0)
        topic = "मेटाडाटा मिसिंग टेस्ट"
        submit_form(topic, "Facts", "20")
        preview = self.wait_kind("tg.sendVideo", 45, "Telegram preview")
        req_id = self.preview_request_id(preview)
        title = fixture_expected()["title"]
        fallback_caption = f"{title}\n\n#Reels #Facts"
        check(preview["caption"].startswith(f"🎬 {title}\n\n{fallback_caption}"), f"fallback caption expected, got: {preview['caption']!r}")
        upd = self.callback(req_id, "approve", messageId=preview["message_id"])
        self.wait_sent("Posted to Instagram", 60)
        ic = self.events("ig.create_container")[0]
        check_eq(ic["fields"].get("caption"), fallback_caption, "IG caption fallback when metadata missing")
        self.wait_db(prev_max, 1, 15, statuses=("success",))
        check(not self.lock_exists(), "lock released")
        result["notes"] = {"ig_caption": fallback_caption}

    def sc_queue(self, result, prev_max):
        self.reset(render_polls_before_done=1, ig_polls_before_done=0)
        topic_a = "क्यू टेस्ट A — अंतरिक्ष की सैर"
        topic_b = "क्यू टेस्ट B — समुद्र की गहराइयाँ"
        submit_form(topic_a, "Facts", "20")
        prev_a = self.wait_kind("tg.sendVideo", 75, "preview A")
        rid_a = self.preview_request_id(prev_a)
        # second request arrives while A waits for approval
        submit_form(topic_b, "Facts", "20")
        queued = self.wait_event(lambda e: e["kind"] == "tg.sendMessage" and "⏳" in e.get("text", "") and topic_b in e.get("text", ""), 20, "B queued notice")
        check_eq(queued["text"], f"⏳ One reel is already in progress.\nYour request is queued and will start automatically.\n\nTopic: {topic_b}", "queued notice text")
        # B must not start anything while A holds the lock
        self.wait_kind("tg.getUpdates", 5)
        check_eq(len(self.events("purffle.doctor")), 1, "B must not run preflight while A is active")
        check_eq(len(self.events("purffle.make")), 1, "B must not start a render while A is active")
        check_eq(len(self.events("tg.sendVideo")), 1, "B has no preview while A is active")
        # while A waits, only A's getUpdates poller is active and it has nothing to deliver yet
        check(all(g["returned"] == [] for g in self.events("tg.getUpdates")), "single approval poller while A active, no updates yet")
        check(all(g["seq"] > prev_a["seq"] for g in self.events("tg.getUpdates")), "getUpdates polls belong to A's approval loop")

        # approve A → publishes → releases lock
        upd_a = self.callback(rid_a, "approve", messageId=prev_a["message_id"])
        succ_a = self.wait_sent("Posted to Instagram", 60)
        check(rid_a in succ_a["text"], "A success message")
        # B starts after A's success message
        started = self.wait_event(lambda e: e["kind"] == "tg.sendMessage" and "▶️" in e.get("text", "") and topic_b in e.get("text", ""), 25, "B started notice")
        check_eq(started["text"], f"▶️ A slot opened — starting your queued reel now.\n\nTopic: {topic_b}", "started notice text")
        check(started["ts"] > succ_a["ts"], "B only starts after A published (serialised)")
        self.wait_kind("purffle.make", 10, after_seq=started["seq"])
        docs = self.events("purffle.doctor")
        makes = self.events("purffle.make")
        check_eq(len(docs), 2, "B now runs preflight")
        check_eq(len(makes), 2, "B now starts render")
        check_eq(makes[1]["body"]["topic"], topic_b, "second render is B")
        check(docs[1]["ts"] > succ_a["ts"], "B preflight after A success")

        prev_b = self.wait_event(lambda e: e["kind"] == "tg.sendVideo" and e["seq"] > prev_a["seq"], 60, "preview B")
        rid_b = self.preview_request_id(prev_b)
        check(rid_b != rid_a, "B has its own request id")
        upd_b = self.callback(rid_b, "approve", messageId=prev_b["message_id"])
        succ_b = self.wait_event(lambda e: e["kind"] == "tg.sendMessage" and "Posted to Instagram" in e.get("text", "") and rid_b in e.get("text", ""), 60, "B success message")
        check(rid_a not in succ_b["text"], "B success message references B")
        rows = self.wait_db(prev_max, 2, 20, statuses=("success",))
        check(not self.lock_exists(), "lock released after both reels")

        # both uploaded + published, in order A then B
        ups = self.events("supabase.upload")
        check_eq([u["path"] for u in ups], [f"reels/{rid_a}.mp4", f"reels/{rid_b}.mp4"], "Supabase uploads in order A, B")
        pubs = self.events("ig.publish")
        check_eq(len(pubs), 2, "two IG publishes")
        check_eq([p["media_id"] for p in pubs], ["1790000000000001", "1790000000000002"], "media ids A, B")
        check(succ_a["seq"] < started["seq"] < ups[1]["seq"] < pubs[1]["seq"] < succ_b["seq"], "serialised event order A → B")
        # ── getUpdates hygiene across the two serialised approval loops ──
        # Within one approval loop offsets advance past everything returned (no repeats).
        # B's execution snapshot was taken while A was still waiting, so B's FIRST poll may
        # legitimately re-fetch A's (and earlier scenarios') old updates once; they are ignored.
        gus = self.events("tg.getUpdates")
        a_gus = [g for g in gus if g["seq"] < started["seq"]]
        b_gus = [g for g in gus if g["seq"] > prev_b["seq"]]
        check(len(a_gus) >= 2 and b_gus and b_gus[0]["offset"] == upd_a["update_id"] + 1, "queued poller resumes after A's update")
        for label, group in (("A", a_gus), ("B", b_gus)):
            seen_local: list[int] = []
            prev_expected_local = None
            for g in group:
                for uid in g["returned"]:
                    check(uid not in seen_local, f"{label}: update {uid} delivered twice within one approval loop")
                    seen_local.append(uid)
                if prev_expected_local is not None:
                    check_eq(g["offset"], prev_expected_local, f"{label}: next offset follows previous returned max")
                prev_expected_local = (max(g["returned"]) + 1) if g["returned"] else g["offset"]
        a_returned = [uid for g in a_gus for uid in g["returned"]]
        b_returned = [uid for g in b_gus for uid in g["returned"]]
        check_eq(a_returned, [upd_a["update_id"]], "A's poller received exactly A's approval update")
        check_eq(b_returned.count(upd_b["update_id"]), 1, "B's approval update delivered to B exactly once")
        for uid in set(b_returned):
            if uid <= upd_a["update_id"]:
                check(b_returned.count(uid) <= 2, f"old update {uid} re-fetched at most once by B's stale snapshot")
                check(uid in a_returned or uid < a_gus[0]["offset"], f"B's stale first poll only re-fetched old updates (uid {uid})")
        check_eq(db_static_data().get("global", {}).get("lastUpdateId"), upd_b["update_id"], "static data after both reels")
        # queued notice is sent exactly once for B
        check_eq(len([e for e in self.events("tg.sendMessage") if "⏳" in e["text"]]), 1, "queued notice sent once")
        result["notes"] = {"A": rid_a, "B": rid_b, "executionIds": [r["id"] for r in rows]}

    def sc_error_workflow(self, result, prev_max):
        self.reset()
        # >600 chars makes Prepare Request throw an unhandled error → error workflow 02
        submit_form("x" * 601, "Facts", "20")
        alert = self.wait_sent("n8n workflow error", 25)
        text = alert["text"]
        check(text.startswith("🚨 n8n workflow error\n"), f"alert text prefix: {text!r}")
        check("Reel Factory — Hindi Reel to Instagram" in text, f"alert names the workflow: {text!r}")
        check("Node: Prepare Request" in text, f"alert names the failing node: {text!r}")
        check("Topic is too long" in text, f"alert carries the error message: {text!r}")
        check_eq(alert["chat_id"], TG_CHAT, "alert chat id")
        rows = self.wait_db(prev_max, 1, 15, statuses=("error",))
        check_eq(rows[0]["status"], "error", "main execution recorded as error")
        kinds = [e["kind"] for e in self.events()]
        check("purffle.make" not in kinds and "tg.sendVideo" not in kinds, "nothing else ran")
        check(not self.lock_exists(), "no lock left behind")
        result["notes"] = {"alert": text, "executionId": rows[0]["id"]}

    # ── run ────────────────────────────────────────────────────────────────
    def run(self, selected: list[str] | None):
        all_scenarios = [
            ("fail_llm", self.sc_fail_llm),
            ("approve", self.sc_approve),
            ("reject", self.sc_reject),
            ("timeout", self.sc_timeout),
            ("render_fail", self.sc_render_fail),
            ("make_fail", self.sc_make_fail),
            ("finalize_fail", self.sc_finalize_fail),
            ("qc_fail", self.sc_qc_fail),
            ("render_timeout", self.sc_render_timeout),
            ("sendvideo_fail", self.sc_sendvideo_fail),
            ("getupdates_fail", self.sc_getupdates_fail),
            ("supabase_fail", self.sc_supabase_fail),
            ("ig_create_fail", self.sc_ig_create_fail),
            ("ig_status_error", self.sc_ig_status_error),
            ("ig_publish_fail", self.sc_ig_publish_fail),
            ("metadata_missing", self.sc_metadata_missing),
            ("queue", self.sc_queue),
            ("error_workflow", self.sc_error_workflow),
        ]
        if selected:
            chosen = [s for s in all_scenarios if any(sel in s[0] for sel in selected)]
            if not chosen:
                raise SystemExit(f"no scenarios match {selected}")
            all_scenarios = chosen
        if self.recreate_docker:
            self.start_docker_mock()
        self.start_mock()
        for name, fn in all_scenarios:
            # wait for any lock left by a previous crashed test so scenarios start clean
            if LOCK_DIR.exists():
                owner = self.lock_owner()
                print(f"[e2e] WARNING: lock still present before {name}: {owner}", flush=True)
                raise RuntimeError("Previous mock run still owns the test lock")
            try:
                self.scenario(name, fn)
            except CheckFailed:
                pass
        # report
        total = len(self.results)
        passed = sum(1 for r in self.results if r["status"] == PASS)
        report = {
            "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "total": total, "passed": passed, "failed": total - passed,
            "results": self.results,
        }
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("\n[e2e] ══════════ SUMMARY ══════════", flush=True)
        for r in self.results:
            line = f"[e2e] {r['status']}  {r['name']:<20} {r['seconds']:>5}s"
            if r["error"]:
                line += f"  {r['error']}"
            print(line, flush=True)
        print(f"[e2e] {passed}/{total} scenarios passed; report: {REPORT_PATH.relative_to(ROOT)}", flush=True)
        return passed == total


def main():
    ap = argparse.ArgumentParser(description="Reel Factory mock end-to-end test suite")
    ap.add_argument("scenarios", nargs="*", help="only run scenarios whose name contains one of these substrings")
    ap.add_argument("--no-docker", action="store_true", help="do not recreate n8n; assume it already runs with docker-compose.mock.yml")
    ap.add_argument("--restore", action="store_true", help="stop the isolated test container after tests")
    ap.add_argument("--verbose", action="store_true", help="verbose mock event logging + tracebacks")
    args = ap.parse_args()
    e2e = E2E(recreate_docker=not args.no_docker, verbose_mock=args.verbose)
    ok = False
    try:
        ok = e2e.run(args.scenarios or None)
    finally:
        e2e.shutdown()
        if args.restore:
            e2e.restore_docker()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
