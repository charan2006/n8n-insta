#!/usr/bin/env python3
"""Builds workflows/01-reel-factory.json and workflows/02-error-alerts.json.

The two JSON files are the source of truth imported into n8n; this script only
exists so the node graph + embedded JS can be edited/reviewed comfortably.
Run:  python3 scripts/build-workflow.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_MAIN = ROOT / "workflows" / "01-reel-factory.json"
OUT_ERR = ROOT / "workflows" / "02-error-alerts.json"

MAIN_WF_ID = "rfMainWf00000001"
ERROR_WF_ID = "rfErrorWf0000001"

NODES = []
LINKS = {}  # src name -> list of output ports; each port = list of target names


# ─────────────────────────────────────────────────────────────────────────────
# Helpers for building the node graph
# ─────────────────────────────────────────────────────────────────────────────
def add(node):
    NODES.append(node)
    return node["name"]


def link(src, *ports):
    """ports: for each output index, None, a target name, or a list of names."""
    LINKS.setdefault(src, [])
    while len(LINKS[src]) < len(ports):
        LINKS[src].append([])
    for i, p in enumerate(ports):
        if p is None:
            continue
        if isinstance(p, str):
            p = [p]
        for t in p:
            if t:
                LINKS[src][i].append({"node": t, "type": "main", "index": 0})


def code(name, nid, pos, js, on_error=None):
    n = {
        "parameters": {
            "mode": "runOnceForAllItems",
            "language": "javaScript",
            "jsCode": js.strip() + "\n",
        },
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": pos,
    }
    if on_error:
        n["onError"] = on_error
    return add(n)


def switch(name, nid, pos, outputs, expr):
    return add({
        "parameters": {
            "mode": "expression",
            "numberOutputs": outputs,
            "output": expr,
            "options": {},
        },
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.switch",
        "typeVersion": 3.3,
        "position": pos,
    })


def wait(name, nid, pos, amount, unit="seconds"):
    return add({
        "parameters": {"resume": "timeInterval", "amount": "={{ Number($env.REEL_POLL_SECONDS) || " + str(amount) + " }}", "unit": unit},
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.wait",
        "typeVersion": 1.2,
        "position": pos,
        "webhookId": f"{nid}-wait",
    })


def noop(name, nid, pos):
    return add({
        "parameters": {},
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.noOp",
        "typeVersion": 1,
        "position": pos,
    })


def http(name, nid, pos, method, url, *, headers=None, query=None, body=None,
         body_kind=None, timeout=30000, on_error=None, never_error=False,
         binary_field="data"):
    params = {"method": method, "url": url, "options": {"timeout": timeout}}
    if headers:
        params["sendHeaders"] = True
        params["headerParameters"] = {
            "parameters": [{"name": k, "value": v} for k, v in headers.items()]
        }
    if query:
        params["sendQuery"] = True
        params["queryParameters"] = {
            "parameters": [{"name": k, "value": v} for k, v in query.items()]
        }
    if body_kind == "json":
        params["sendBody"] = True
        params["contentType"] = "json"
        params["specifyBody"] = "json"
        params["jsonBody"] = body
    elif body_kind == "form":
        params["sendBody"] = True
        params["contentType"] = "form-urlencoded"
        params["specifyBody"] = "keypair"
        params["bodyParameters"] = {
            "parameters": [{"name": k, "value": v} for k, v in body.items()]
        }
    elif body_kind == "multipart":
        params["sendBody"] = True
        params["contentType"] = "multipart-form-data"
        params["bodyParameters"] = {"parameters": body}
    elif body_kind == "binary":
        params["sendBody"] = True
        params["contentType"] = "binaryData"
        params["inputDataFieldName"] = binary_field
    if never_error:
        params["options"]["response"] = {"response": {"neverError": True}}
    n = {
        "parameters": params,
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.5,
        "position": pos,
    }
    if on_error:
        n["onError"] = on_error
    return add(n)


def sticky(name, nid, pos, content, width=720, height=340, color=4):
    return add({
        "parameters": {"content": content, "height": height, "width": width, "color": color},
        "id": nid,
        "name": name,
        "type": "n8n-nodes-base.stickyNote",
        "typeVersion": 1,
        "position": pos,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Reusable JS fragments
# ─────────────────────────────────────────────────────────────────────────────
HEARTBEAT = r"""
function touchLock() {
  try {
    const dir = '/files/state/reel.lock';
    const owner = JSON.parse(fs.readFileSync(dir + '/owner.json', 'utf8'));
    if (owner.requestId !== req.requestId) throw new Error('Owner changed');
    const t = new Date();
    fs.utimesSync(dir, t, t);
  } catch (e) { throw new Error('Reel lock lost; stopping this execution'); }
}
touchLock();
"""

RELEASE_LOCK = r"""
function releaseLock(req) {
  try {
    const dir = '/files/state/reel.lock';
    const owner = JSON.parse(fs.readFileSync(dir + '/owner.json', 'utf8'));
    if (owner && req && owner.requestId === req.requestId) {
      fs.rmSync(dir, { recursive: true, force: true });
      return true;
    }
  } catch (e) { /* lock already gone or held by someone else */ }
  return false;
}
"""

FLATTEN_ERROR = r"""
function redact(text) {
  for (const key of ['TELEGRAM_BOT_TOKEN','SUPABASE_SERVICE_KEY','IG_ACCESS_TOKEN','STUDIO_TOKEN','GEMINI_API_KEY','PEXELS_API_KEY','PIXABAY_API_KEY']) {
    const secret = $env[key];
    if (secret) text = text.split(secret).join('[redacted]');
  }
  return text;
}
function flatten(v, depth = 0) {
  if (v == null || depth > 4) return '';
  if (typeof v === 'string') return v;
  if (typeof v === 'number' || typeof v === 'boolean') return String(v);
  if (Array.isArray(v)) return v.map((x) => flatten(x, depth + 1)).filter(Boolean).join('; ');
  if (typeof v === 'object') {
    const parts = [];
    for (const k of ['error_user_msg', 'error_user_title', 'description', 'message', 'rawErrorMessage', 'errorMessage', 'error', 'reason', 'details', 'response']) {
      if (v[k] != null) {
        const s = flatten(v[k], depth + 1);
        if (s) parts.push(s);
      }
    }
    if (!parts.length) {
      try { return JSON.stringify(v); } catch (e) { return String(v); }
    }
    return [...new Set(parts)].join(' | ');
  }
  return String(v);
}
"""

# ─────────────────────────────────────────────────────────────────────────────
# Expressions shared by HTTP nodes
# ─────────────────────────────────────────────────────────────────────────────
STUDIO_HDR = {"X-Studio-Token": "={{ $env.STUDIO_TOKEN }}"}
IG_HDR = {"Authorization": "={{ 'Bearer ' + $env.IG_ACCESS_TOKEN }}"}
TG_BOT = "={{ $env.TELEGRAM_API_BASE }}/bot{{ $env.TELEGRAM_BOT_TOKEN }}"
TG_SEND_MSG = f"{TG_BOT}/sendMessage"

# ═════════════════════════════════════════════════════════════════════════════
# 1. Trigger + validation + single-reel lock/queue
# ═════════════════════════════════════════════════════════════════════════════
add({
    "parameters": {
        "options": {
            "path": "reel-factory",
            "buttonLabel": "Create Reel 🎬",
            "appendAttribution": False,
        },
        "formTitle": "Reel Factory — New Reel",
        "formDescription": (
            "Enter a topic in English or Hindi. Your animated Reel will have Hindi narration and English captions. "
            "Review the video and English Instagram post in Telegram before publishing."
        ),
        "formFields": {
            "values": [
                {
                    "fieldLabel": "Topic",
                    "fieldName": "topic",
                    "fieldType": "textarea",
                    "placeholder": "e.g. Why does heat shorten a phone battery's life?",
                    "requiredField": True,
                },
                {
                    "fieldLabel": "Style",
                    "fieldName": "style",
                    "fieldType": "dropdown",
                    "fieldOptions": {
                        "values": [
                            {"option": "Facts"},
                            {"option": "Story"},
                            {"option": "Listicle"},
                            {"option": "Myth vs Fact"},
                            {"option": "Quiz"},
                            {"option": "Explainer"},
                            {"option": "Motivational"},
                        ]
                    },
                    "defaultValue": "Facts",
                    "requiredField": True,
                },
                {
                    "fieldLabel": "Duration (seconds)",
                    "fieldName": "duration",
                    "fieldType": "number",
                    "defaultValue": "30",
                    "placeholder": "15–60",
                    "requiredField": True,
                },
                {
                    "fieldLabel": "Voice",
                    "fieldName": "voice",
                    "fieldType": "dropdown",
                    "fieldOptions": {
                        "values": [
                            {"option": "Male — Madhur"},
                            {"option": "Female — Swara"},
                        ]
                    },
                    "defaultValue": "Male — Madhur",
                    "requiredField": True,
                },
            ]
        },
    },
    "id": "rf-form",
    "name": "New Reel Request",
    "type": "n8n-nodes-base.formTrigger",
    "typeVersion": 2.8,
    "position": [0, 0],
    "webhookId": "b1c9a7e4-0f2d-4a6b-9c3e-5d8f1a2b7c40",
})

add({
    "id": "rf-daily-trigger", "name": "Every Day at 8 AM IST",
    "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.4, "position": [-240, 260],
    "parameters": {"rule": {"interval": [{"field": "cronExpression", "expression": "0 0 8 * * *"}]},
                   "misfirePolicy": "coalesce_owner"},
})

code("Daily Tech Topic", "rf-daily-topic", [0, 260], r"""
if (String($env.REEL_DAILY_ENABLED || 'true').toLowerCase() === 'false') return [];
const local = $now.setZone('Asia/Kolkata');
// A delayed trigger after a restart must not create yesterday's reel before 8am.
if (local.hour < 8 || $execution.mode === 'manual') return [];
const topics = [
  'How GPS uses satellite timing to locate your phone without mobile data',
  'What a Wi-Fi router actually does with your data',
  'Why phone cameras combine multiple exposures in night mode',
  'How wireless charging transfers energy between two coils',
  'Why Bluetooth earbuds sometimes lag behind a video',
  'How a touchscreen senses a finger without a physical button',
  'Why your phone saves a smaller copy of each photo in the gallery',
  'How a satellite stays in orbit while it is falling',
  'Why moving a Wi-Fi router out of a cupboard can improve reception',
  'What happens to a file when you sync it to the cloud',
  'How the tiny sensor in your phone knows when to rotate the screen',
  'Why airplane mode can reduce battery drain in a weak signal area',
  'How a phone camera focuses on a nearby object',
  'Why a computer slows down when it overheats',
  'How a speaker turns a changing electrical signal into sound',
  'Why OLED dark mode can reduce power use',
  'What a processor core does and how multiple cores share work',
  'Why video calls can freeze while audio continues',
  'How a smartwatch counts steps using motion sensors',
  'Why your phone clock stays accurate when connected to the internet',
  'How digital zoom differs from optical zoom',
  'Why a fast charger slows down as the battery fills',
  'How a microphone converts sound into an electrical signal',
  'Why 5 GHz Wi-Fi and 5G mobile networks are different',
  'How your browser caches files to speed up a second visit',
  'Why near-field communication only works at very short range',
  'How a fingerprint sensor recognizes ridges on a finger',
  'Why light travels through optical fibre even around gentle bends',
  'How a solar panel turns sunlight into electricity',
  'Why closing every background app does not always save phone battery',
  'How noise cancelling headphones reduce a steady background hum',
  'Why devices use both memory and long term storage',
  'How phone stabilization helps reduce shaky footage',
  'Why internet speed and latency are different',
  'How weather satellites watch clouds move from space',
  'Why a short video can take longer to upload than to watch',
  'What is the difference between a cloud backup and a synced folder'
];
const day = Math.floor(Date.parse(local.toISODate() + 'T00:00:00Z') / 86400000);
const angles = ['Explain the mechanism.', 'Answer a common misconception.', 'Start with an everyday example.'];
const topic = topics[day % topics.length] + '. ' + angles[Math.floor(day / topics.length) % angles.length];
const fs = require('fs');
try {
  fs.writeFileSync('/files/state/daily-' + local.toISODate() + '.json',
    JSON.stringify({topic, executionId: $execution.id}), {flag: 'wx'});
} catch (e) {
  if (e.code === 'EEXIST') return [];
  throw e;
}
return [{json: {topic, style: 'Explainer', duration: Number($env.REEL_DEFAULT_DURATION) || 30,
  voice: String($env.REEL_TTS_VOICE || '').includes('Swara') ? 'Female' : 'Male'}}];
