#!/usr/bin/env python3
"""Local setup and maintenance. Uses only Python's standard library."""
import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
LOCK = ROOT / "data/state/reel.lock"
FORM = "http://127.0.0.1:5678/form/reel-factory"


def config():
    if not ENV.exists():
        raise SystemExit("Run python3 scripts/manage.py init first.")
    return {k.strip(): v.strip().strip("'\"") for line in ENV.read_text().splitlines()
            if "=" in line and not line.lstrip().startswith("#")
            for k, v in [line.split("=", 1)]}


def init():
    if not ENV.exists():
        text = (ROOT / ".env.example").read_text().replace("replace-with-random-token", secrets.token_hex(24))
        with ENV.open("x") as f:
            f.write(text)
    ENV.chmod(0o600)
    for folder in ["state", "out", "work", "purffle/media"]:
        (ROOT / "data" / folder).mkdir(parents=True, exist_ok=True)
    print("Local folders and .env ready. Fill in your credentials in .env.")


def api(url, headers=None, payload=None):
    headers = dict(headers or {})
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, headers=headers, data=json.dumps(payload).encode() if payload is not None else None)
    try:
        with urlopen(request, timeout=25) as res:
            return json.load(res)
    except HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} from {request.host}") from None
    except (URLError, ValueError, TimeoutError):
        raise RuntimeError(f"Cannot read response from {request.host}") from None


def storage(cfg, create=False):
    url = cfg.get("SUPABASE_URL", "").rstrip("/")
    bucket = cfg.get("SUPABASE_BUCKET") or "reels"
    key = cfg.get("SUPABASE_SERVICE_KEY")
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", url) or not key:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_SERVICE_KEY in .env")
    if not re.fullmatch(r"[\w-]+", bucket):
        raise RuntimeError("Use a simple bucket name, e.g. reels")
    headers = {"Authorization": "Bearer " + key, "apikey": key}
    endpoint = url + "/storage/v1/bucket"
    existing = next((b for b in api(endpoint, headers) if b.get("id") == bucket), None)
    if existing:
        if not existing.get("public"):
            raise RuntimeError("Bucket is private. Choose a new dedicated SUPABASE_BUCKET.")
    elif create:
        api(endpoint, headers, {"id": bucket, "name": bucket, "public": True,
                                "allowed_mime_types": ["video/mp4"]})
    else:
        raise RuntimeError("Run python3 scripts/manage.py bucket")
    print("OK   Public Supabase bucket:", bucket)


def idle():
    if LOCK.exists():
        raise RuntimeError("A reel is in progress. Wait for it to finish before restarting n8n.")