""")

code("Prepare Request", "rf-prepare", [220, 0], r"""
const src = $input.first().json || {};
const topic = String(src.topic || '').trim();
if (!topic) throw new Error('Topic is required');
if (topic.length > 600) throw new Error('Topic is too long (max 600 characters)');

const styleWord = String(src.style || 'facts').trim().toLowerCase().split(/[^a-z]+/)[0];
const styles = new Set(['facts', 'story', 'listicle', 'myth', 'quiz', 'explainer', 'motivational']);
const style = styles.has(styleWord) ? styleWord : 'facts';

let duration = Number(src.duration);
if (!Number.isFinite(duration)) duration = 30;
duration = Math.max(15, Math.min(60, Math.round(duration)));

const voiceRaw = String(src.voice || 'male').trim().toLowerCase();
const voice = voiceRaw.startsWith('female') ? 'hi-IN-SwaraNeural' : 'hi-IN-MadhurNeural';

const token = String($env.TELEGRAM_BOT_TOKEN || '').trim();
const chatId = String($env.TELEGRAM_CHAT_ID || '').trim();
if (!token || !chatId) {
  throw new Error('TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in .env (see SETUP.md)');
}

const now = new Date();
const pad = (n) => String(n).padStart(2, '0');
const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
const rand = Math.floor(Math.random() * 0xffff).toString(16).padStart(4, '0');
const requestId = `reel-${stamp}-${rand}`;

return [{ json: { requestId, topic, style, duration, language: 'hi', voice, chatId, submittedAt: now.toISOString() } }];
""")

# ── End-to-end single-reel lock. n8n's concurrency limit only covers running
#    nodes (a waiting execution releases its slot), so the workflow itself takes
#    an atomic filesystem lock and queues later requests until the reel is done.
code("Acquire Lock", "rf-acquire-lock", [440, 0], r"""
const fs = require('fs');
const req = $('Prepare Request').first().json;
const prev = $input.first().json || {};
const queuedNotified = prev.queuedNotified === true;

const LOCK = '/files/state/reel.lock';
const STALE_MS = 15 * 60 * 1000; // every loop iteration heartbeats the lock (<= ~55 s apart)

fs.mkdirSync('/files/state', { recursive: true });

// Take over a lock left behind by a dead/crashed execution.
let stolen = false;
try {
  const st = fs.statSync(LOCK);
  if (Date.now() - st.mtimeMs > STALE_MS) {
    fs.rmSync(LOCK, { recursive: true, force: true });
    stolen = true;
  }
} catch (e) { /* no lock yet */ }

let acquired = false;
try {
  fs.mkdirSync(LOCK); // atomic: only one execution can win
  acquired = true;
} catch (e) {
  if (e.code !== 'EEXIST') throw e;
}

if (acquired) {
  try {
    fs.writeFileSync(`${LOCK}/owner.json`, JSON.stringify({
      requestId: req.requestId,
      executionId: String($execution.id),
      topic: String(req.topic || '').slice(0, 160),
      acquiredAt: new Date().toISOString(),
      stolen,
    }));
  } catch (e) { fs.rmSync(LOCK, { recursive: true, force: true }); throw e; }
}

return [{ json: { ...req, queuedNotified, lockAcquired: acquired, lockStolen: stolen } }];
""")

switch("Queue Gate", "rf-queue-gate", [660, 0], 4,
       "={{ $json.lockAcquired ? ($json.queuedNotified ? 3 : 0) : ($json.queuedNotified ? 2 : 1) }}")

http("Notify Queued", "rf-notify-queued", [880, 260], "POST",
     TG_SEND_MSG, body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $env.TELEGRAM_CHAT_ID }}",
         "text": r"={{ '⏳ One reel is already in progress.\nYour request is queued and will start automatically.\n\nTopic: ' + $json.topic }}",
     })

code("Mark Queued", "rf-mark-queued", [1100, 260], r"""
const cur = $('Acquire Lock').first().json;
return [{ json: { ...cur, queuedNotified: true } }];
""")

wait("Wait For Lock", "rf-wait-lock", [1320, 260], 5)

http("Notify Started", "rf-notify-started", [880, -260], "POST",
     TG_SEND_MSG, body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $env.TELEGRAM_CHAT_ID }}",
         "text": r"={{ '▶️ A slot opened — starting your queued reel now.\n\nTopic: ' + $json.topic }}",
     })

# ═════════════════════════════════════════════════════════════════════════════
# 2. Preflight (PurffleShorts doctor) → start render
# ═════════════════════════════════════════════════════════════════════════════
http("Preflight", "rf-preflight", [1100, 0], "GET",
     "={{ $env.PURFFLE_URL }}/api/doctor",
     headers=STUDIO_HDR, timeout=60000, on_error="continueRegularOutput")

code("Check Preflight", "rf-check-preflight", [1320, 0], r"""
const req = $('Prepare Request').first().json;
const items = $input.all().map((i) => i.json).filter(Boolean);
const raw0 = items[0] || {};

// /api/doctor returns a JSON array; n8n's HTTP node splits top-level arrays
// into one item per element, so the checks can arrive as several items.
let checks;
if (Array.isArray(raw0)) checks = raw0;
else if (Array.isArray(raw0.checks)) checks = raw0.checks;
else if (raw0.label !== undefined) checks = items;
else checks = [];

const problems = [];
if (!checks.length) {
  const why = raw0.error ? (raw0.error.message || raw0.error.description || JSON.stringify(raw0.error)) : 'no response';
  problems.push(`Renderer not reachable at ${$env.PURFFLE_URL || 'http://purffle:8765'} (/api/doctor: ${String(why).slice(0, 240)})`);
}
const CRITICAL = /^(Python|ffmpeg|libass|LLM|Voice|edge-tts|Footage)\b/i;
for (const c of checks) {
  if (!c || c.ok !== false) continue;
  if (!CRITICAL.test(String(c.label || ''))) continue;
  problems.push(`${c.label}: ${c.detail || 'not ready'}`);
}
const ok = problems.length === 0;
return [{ json: {
  ...req,
  preflightOk: ok,
  preflightError: problems.join('; '),
  preflightChecks: checks.map((c) => `${c.ok === true ? 'ok' : c.ok === false ? 'FAIL' : 'info'} ${c.label}`),
} }];
""")

switch("Preflight OK?", "rf-preflight-ok", [1540, 0], 2,
       "={{ $json.preflightOk ? 0 : 1 }}")

http("Start Render", "rf-start-render", [1760, 0], "POST",
     "={{ $env.PURFFLE_URL }}/api/make",
     headers=STUDIO_HDR, body_kind="json", timeout=30000, on_error="continueErrorOutput",
     body="={{ JSON.stringify({ topic: $json.topic, style: $json.style, language: 'hi', duration: $json.duration, aspect: '9:16', tts: 'edge', voice: $json.voice, review: 'off', visuals: ['animation'], upload: false }) }}")

# ═════════════════════════════════════════════════════════════════════════════
# 3. Poll render job
# ═════════════════════════════════════════════════════════════════════════════
code("Init Render Poll", "rf-init-render", [1980, 0], r"""
const req = $('Prepare Request').first().json;
const r = $input.first().json || {};
if (!r || !r.job) {
  throw new Error('PurffleShorts did not return a job id: ' + JSON.stringify(r).slice(0, 300));
}
return [{ json: { ...req, jobId: r.job, renderStartedAt: Date.now() } }];
""", on_error="continueErrorOutput")

wait("Wait Render", "rf-wait-render", [2200, 0], 5)

http("Check Render", "rf-check-render", [2420, 0], "GET",
     "={{ $env.PURFFLE_URL }}/api/jobs/{{ $('Init Render Poll').first().json.jobId }}",
     headers=STUDIO_HDR, timeout=30000, on_error="continueRegularOutput")

code("Evaluate Render", "rf-evaluate-render", [2640, 0], r"""
const fs = require('fs');
const req = $('Prepare Request').first().json;
const poll = $('Init Render Poll').first().json;
const job = $input.first().json || {};
const elapsed = Math.round((Date.now() - poll.renderStartedAt) / 1000);
const rtm = Number($env.REEL_RENDER_TIMEOUT_MIN || 20) || 20;
const maxSeconds = Math.max(6, Math.round(rtm * 60)); // minutes (fractions allowed, min 6 s)
""" + HEARTBEAT + r"""
const errorText = (e) => (typeof e === 'string' ? e : (e && (e.message || e.description)) || JSON.stringify(e));

if (job.error || !job.status) {
  const msg = job.error ? errorText(job.error) : (job.message || 'no status');
  if (elapsed > maxSeconds) {
    return [{ json: { ...req, renderState: 'failed', error: `Renderer not responding for ${elapsed}s: ${String(msg).slice(0, 500)}` } }];
  }
  return [{ json: { ...req, renderState: 'running', renderStage: 'unreachable', elapsed } }];
}

if (job.status === 'done') {
  const result = job.result || {};
  if (!result.id || !/^\d+$/.test(String(result.id)) || result.ok === false) {
    return [{ json: { ...req, renderState: 'failed', error: 'Render finished without a video id' } }];
  }
  return [{ json: {
    ...req,
    renderState: 'done',
    renderId: result.id,
    renderTitle: result.title || job.label || req.topic,
    renderSeconds: result.seconds,
  } }];
}

if (job.status === 'failed' || job.status === 'cancelled') {
  // Studio often uses the topic as its progress message. Keep the raw logs in the job.
  const detail = job.result?.error || (job.message !== req.topic && job.message) || job.log?.at(-1) || 'unknown error';
  const why = String(errorText(detail)).trim().split(/\n/).at(-1).trim();
  let error = `Render ${job.status}: ${why.slice(0, 300)}`;
  if (/gemini/i.test(why) && /HTTP 503\b/i.test(why)) {
    error = 'Gemini is temporarily busy (503). Please resubmit the topic in a few minutes.';
  } else if (/gemini/i.test(why) && /HTTP 429\b/i.test(why)) {
    error = 'Gemini rate limit reached (429). Check your free quota in AI Studio before retrying.';
  }
  return [{ json: { ...req, renderState: 'failed', error } }];
}

if (elapsed > maxSeconds) {
  return [{ json: { ...req, renderState: 'failed', error: `Render timed out after ${elapsed}s (stage: ${job.stage || 'unknown'}). Check the renderer job in Studio.` } }];
}