def refresh(cfg):
    idle()
    token = cfg.get("IG_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("Set IG_ACCESS_TOKEN first")
    if cfg.get("IG_GRAPH_HOST", "graph.instagram.com") != "graph.instagram.com" or token.startswith("EAA"):
        raise RuntimeError("Renew this Facebook Login token in Meta, update IG_ACCESS_TOKEN and run docker compose up -d.")
    result = api("https://graph.instagram.com/refresh_access_token?" +
                 urlencode({"grant_type": "ig_refresh_token", "access_token": token}))
    new = result.get("access_token", "")
    if not re.fullmatch(r"[\w.~-]+", new):
        raise RuntimeError("Instagram returned no usable access token")
    text, n = re.subn(r"(?m)^IG_ACCESS_TOKEN=.*$", "IG_ACCESS_TOKEN=" + new, ENV.read_text())
    if n != 1:
        raise RuntimeError("Expected exactly one IG_ACCESS_TOKEN entry in .env")
    with tempfile.NamedTemporaryFile("w", dir=ROOT, delete=False) as f:
        f.write(text)
    os.replace(f.name, ENV)
    print("Token updated. Reloading n8n.")
    subprocess.run(["docker", "compose", "up", "-d", "--no-deps", "n8n"], cwd=ROOT, check=True)


def telegram(cfg, chat=False):
    token = cfg.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in .env")
    base = "https://api.telegram.org/bot" + token + "/"
    if api(base + "getWebhookInfo")["result"].get("url"):
        raise RuntimeError("Use a dedicated Telegram bot with no webhook")
    if chat:
        idle()
        updates = api(base + "getUpdates", payload={"allowed_updates": ["message"]})["result"]
        ids = {u.get("message", {}).get("chat", {}).get("id") for u in updates}
        print("Private chat IDs:", [i for i in ids if i and i > 0] or "Send /start to the bot and rerun.")
    else:
        chat_id = cfg.get("TELEGRAM_CHAT_ID", "")
        if not chat_id.isdigit() or str(api(base + "getChat?" + urlencode({"chat_id": chat_id}))["result"]["id"]) != chat_id:
            raise RuntimeError("Check private TELEGRAM_CHAT_ID")
        print("OK   Telegram chat accessible, no webhook")


def instagram(cfg):
    uid, token = cfg.get("IG_USER_ID", ""), cfg.get("IG_ACCESS_TOKEN")
    if not uid.isdigit() or not token:
        raise RuntimeError("Set IG_USER_ID and IG_ACCESS_TOKEN")
    host = cfg.get("IG_GRAPH_HOST") or "graph.instagram.com"
    if host not in {"graph.instagram.com", "graph.facebook.com"}:
        raise RuntimeError("Use graph.instagram.com or graph.facebook.com for IG_GRAPH_HOST")
    if token.startswith("EAA") and host != "graph.facebook.com":
        raise RuntimeError("Facebook Login token detected. Set IG_GRAPH_HOST=graph.facebook.com")
    base = f"https://{host}/" + (cfg.get("IG_GRAPH_VERSION") or "v27.0")
    headers = {"Authorization": "Bearer " + token}
    if host == "graph.facebook.com":
        account = api(f"{base}/{uid}?fields=id,username", headers)
        if str(account.get("id")) != uid:
            raise RuntimeError("Check the connected Instagram account ID")
        api(f"{base}/{uid}/content_publishing_limit?fields=config,quota_usage", headers)
    else:
        account = api(base + "/me?fields=user_id,username", headers)
        if str(account.get("user_id")) != uid:
            raise RuntimeError("IG_USER_ID differs from token owner's user_id")
    print("OK   Instagram account: @" + account["username"])


def local():
    with urlopen(FORM, timeout=8) as res:
        if "Reel Factory" not in res.read().decode():
            raise RuntimeError("Form is not registered")
    print("OK   " + FORM)
    checks = api("http://127.0.0.1:8765/api/doctor")
    bad = [c["label"] for c in checks if c.get("ok") is False
           and re.match(r"^(Python|ffmpeg|libass|LLM|Voice|edge-tts|Footage)\b", c["label"])]
    if bad:
        raise RuntimeError("Renderer needs configuration: " + ", ".join(bad))
    print("OK   Renderer preflight")


def doctor(cfg):
    failures = 0
    for test in (local, lambda: telegram(cfg), lambda: storage(cfg), lambda: instagram(cfg)):
        try:
            test()
        except (RuntimeError, OSError, KeyError) as e:
            print("FAIL", e)
            failures += 1
    if failures:
        raise SystemExit(1)
    print("Ready for a live approval test. No post was made.")


def unlock():
    if not LOCK.exists():
        print("No lock present.")
        return
    if time.time() - LOCK.stat().st_mtime < 900:
        raise RuntimeError("Recent heartbeat: refusing to remove an active lock")
    if subprocess.check_output(["docker", "compose", "ps", "-q", "--status", "running", "n8n"], cwd=ROOT).strip():
        raise RuntimeError("Stop n8n first: docker compose stop n8n")
    (LOCK / "owner.json").unlink(missing_ok=True)
    LOCK.rmdir()
    print("Removed stale lock.")


if __name__ == "__main__":
    actions = {"init": init, "doctor": lambda: doctor(config()), "chat": lambda: telegram(config(), True),
               "bucket": lambda: storage(config(), True), "refresh": lambda: refresh(config()), "unlock": unlock}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    try:
        actions[parser.parse_args().action]()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