return [{ json: {
  ...req,
  renderState: 'running',
  renderStage: job.stage || '',
  renderPct: job.pct || 0,
  renderMessage: job.message || '',
  elapsed,
} }];
""")

switch("Render State", "rf-render-state", [2860, 0], 3,
       "={{ $json.renderState === 'done' ? 0 : $json.renderState === 'running' ? 1 : 2 }}")

# ═════════════════════════════════════════════════════════════════════════════
# 4. Finalise + QC (ffmpeg inside the n8n container)
# ═════════════════════════════════════════════════════════════════════════════
add({
    "parameters": {
        "command": "=bash /opt/scripts/finalize-video.sh {{ $json.requestId }} {{ $json.renderId }}; echo \"__EXIT__$?\"",
    },
    "id": "rf-finalize",
    "name": "Finalize Video",
    "type": "n8n-nodes-base.executeCommand",
    "typeVersion": 1,
    "position": [3080, 0],
    "onError": "continueRegularOutput",
})

code("Parse QC", "rf-parse-qc", [3300, 0], r"""
const fs = require('fs');
const req = $('Prepare Request').first().json;
const ev = $('Evaluate Render').first().json;
const out = $input.first().json || {};
""" + HEARTBEAT + r"""
const stdout = String(out.stdout || '');
const stderr = String(out.stderr || '');
let qc = null;
for (const line of stdout.split('\n')) {
  const t = line.trim();
  if (!t.startsWith('{')) continue;
  try {
    const o = JSON.parse(t);
    if (o && typeof o.ok === 'boolean') qc = o;
  } catch (e) { /* ignore non-QC lines */ }
}
let exitCode = Number(out.exitCode ?? -1);
const m = stdout.match(/__EXIT__(\d+)/);
if (m) exitCode = Number(m[1]);
const ok = exitCode === 0 && !!qc && qc.ok === true;
let error = '';
if (!ok) {
  if (qc && qc.failures) error = `Final video QC failed: ${qc.failures}`;
  else error = `Finalize failed (exit ${exitCode}): ${String(stderr || (out.error && (out.error.message || out.error)) || stdout || 'no output').slice(0, 800)}`;
}
return [{ json: {
  ...req,
  ...ev,
  qc: qc || undefined,
  qcOk: ok,
  error: ok ? undefined : error,
} }];
""")

switch("QC OK?", "rf-qc-ok", [3520, 0], 2, "={{ $json.qcOk ? 0 : 1 }}")

# ═════════════════════════════════════════════════════════════════════════════
# 5. Build approval preview (caption from PurffleShorts metadata.json)
# ═════════════════════════════════════════════════════════════════════════════
http("Fetch Metadata", "rf-fetch-metadata", [3740, 0], "GET",
     "={{ $env.PURFFLE_URL }}/files/{{ $json.renderId }}/metadata.json",
     timeout=30000, on_error="continueRegularOutput")

code("Build Approval", "rf-build-approval", [3960, 0], r"""
const req = $('Prepare Request').first().json;
const ev = $('Evaluate Render').first().json;
const rawMeta = $input.first().json || {};
const meta = rawMeta && rawMeta.error ? {} : rawMeta;
const qc = (() => { try { return $('Parse QC').first().json.qc; } catch (e) { return null; } })();

const isEnglish = text => /[A-Za-z]/.test(text) && !/[\u0900-\u097f]/.test(text);
const title = [meta.title, ev.renderTitle, req.topic].filter(Boolean)
  .map(t => String(t).replace(/\s*#shorts\s*$/i, '').trim()).find(isEnglish) || 'New Reel';

// metadata.json description = script body + hashtags + credit paragraphs.
// Keep body + hashtags, drop "Footage: …", "Emoji: …", "Made with PurffleShorts…".
const paras = String(meta.description || '').split(/\n{2,}/).map((s) => s.trim()).filter(Boolean);
const keep = paras.filter((p) => !/^(Footage|Emoji|Music|Made with PurffleShorts)\b/i.test(p) && !/^https?:\/\/\S+$/i.test(p));
let body = keep.join('\n\n');
const tags = [...new Set((body.match(/#[^\s#]+/g) || [])
  .filter(t => /^#[A-Za-z0-9_]+$/.test(t) && !/^#shorts$/i.test(t)))].slice(0, 5);
if (!tags.length) tags.push('#Reels', '#' + req.style[0].toUpperCase() + req.style.slice(1));
body = body.replace(/#[^\s#]+/g, '').trim();
if (!isEnglish(body)) body = title;
const suffix = '\n\n' + tags.join(' ');
const igCaption = body.slice(0, 2200 - suffix.length).trimEnd() + suffix;

let qcLine = '';
if (qc) {
  qcLine = `📱 9:16 · ${Number(qc.duration || 0).toFixed(1)}s · ${(Number(qc.bytes || 0) / 1048576).toFixed(1)} MB`;
}

let previewCaption = `🎬 ${title}\n\n${igCaption}`;
if (qcLine) previewCaption += `\n\n${qcLine}`;
previewCaption += '\n\n⏳ Review and approve or reject below.';
if (previewCaption.length > 1024) previewCaption = previewCaption.slice(0, 1020).trimEnd() + '…';

const keyboard = {
  inline_keyboard: [[
    { text: '✅ Post to Instagram', callback_data: `approve:${req.requestId}` },
    { text: '❌ Reject', callback_data: `reject:${req.requestId}` },
  ]],
};

return [{ json: {
  ...req,
  ...ev,
  ...(qc ? { qc } : {}),
  igTitle: title,
  igCaption,
  previewCaption,
  replyMarkup: JSON.stringify(keyboard),
} }];
""")

add({
    "parameters": {
        "operation": "read",
        "fileSelector": "={{ '/files/out/' + $json.requestId + '.mp4' }}",
        "options": {"dataPropertyName": "data", "mimeType": "video/mp4", "fileName": "reel.mp4"},
    },
    "id": "rf-read-final",
    "name": "Read Final Video",
    "type": "n8n-nodes-base.readWriteFile",
    "typeVersion": 1.1,
    "position": [4180, 0],
    "onError": "continueErrorOutput",
})

http("Send Preview", "rf-send-preview", [4400, 0], "POST",
     f"{TG_BOT}/sendVideo",
     body_kind="multipart", timeout=120000, on_error="continueErrorOutput",
     body=[
         {"parameterType": "formData", "name": "chat_id", "value": "={{ $('Build Approval').first().json.chatId }}"},
         {"parameterType": "formData", "name": "caption", "value": "={{ $('Build Approval').first().json.previewCaption }}"},
         {"parameterType": "formData", "name": "reply_markup", "value": "={{ $('Build Approval').first().json.replyMarkup }}"},
         {"parameterType": "formData", "name": "supports_streaming", "value": "true"},
         {"parameterType": "formBinaryData", "name": "video", "inputDataFieldName": "data"},
     ])

# ═════════════════════════════════════════════════════════════════════════════
# 6. Telegram approval loop (outbound getUpdates long polling — no public URL)
# ═════════════════════════════════════════════════════════════════════════════
code("Init Approval", "rf-init-approval", [4620, 0], r"""
const req = $('Build Approval').first().json;
const tg = $input.first().json || {};
if (!tg.ok || !tg.result) {
  const why = `Telegram sendVideo failed: ${tg.description || (tg.error && (tg.error.message || tg.error.description || JSON.stringify(tg.error))) || JSON.stringify(tg).slice(0, 300)}`;
  return [{ json: { ...req, approvalError: why, error: why } }];
}
const sd = $getWorkflowStaticData('global');
// Queued executions can start with an old static-data snapshot.
const fs = require('fs');
const cursor = '/files/state/telegram-' + $env.TELEGRAM_BOT_TOKEN.split(':')[0] + '.offset';
const last = fs.existsSync(cursor) ? Number(fs.readFileSync(cursor, 'utf8')) : 0;
const offset = Number.isFinite(last) && last > 0 ? last + 1 : 0;
const timeoutMin = Math.max(0.1, Math.min(240, Number($env.REEL_APPROVAL_TIMEOUT_MIN || 90) || 90));
return [{ json: {
  ...req,
  approvalMessageId: tg.result.message_id,
  cursor,
  offset,
  approvalTimeoutMin: timeoutMin,
  deadline: Date.now() + timeoutMin * 60000,
} }];
""")

switch("Preview Sent?", "rf-preview-sent", [4840, 0], 2,
       "={{ $json.approvalError ? 1 : 0 }}")

http("Wait Callback", "rf-wait-callback", [5060, 0], "GET",
     f"{TG_BOT}/getUpdates",
     query={
         "offset": "={{ $json.offset }}",
         "timeout": "50",
         "limit": "100",
         "allowed_updates": '["callback_query"]',
     },
     timeout=70000, never_error=True, on_error="continueRegularOutput")

code("Evaluate Callback", "rf-evaluate-callback", [5280, 0], r"""
const fs = require('fs');
const req = $('Init Approval').first().json;
const sd = $getWorkflowStaticData('global');
const body = $input.first().json || {};
""" + HEARTBEAT + r"""
// Telegram API-level failure (bad token, webhook still set, ...): fail fast.
if (body.ok === false && body.error_code) {
  return [{ json: { ...req, decision: 'failed',
    error: `Telegram getUpdates failed (${body.error_code}): ${body.description || 'unknown error'}. If a webhook is set for this bot, remove it — approval uses getUpdates.`,
  } }];
}

const updates = Array.isArray(body.result) ? body.result : [];
const prevMax = Math.max(fs.existsSync(req.cursor) ? Number(fs.readFileSync(req.cursor, 'utf8')) : 0, req.offset - 1);
let maxId = prevMax;
let match = null;

for (const u of updates) {
  const uid = Number(u.update_id);
  if (Number.isFinite(uid) && uid > maxId) maxId = uid;
  const cb = u.callback_query;
  if (match || !cb || !cb.data || !cb.id || cb.message?.message_id !== req.approvalMessageId) continue;
  const data = String(cb.data);
  const sep = data.indexOf(':');
  if (sep < 0) continue;
  const action = data.slice(0, sep);
  const id = data.slice(sep + 1);
  if (id !== req.requestId) continue;
  const chat = (cb.message && cb.message.chat) || cb.from || {};
  if (String(chat.id) !== String(req.chatId)) continue;
  if (action === 'approve' || action === 'reject') {
    match = {
      action,
      callbackQueryId: cb.id,
      callbackMessageId: (cb.message && cb.message.message_id) || req.approvalMessageId,
      answeredBy: (cb.from && (cb.from.username || cb.from.first_name)) || '',
    };
  }
}

if (maxId > prevMax) {
  fs.writeFileSync(req.cursor + '.tmp', String(maxId));
  fs.renameSync(req.cursor + '.tmp', req.cursor);
  sd.lastUpdateId = maxId;
}

let decision = 'waiting';
if (Date.now() >= req.deadline) decision = 'timeout';
else if (match) decision = match.action === 'approve' ? 'approved' : 'rejected';

return [{ json: {
  ...req,
  ...(match || {}),
  decision,
  offset: maxId ? maxId + 1 : 0,
  updatesSeen: updates.length,
} }];
""")

switch("Decision", "rf-decision", [5500, 0], 5,
       "={{ $json.decision === 'approved' ? 0 : $json.decision === 'rejected' ? 1 : $json.decision === 'timeout' ? 2 : $json.decision === 'failed' ? 3 : 4 }}")

wait("Wait Next Poll", "rf-wait-next-poll", [5500, 420], 5)

# ═════════════════════════════════════════════════════════════════════════════
# 7. APPROVED → Supabase → Instagram container → poll → publish → permalink
# ═════════════════════════════════════════════════════════════════════════════
http("Approve Answer", "rf-approve-answer", [5720, -420], "POST",
     f"{TG_BOT}/answerCallbackQuery",
     body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={"callback_query_id": "={{ $json.callbackQueryId }}", "text": "✅ Approved — publishing to Instagram…"})

http("Approve Mark", "rf-approve-mark", [5940, -420], "POST",
     f"{TG_BOT}/editMessageCaption",
     body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $('Evaluate Callback').first().json.chatId }}",
         "message_id": "={{ $('Evaluate Callback').first().json.callbackMessageId }}",
         "caption": r"={{ '✅ Approved — publishing to Instagram…\n\n' + $('Evaluate Callback').first().json.igTitle }}",
         "reply_markup": '{"inline_keyboard":[]}',
     })

add({
    "parameters": {
        "operation": "read",
        "fileSelector": "={{ '/files/out/' + $('Evaluate Callback').first().json.requestId + '.mp4' }}",
        "options": {"dataPropertyName": "data", "mimeType": "video/mp4", "fileName": "reel.mp4"},
    },
    "id": "rf-read-upload",
    "name": "Read Video For Upload",
    "type": "n8n-nodes-base.readWriteFile",
    "typeVersion": 1.1,
    "position": [6160, -420],
    "onError": "continueErrorOutput",
})

http("Upload to Supabase", "rf-upload-supabase", [6380, -420], "POST",
     "={{ $env.SUPABASE_URL.trim().replace(/[/]+$/, '') }}/storage/v1/object/{{ ($env.SUPABASE_BUCKET || 'reels').trim() }}/reels/{{ $('Evaluate Callback').first().json.requestId }}.mp4",
     headers={
         "Authorization": "={{ 'Bearer ' + $env.SUPABASE_SERVICE_KEY }}",
         "apikey": "={{ $env.SUPABASE_SERVICE_KEY }}",
         "x-upsert": "true",
         "cache-control": "max-age=3600",
     },
     body_kind="binary", binary_field="data", timeout=120000, on_error="continueErrorOutput")

code("Build IG Request", "rf-build-ig", [6600, -420], r"""
const req = $('Evaluate Callback').first().json;
const up = $input.first().json || {};
if (up.error) {
  const why = typeof up.error === 'string' ? up.error : (up.error.message || up.error.description || JSON.stringify(up.error));
  return [{ json: { ...req, igState: 'failed', error: `Supabase upload failed: ${String(why).slice(0, 500)}` } }];
}
const base = String($env.SUPABASE_URL || '').trim().replace(/[/]+$/, '');
if (!base) return [{ json: { ...req, igState: 'failed', error: 'SUPABASE_URL is not set' } }];
const bucket = String($env.SUPABASE_BUCKET || 'reels').trim() || 'reels';
const objectPath = `reels/${req.requestId}.mp4`;
const videoUrl = `${base}/storage/v1/object/public/${bucket}/${objectPath}`;
return [{ json: { ...req, videoUrl, supabaseKey: up.Key || up.key || objectPath } }];
""")

http("Create IG Container", "rf-create-ig", [6820, -420], "POST",
     "={{ $env.IG_GRAPH_BASE }}/{{ $env.IG_USER_ID }}/media",
     headers=IG_HDR, body_kind="form", timeout=60000, on_error="continueErrorOutput",
     body={
         "media_type": "REELS",
         "video_url": "={{ $json.videoUrl }}",
         "caption": "={{ $json.igCaption }}",
         "share_to_feed": "true",
         "is_ai_generated": "true",
         "thumb_offset": "0",
     })

code("Init IG Poll", "rf-init-ig", [7040, -420], r"""
const req = $('Build IG Request').first().json;
const r = $input.first().json || {};
if (!r.id) {
  const why = `Instagram did not return a container id: ${JSON.stringify(r).slice(0, 500)}`;
  return [{ json: { ...req, igState: 'failed', error: why } }];
}
const started = Date.now();
const timeoutMin = Math.max(0.1, Number($env.REEL_IG_TIMEOUT_MIN || 10) || 10);
return [{ json: {
  ...req,
  containerId: r.id,
  igState: 'waiting',
  igStartedAt: started,
  igLastCheck: started,
  igDeadline: started + timeoutMin * 60000,
} }];
""")

switch("IG Created?", "rf-ig-created", [7260, -420], 2,
       "={{ $json.igState === 'failed' ? 1 : 0 }}")

wait("Wait IG", "rf-wait-ig", [7480, -420], 5)

http("Check IG Container", "rf-check-ig", [7700, -420], "GET",
     "={{ $env.IG_GRAPH_BASE }}/{{ $('Init IG Poll').first().json.containerId }}?fields=status_code,status",
     headers=IG_HDR, timeout=30000, on_error="continueRegularOutput")

code("Evaluate IG", "rf-evaluate-ig", [7920, -420], r"""
const fs = require('fs');
// The Wait node carries the previous poll's timing, including any one-time wake grace.
const previous = $('Wait IG').first(0, $runIndex).json;
const now = Date.now();
const req = { ...previous, igLastCheck: now };
const s = $input.first().json || {};
""" + HEARTBEAT + r"""
const elapsed = Math.round((now - req.igStartedAt) / 1000);
const code = s.status_code || '';
// Polls are 5s apart with a 30s HTTP timeout. After a longer interruption,
// let connectivity recover and recheck the same approved container for up to 2 min.
if (!req.igWakeGrace && now - previous.igLastCheck > 60000 && now + 120000 > req.igDeadline) {
  req.igDeadline = now + 120000;
  req.igWakeGrace = true;
}

const errText = (e) => (typeof e === 'string' ? e : (e && (e.message || e.description)) || JSON.stringify(e));

if (code === 'FINISHED') {
  return [{ json: { ...req, igState: 'ready', igStatus: code, igElapsed: elapsed } }];
}
if (code === 'ERROR' || code === 'EXPIRED') {
  return [{ json: { ...req, igState: 'failed', error: `Instagram could not process the video (${code}${s.status ? ': ' + s.status : ''}).` } }];
}
if (s.error || !code) {
  if (now > req.igDeadline) {
    const why = s.error ? errText(s.error) : JSON.stringify(s).slice(0, 300);
    return [{ json: { ...req, igState: 'failed', error: `Instagram status check failed for ${elapsed}s: ${String(why).slice(0, 500)}` } }];
  }
  return [{ json: { ...req, igState: 'waiting', igStatus: 'unreachable', igElapsed: elapsed } }];
}
if (now > req.igDeadline) {
  return [{ json: { ...req, igState: 'failed', error: `Instagram processing timed out after ${elapsed}s (last status: ${code}).` } }];
}
return [{ json: { ...req, igState: 'waiting', igStatus: code, igElapsed: elapsed } }];
""")

switch("IG State", "rf-ig-state", [8140, -420], 3,
       "={{ $json.igState === 'ready' ? 0 : $json.igState === 'waiting' ? 1 : 2 }}")

http("Publish IG", "rf-publish-ig", [8360, -420], "POST",
     "={{ $env.IG_GRAPH_BASE }}/{{ $env.IG_USER_ID }}/media_publish",
     headers=IG_HDR, body_kind="form", timeout=60000, on_error="continueErrorOutput",
     body={"creation_id": "={{ $json.containerId }}"})

http("Get Permalink", "rf-get-permalink", [8580, -420], "GET",
     "={{ $env.IG_GRAPH_BASE }}/{{ $('Publish IG').first().json.id }}?fields=permalink,id",
     headers=IG_HDR, timeout=30000, on_error="continueRegularOutput")

http("Remove Public Copy", "rf-remove-public", [8800, -420], "DELETE",
     "={{ $env.SUPABASE_URL.trim().replace(/[/]+$/, '') }}/storage/v1/object/{{ ($env.SUPABASE_BUCKET || 'reels').trim() }}/reels/{{ $('Build IG Request').first().json.requestId }}.mp4",
     headers={"Authorization": "={{ 'Bearer ' + $env.SUPABASE_SERVICE_KEY }}", "apikey": "={{ $env.SUPABASE_SERVICE_KEY }}"},
     timeout=30000, on_error="continueRegularOutput")
NODES[-1]["alwaysOutputData"] = True

code("Build Success", "rf-build-success", [9020, -420], r"""
const req = $('Build IG Request').first().json;
const pub = $('Publish IG').first().json || {};
const perm = $('Get Permalink').first().json || {};
if (!pub.id) throw new Error('No Instagram media ID returned. Check the account before retrying.');
const mediaId = pub.id || perm.id || '';
const permalink = perm.permalink || '';
const cleanup = $input.first().json.error ? `\nRemove the public copy in Supabase: ${req.supabaseKey}` : '';
const successMessage = `✅ Posted to Instagram!\n\n${req.igTitle}\n${permalink || 'Media ID: ' + mediaId}\n\nRequest: ${req.requestId}${cleanup}`;
return [{ json: { ...req, mediaId, permalink, successMessage } }];
""")

http("Notify Success", "rf-notify-success", [9240, -420], "POST",
     TG_SEND_MSG, body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $env.TELEGRAM_CHAT_ID }}",
         "text": "={{ $json.successMessage }}",
     })

code("Cleanup Success", "rf-cleanup-success", [9460, -420], r"""
const fs = require('fs');
const bs = $('Build Success').first().json;
""" + RELEASE_LOCK + r"""
const lockReleased = releaseLock(bs);
return [{ json: { requestId: bs.requestId, outcome: 'published', mediaId: bs.mediaId, permalink: bs.permalink, lockReleased } }];
""")

# ═════════════════════════════════════════════════════════════════════════════
# 8. REJECTED / TIMED OUT
# ═════════════════════════════════════════════════════════════════════════════
http("Reject Answer", "rf-reject-answer", [5720, 0], "POST",
     f"{TG_BOT}/answerCallbackQuery",
     body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={"callback_query_id": "={{ $json.callbackQueryId }}", "text": "❌ Rejected — nothing was posted."})

http("Reject Mark", "rf-reject-mark", [5940, 0], "POST",
     f"{TG_BOT}/editMessageCaption",
     body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $('Evaluate Callback').first().json.chatId }}",
         "message_id": "={{ $('Evaluate Callback').first().json.callbackMessageId }}",
         "caption": r"={{ '❌ Rejected — nothing was posted.\n\n' + $('Evaluate Callback').first().json.igTitle }}",
         "reply_markup": '{"inline_keyboard":[]}',
     })

code("Cleanup Reject", "rf-cleanup-reject", [6160, 0], r"""
const fs = require('fs');
const req = $('Evaluate Callback').first().json;
""" + RELEASE_LOCK + r"""
const lockReleased = releaseLock(req);
return [{ json: { requestId: req.requestId, outcome: 'rejected', lockReleased } }];
""")

http("Timeout Mark", "rf-timeout-mark", [5720, 420], "POST",
     f"{TG_BOT}/editMessageCaption",
     body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $env.TELEGRAM_CHAT_ID }}",
         "message_id": "={{ $('Init Approval').first().json.approvalMessageId }}",
         "caption": r"={{ '⌛ Approval timed out — nothing was posted.\n\n' + $('Init Approval').first().json.igTitle }}",
         "reply_markup": '{"inline_keyboard":[]}',
     })

code("Cleanup Timeout", "rf-cleanup-timeout", [5940, 420], r"""
const fs = require('fs');
const req = $('Init Approval').first().json;
""" + RELEASE_LOCK + r"""
const lockReleased = releaseLock(req);
return [{ json: { requestId: req.requestId, outcome: 'timeout', lockReleased } }];
""")

# ═════════════════════════════════════════════════════════════════════════════
# 9. FAILURE PATH (shared by every continueErrorOutput / continueRegularOutput)
# ═════════════════════════════════════════════════════════════════════════════
code("Build Failure Message", "rf-build-failure", [5940, 900], r"""
const fs = require('fs');
let req = {};
try { req = $('Prepare Request').first().json || {}; } catch (e) { /* failed before prepare */ }
const j = $input.first().json || {};
""" + FLATTEN_ERROR + r"""
let err = '';
for (const k of ['error', 'preflightError', 'approvalError', 'message', 'stderr']) {
  if (j[k]) {
    err = flatten(j[k]);
    if (err) break;
  }
}
if (!err) err = flatten(j) || 'Unknown error — open the n8n execution for details.';
err = redact(err).replace(/\s+/g, ' ').trim().slice(0, 1200);

// Release the render/publish lock only if this execution actually owns it.
let lockReleased = false;
if (req.requestId) {
  try {
    const LOCK = '/files/state/reel.lock';
    const owner = JSON.parse(fs.readFileSync(LOCK + '/owner.json', 'utf8'));
    if (owner && owner.requestId === req.requestId) {
      fs.rmSync(LOCK, { recursive: true, force: true });
      lockReleased = true;
    }
  } catch (e) { /* not holding the lock */ }
}

const lines = ['❌ Reel failed'];
if (req.requestId) lines.push(`Request: ${req.requestId}`);
if (req.topic) lines.push(`Topic: ${String(req.topic).slice(0, 200)}`);
lines.push(`Error: ${err}`);
return [{ json: { ...req, lockReleased, failureMessage: lines.join('\n') } }];
""")

http("Notify Failure", "rf-notify-failure", [6160, 900], "POST",
     TG_SEND_MSG, body_kind="form", timeout=20000, on_error="continueRegularOutput",
     body={
         "chat_id": "={{ $env.TELEGRAM_CHAT_ID }}",
         "text": "={{ $json.failureMessage }}",
     })

noop("Failure Done", "rf-failure-done", [6380, 900])

# ═════════════════════════════════════════════════════════════════════════════
# Sticky notes
# ═════════════════════════════════════════════════════════════════════════════
sticky("Note Overview", "rf-note-overview", [0, -640],
       "## Reel Factory — Hindi voice, English captions → Telegram → Instagram\n"
       "1. Daily at 08:00 Asia/Kolkata or via the form → one reel at a time (filesystem lock `/files/state/reel.lock`).\n"
       "2. Gemini directs an animation → Hindi voice (Edge TTS), English captions and post text, 1080×1920 render.\n"
       "3. `finalize-video.sh` normalises the MP4 to Instagram Reels spec and runs QC (ffmpeg inside this container).\n"
       "4. Video + caption + Approve/Reject buttons go to Telegram.\n"
       "5. On Approve → Supabase Storage (public bucket) → Instagram container → poll FINISHED → `media_publish` → permalink to Telegram.\n\n"
       "No public webhook/tunnel is needed: approval uses outbound Telegram `getUpdates` long polling.\n"
       "Rejected / timed-out reels are never uploaded to Supabase and never posted.",
       width=780, height=420, color=4)

sticky("Note Queue", "rf-note-queue", [220, 620],
       "## One reel at a time (lock + queue)\n"
       "`Acquire Lock` atomically creates `/files/state/reel.lock` and writes `owner.json` (requestId + executionId).\n\n"
       "- Busy & first time → Telegram 'queued' message, then retry every 5 s.\n"
       "- Acquired later → Telegram 'starting' message, then continues to Preflight.\n"
       "- Every polling loop heartbeats the lock via `utimes`; a lock untouched for 15 min is treated as stale and taken over.\n"
       "- Terminal branches (success / reject / timeout / failure) remove the lock only if `owner.json` matches their requestId.\n\n"
       "The lock serialises reels and keeps a single Telegram `getUpdates` poller. Short waits can retain an n8n execution slot.",
       width=760, height=360, color=6)

sticky("Note Approval", "rf-note-approval", [4620, -1060],
       "## Telegram approval loop\n"
       "`Wait Callback` long-polls `getUpdates` (50 s) for `callback_query` updates only, then `Wait Next Poll` waits 5 s.\n\n"
       "The offset is kept in workflow static data (`lastUpdateId`) and checkpointed per bot in `/files/state` for queued executions.\n\n"
       "Only a button from `TELEGRAM_CHAT_ID` whose `callback_data` is `approve:<requestId>` / `reject:<requestId>` counts.\n"
       "Telegram API errors (401/409, e.g. a webhook still set) fail fast with a Telegram failure message.\n"
       "Timeout: `REEL_APPROVAL_TIMEOUT_MIN` (default 90; 0.1–240 min, fractions allowed for tests).\n\n"
       "Do NOT set a Telegram webhook for this bot — getUpdates and webhooks are mutually exclusive.",
       width=720, height=380, color=3)

sticky("Note IG", "rf-note-ig", [6820, -1060],
       "## Instagram publishing\n"
       "Set `IG_GRAPH_HOST` to match your token: `graph.instagram.com` for Instagram Login or `graph.facebook.com` for Facebook Login with a linked Page. Use the Professional account ID.\n\n"
       "1. Upload MP4 to Supabase Storage → public URL `…/storage/v1/object/public/<bucket>/reels/<requestId>.mp4`\n"
       "2. `POST /<IG_USER_ID>/media` (`media_type=REELS`, `video_url`, `caption`, `share_to_feed=true`, `is_ai_generated=true`, `thumb_offset=0`)\n"
       "3. Poll `GET /<container_id>?fields=status_code,status` every 5 s until `FINISHED`\n"
       "4. `POST /<IG_USER_ID>/media_publish` with `creation_id`\n"
       "5. `GET /<media_id>?fields=permalink,id` → success message to Telegram\n\n"
       "All failures route to `Build Failure Message` → Telegram + lock release.",
       width=760, height=420, color=5)

# ═════════════════════════════════════════════════════════════════════════════
# Connections
# ═════════════════════════════════════════════════════════════════════════════
# Trigger → prepare → lock/queue
link("New Reel Request", "Prepare Request")
link("Every Day at 8 AM IST", "Daily Tech Topic")
link("Daily Tech Topic", "Prepare Request")
link("Prepare Request", "Acquire Lock")
link("Acquire Lock", "Queue Gate")
link("Queue Gate", "Preflight", "Notify Queued", "Wait For Lock", "Notify Started")
link("Notify Queued", "Mark Queued")
link("Mark Queued", "Wait For Lock")
link("Wait For Lock", "Acquire Lock")
link("Notify Started", "Preflight")

# Preflight → render
link("Preflight", "Check Preflight")
link("Check Preflight", "Preflight OK?")
link("Preflight OK?", "Start Render", "Build Failure Message")
link("Start Render", "Init Render Poll", "Build Failure Message")
link("Init Render Poll", "Wait Render", "Build Failure Message")
link("Wait Render", "Check Render")
link("Check Render", "Evaluate Render")
link("Evaluate Render", "Render State")
link("Render State", "Finalize Video", "Wait Render", "Build Failure Message")

# Finalise → QC → approval preview
link("Finalize Video", "Parse QC")
link("Parse QC", "QC OK?")
link("QC OK?", "Fetch Metadata", "Build Failure Message")
link("Fetch Metadata", "Build Approval")
link("Build Approval", "Read Final Video")
link("Read Final Video", "Send Preview", "Build Failure Message")
link("Send Preview", "Init Approval", "Build Failure Message")
link("Init Approval", "Preview Sent?")
link("Preview Sent?", "Wait Callback", "Build Failure Message")

# Approval loop
link("Wait Callback", "Evaluate Callback")
link("Evaluate Callback", "Decision")
link("Decision", "Approve Answer", "Reject Answer", "Timeout Mark", "Build Failure Message", "Wait Next Poll")
link("Wait Next Poll", "Wait Callback")

# Approved → upload → Instagram
link("Approve Answer", "Approve Mark")
link("Approve Mark", "Read Video For Upload")
link("Read Video For Upload", "Upload to Supabase", "Build Failure Message")
link("Upload to Supabase", "Build IG Request", "Build Failure Message")
link("Build IG Request", "Create IG Container")
link("Create IG Container", "Init IG Poll", "Build Failure Message")
link("Init IG Poll", "IG Created?")
link("IG Created?", "Wait IG", "Build Failure Message")
link("Wait IG", "Check IG Container")
link("Check IG Container", "Evaluate IG")
link("Evaluate IG", "IG State")
link("IG State", "Publish IG", "Wait IG", "Build Failure Message")
link("Publish IG", "Get Permalink", "Build Failure Message")
link("Get Permalink", "Remove Public Copy")
link("Remove Public Copy", "Build Success")
link("Build Success", "Notify Success")
link("Notify Success", "Cleanup Success")

# Rejected / timed out
link("Reject Answer", "Reject Mark")
link("Reject Mark", "Cleanup Reject")
link("Timeout Mark", "Cleanup Timeout")

# Failure
link("Build Failure Message", "Notify Failure")
link("Notify Failure", "Failure Done")

# ═════════════════════════════════════════════════════════════════════════════
# Assemble + sanity checks
# ═════════════════════════════════════════════════════════════════════════════
connections = {src: {"main": ports} for src, ports in LINKS.items()}

main_wf = {
    "id": MAIN_WF_ID,
    "name": "Reel Factory — Hindi Reel to Instagram",
    "nodes": NODES,
    "connections": connections,
    "settings": {
        "executionOrder": "v1",
        "errorWorkflow": ERROR_WF_ID,
        "timezone": "Asia/Kolkata",
    },
    "active": False,
    "pinData": {},
    "meta": {"templateCredsSetupCompleted": False},
    "tags": [],
}

names = {n["name"] for n in NODES}
assert len(names) == len(NODES), "duplicate node names"
for src, conn in connections.items():
    assert src in names, f"unknown source {src}"
    for port in conn["main"]:
        for t in port:
            assert t["node"] in names, f"missing target {t['node']} from {src}"
incoming = {t["node"] for conn in connections.values() for port in conn["main"] for t in port}
for n in NODES:
    if n["type"] in ("n8n-nodes-base.formTrigger", "n8n-nodes-base.scheduleTrigger", "n8n-nodes-base.stickyNote"):
        continue
    assert n["name"] in incoming, f"node without incoming link: {n['name']}"

# Every non-sticky node should be reachable from the trigger.
reachable = set()
stack = ["New Reel Request", "Every Day at 8 AM IST"]
while stack:
    cur = stack.pop()
    if cur in reachable:
        continue
    reachable.add(cur)
    for port in connections.get(cur, {}).get("main", []):
        for t in port:
            stack.append(t["node"])
for n in NODES:
    if n["type"] == "n8n-nodes-base.stickyNote":
        continue
    assert n["name"] in reachable, f"unreachable node: {n['name']}"


# ═════════════════════════════════════════════════════════════════════════════
# Error workflow
# ═════════════════════════════════════════════════════════════════════════════
err_nodes = []
err_links = []


def eadd(node):
    err_nodes.append(node)
    return node["name"]


def elink(src, dst):
    err_links.append((src, dst))


eadd({
    "parameters": {},
    "id": "ef-trigger",
    "name": "Error Trigger",
    "type": "n8n-nodes-base.errorTrigger",
    "typeVersion": 1,
    "position": [0, 0],
})

eadd({
    "parameters": {
        "mode": "runOnceForAllItems",
        "language": "javaScript",
        "jsCode": FLATTEN_ERROR.strip() + "\n" + r"""
const fs = require('fs');
const payload = $input.first().json || {};
const execution = payload.execution || {};
const workflow = payload.workflow || {};
const executionId = String(execution.id ?? '');
const nodeName = execution.lastNodeExecuted || 'unknown node';
const errorMessage = redact(flatten(execution.error || 'Unknown error')).replace(/\s+/g, ' ').trim().slice(0, 1200);
const workflowLabel = [workflow.name || 'workflow', workflow.id ? `(${workflow.id})` : ''].join(' ').trim();

// If the failed execution owned the reel lock, release it so the next reel is not blocked.
let lockReleased = false;
let lockOwner = '';
try {
  const LOCK = '/files/state/reel.lock';
  const owner = JSON.parse(fs.readFileSync(LOCK + '/owner.json', 'utf8'));
  lockOwner = String(owner.executionId || '');
  if (executionId && lockOwner === executionId) {
    fs.rmSync(LOCK, { recursive: true, force: true });
    lockReleased = true;
  }
} catch (e) { /* no lock, or not owned by this execution */ }

const lines = [
  '🚨 n8n workflow error',
  `Workflow: ${workflowLabel}`,
  `Node: ${nodeName}`,
  `Execution: ${executionId || '?'}${execution.url ? ` — ${execution.url}` : ''}`,
  `Error: ${errorMessage || 'Unknown error'}`,
];
if (lockReleased) lines.push('🔓 Reel lock released.');
if (!lockReleased && lockOwner) lines.push(`⚠️ Reel lock still held by execution ${lockOwner} — it will be taken over automatically after 15 min without a heartbeat (or remove data/state/reel.lock).`);

return [{ json: {
  chatId: String($env.TELEGRAM_CHAT_ID || '').trim(),
  canNotify: !!(String($env.TELEGRAM_BOT_TOKEN || '').trim() && String($env.TELEGRAM_CHAT_ID || '').trim() && $env.TELEGRAM_API_BASE),
  executionId,
  lockReleased,
  lockOwner,
  message: lines.join('\n'),
} }];
""",
    },
    "id": "ef-build",
    "name": "Build Alert",
    "type": "n8n-nodes-base.code",
    "typeVersion": 2,
    "position": [240, 0],
})

eadd({
    "parameters": {
        "mode": "expression",
        "numberOutputs": 2,
        "output": "={{ $json.canNotify ? 0 : 1 }}",
        "options": {},
    },
    "id": "ef-gate",
    "name": "Can Notify?",
    "type": "n8n-nodes-base.switch",
    "typeVersion": 3.3,
    "position": [480, 0],
})

eadd({
    "parameters": {
        "method": "POST",
        "url": f"{TG_BOT}/sendMessage",
        "sendBody": True,
        "contentType": "form-urlencoded",
        "specifyBody": "keypair",
        "bodyParameters": {
            "parameters": [
                {"name": "chat_id", "value": "={{ $json.chatId }}"},
                {"name": "text", "value": "={{ $json.message }}"},
            ]
        },
        "options": {"timeout": 20000},
    },
    "id": "ef-send",
    "name": "Send Alert",
    "type": "n8n-nodes-base.httpRequest",
    "typeVersion": 4.5,
    "position": [720, -120],
    "onError": "continueRegularOutput",
})

eadd({
    "parameters": {},
    "id": "ef-sent",
    "name": "Alert Sent",
    "type": "n8n-nodes-base.noOp",
    "typeVersion": 1,
    "position": [960, -120],
})

eadd({
    "parameters": {},
    "id": "ef-skip",
    "name": "No Telegram Credentials",
    "type": "n8n-nodes-base.noOp",
    "typeVersion": 1,
    "position": [720, 120],
})

eadd({
    "parameters": {
        "content": "## 🚨 Reel Factory error alerts\n"
                   "Triggered when an **unhandled** error stops a Reel Factory execution (handled failures already send their own ❌ Telegram message from the main workflow).\n\n"
                   "1. Builds an alert from `execution.error` + `lastNodeExecuted`.\n"
                   "2. If the failed execution owned `/files/state/reel.lock` (matched via `owner.json.executionId`), removes it so the next reel can start immediately; otherwise the 15-min stale takeover handles it.\n"
                   "3. Sends the alert to `TELEGRAM_CHAT_ID` when Telegram credentials are present.",
        "height": 360,
        "width": 720,
        "color": 3,
    },
    "id": "ef-note",
    "name": "Note",
    "type": "n8n-nodes-base.stickyNote",
    "typeVersion": 1,
    "position": [0, -420],
})

elink("Error Trigger", "Build Alert")
elink("Build Alert", "Can Notify?")
elink("Send Alert", "Alert Sent")

err_connections = {}
for src, dst in err_links:
    err_connections.setdefault(src, {"main": []})["main"].append([{"node": dst, "type": "main", "index": 0}])
# Can Notify? has 2 outputs: 0 = can send, 1 = no Telegram credentials
err_connections["Can Notify?"] = {"main": [
    [{"node": "Send Alert", "type": "main", "index": 0}],
    [{"node": "No Telegram Credentials", "type": "main", "index": 0}],
]}

error_wf = {
    "id": ERROR_WF_ID,
    "name": "Reel Factory — Error Alerts",
    "nodes": err_nodes,
    "connections": err_connections,
    "settings": {"executionOrder": "v1", "timezone": "Asia/Kolkata"},
    "active": False,
    "pinData": {},
    "meta": {"templateCredsSetupCompleted": False},
    "tags": [],
}

OUT_MAIN.parent.mkdir(parents=True, exist_ok=True)
OUT_MAIN.write_text(json.dumps(main_wf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
OUT_ERR.write_text(json.dumps(error_wf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"wrote {OUT_MAIN.relative_to(ROOT)} ({len(NODES)} nodes, {len(connections)} connected nodes)")
print(f"wrote {OUT_ERR.relative_to(ROOT)} ({len(err_nodes)} nodes)")
