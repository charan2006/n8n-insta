# AI Reel Factory — n8n → Instagram Reels

**Current language settings:** Only the voiceover is Hindi. The hook, subtitles, preview, Instagram description and hashtags are English. Gemini generates paired lines; the renderer times the English subtitles against the Hindi audio. Flash Lite is the primary script model, with an automatic fallback for provider outages.

**Delivered configuration:** See `README.md`, `SETUP.md` and `HOSTING.md`. At 08:00 Asia/Kolkata or on form submission, Engine A uses PurffleShorts with local Studio3D rendering, FFmpeg QC, private Telegram polling and explicit approval before any Supabase upload. The workflow attempts public-file removal after publishing. n8n runs with a Docker-managed database and a per-reel lock. The original plan below describes earlier ideas and future options.
### Plan v4 — Free & Mac-native (₹0 / month, verified 21 Dec 2026)

**Goal:** you send a prompt → AI writes the script, caption and hashtags → the video is produced → you approve (or auto-post) → n8n publishes it as an Instagram Reel on your account. **Hard budget: ₹0 / month. Runs on your Mac.**

---

## 0. Your Mac — checked

| Item | Verified value | What it means |
|---|---|---|
| Chip / CPU | Apple M4, 10 cores | Fast CPU rendering (ffmpeg) and TTS — fine |
| RAM | 16 GB | Enough for n8n + CPU-based video assembly (1–3 GB peak); **not** enough for local generative video models |
| Disk | 228 GiB total, **36 GiB free** | Enough for n8n + repo + caches (a few GB). Do **not** download local video models (15–30 GB weights + caches, would fill the disk) |
| Already installed | Docker 29.6.1, Node 26.3, npm 11.16, ffmpeg/ffprobe 8.0.1, Python 3.13, git, Homebrew | Hosting stack is basically ready — no big installs needed |

**Key decision from this:** the Mac hosts n8n, storage clients and ffmpeg. Generative (text-to-video) AI runs in the cloud on **free credits** (Modal Starter), while the default reel builder runs on the Mac’s CPU (fast, unlimited, no credits).

---

## 1. The plan in one line

**One n8n pipeline on your Mac, three free render engines behind it, one approval + Instagram publish step.**

```
                  ┌─────────────────────────────────────────────────────────────┐
                  │  YOUR MAC (16 GB M4) — n8n Community in Docker + ffmpeg    │
                  └─────────────────────────────────────────────────────────────┘
 [n8n Form / Webhook / Telegram prompt]  →  Validate + dedupe + credit guard
        │
        ▼
 [Gemini API free tier] → script/shot prompts, caption, hashtags (template fallback)
        │
        ├── Engine A  Faceless Reel builder (DEFAULT · ₹0 · ~1–3 min · no GPU · unlimited)
        │       PurffleShorts or MoneyPrinterTurbo (MIT, open source):
        │       AI script → free neural voice (Edge TTS) → free stock footage
        │       (Internet Archive/Openverse) or local clips → captions + SFX + CC0 music → 9:16 MP4
        │
        ├── Engine B  True AI-generated footage (OPTIONAL · ₹0 inside Modal $30/mo free compute)
        │       Modal Starter → L4 24 GB GPU → Wan 2.2 TI2V-5B (Apache-2.0)
        │       704×1280 · 24 fps · 5 s per clip (10 s = 2 clips, last-frame → I2V)
        │       Runs in Modal cloud — your Mac only polls the job
        │
        └── Engine C  Free upload mode (OPTIONAL · ₹0)
                drop any MP4 (free web-app clip, phone, camera) into a folder
        │
        ▼
 [ffmpeg finalize + QC]  1080×1920 · 9:16 · H.264 · AAC 48 kHz · 30 fps · faststart · ≤300 MB
        ▼
 [Supabase Storage free tier]  public bucket → URL (deleted after publish / 24 h)
        ▼
 [Telegram preview]  video + caption + hashtags → [Approve] [Reject]
        ▼  Approve                                   Reject → re-roll (max 2), no post
 [Instagram Graph API v27.0 · Instagram Login]  create REELS container → poll FINISHED → media_publish
        ▼
 [Verify permalink · log to Data Table · Telegram confirmation]
```

---

## 2. Free stack at a glance

| Layer | Free choice | Cost | Notes |
|---|---|---|---|
| Orchestration | **n8n Community**, self-hosted via Docker on your Mac | ₹0 | ~0.3–0.8 GB RAM; `--restart unless-stopped`; Mac must be awake at run time |
| Script + caption AI | **Google Gemini API free tier** (structured JSON) | ₹0 | free text models; template fallback if quota/outage; optional local Ollama later |
| **Engine A** (default) | **Faceless Reel builder** — PurffleShorts with keyless media search | ₹0 | CPU only; Edge TTS; Internet Archive stock clips and Openverse photos subject to availability and quotas |
| **Engine B** (optional) | **Modal Starter** free compute (`$30/month`) → **L4 24 GB** → **Wan 2.2 TI2V-5B** (Apache-2.0) | ₹0 inside credits | Generative footage, runs in cloud; 720p/24 fps/5 s per clip; budget cap `$30`, n8n guard `$25` |
| **Engine C** (optional) | Folder drop-in (`inbox/`) from free web apps or phone | ₹0 | No GPU, no credits; we only add captions/music/spec + publish |
| Public video host | **Supabase Storage** free tier (public bucket, no card) *(or Cloudflare R2 free, card required)* | ₹0 | Meta needs a public `video_url`; object deleted after publish / 24 h |
| Voice + music | Edge TTS voices (free, 75 languages) + CC0 music library | ₹0 | Engine A renders voice + captions + SFX itself; Engine B/C get CC0 music via ffmpeg |
| Approval + alerts | **Telegram bot** (Approve/Reject buttons) + free HTTPS tunnel | ₹0 | Tailscale Funnel or Cloudflare Tunnel so phone buttons can reach n8n on your Mac |
| Logs + credit guard | n8n **Data Tables** | ₹0 | GPU-seconds → estimated credits for Engine B; attempts, permalink, status |
| Instagram | **Instagram API with Instagram Login** (`graph.instagram.com` v27.0) | ₹0 | Free; needs Professional account; 100 posts/24 h limit (we use ~22/month) |
| **Total** | | **₹0 / month** | |

**Why Modal $30 really matters here:** Modal’s own pricing FAQ states *“Starter has no monthly fee and includes $30 of compute (GPUs, CPUs, Memory) per month… you’re billed when you exceed that.”* L4 is `$0.000206/s` ≈ `$0.74/hr` → **~40 L4 GPU-hours/month at ₹0**. A workspace budget cap at `$30` + n8n guard at est. `$25` means no accidental overage.

---

## 3. What’s on GitHub — free repos checked (21 Dec 2026)

No single repo is a complete “prompt → AI cinematic video → Instagram Reel” zero-cost turnkey. The best free repos each solve one layer; we compose the winners.

| Repo | ★ | License | Last push | What it is | Verdict for us |
|---|---|---|---|---|---|
| **harry0703/MoneyPrinterTurbo** | 150k | MIT | 2026-12-21 | Topic → AI script → **Edge TTS (free, no key)** → **Pexels/Pixabay (free)** stock + captions → vertical HD MP4. Mac ARM64 app, Docker, API, WebUI. 16 GB RAM recommended; no GPU needed | ✅ Most mature Engine A option / safe fallback |
| **Chamanrajragu/purffle-shorts** | 157 | MIT | 2026-12-08 | Free Shorts/Reels generator: AI script (12 LLM providers incl. Gemini & Ollama), **Edge TTS 320+ free voices**, Pexels/Pixabay/local footage, word-level captions, SFX + CC0 music, 11 formats, 75 languages (incl. Hindi/Tamil), **REST API + documented n8n recipe**, Docker, keyless `demo` mode | ✅ Recommended Engine A — API-first, easiest n8n glue |
| **Cesium1377/n8n-instagram-auto-publisher** | 6 | MIT | 2026-09-27 | n8n workflow: watches a folder → Gemini caption → temp upload (catbox) → IG Reel container → poll → publish → moves file to `PUBLISHED` (duplicate-proof) | ✅ Reuse its publish/queue logic + Engine C folder mode (swap catbox for Supabase) |
| **ralphcrisostomo/n8n-nodes-meta-publisher** | 24 | MIT | 2026-10-25 | Community n8n node: publish IG Reels, images, videos, stories, carousels, FB, Threads via Meta Graph API | ⭐ Optional — saves building IG HTTP nodes by hand |
| **IlyassCODEX/Faceless-Reels-AI-Agent-for-Instagram** | 14 | MIT | 2026-03-29 | Full n8n workflow (39 nodes) + 3 local Node servers: Groq script → Flux images → TTS → FFmpeg Ken Burns + captions → Cloudinary → IG; Google Sheets queue | ⚠️ Blueprint only — Windows PowerShell TTS, needs fal.ai + Cloudinary + Google Cloud; not Mac-ready as-is |
| **jutsuhq/content-factory** | 16 | MIT | 2026-12-07 | Local Apple-Silicon faceless generator: AI stills (Gemini/OpenAI/fal key) animated by depth parallax + RIFE, Kokoro voice, Whisper captions, CC0 music, 1080×1920, Remotion render. Build from source; no posting; early | ⚠️ Experimental — AI-illustrated (not stock) reels; heavy setup (~1 GB Remotion + models) and no IG posting |
| **nevaluoto/modal-comfyui-wan22**, **byvfx/comfyless** | — / 2 | — / GPL-3.0 | 2026-12-20 | Run ComfyUI + WAN 2.2 on Modal GPUs | 🔧 Reference only for Engine B; we write a small FastAPI-style job wrapper instead |
| **mason276752/n8n-nodes-comfyui** | 154 | MIT | 2026-03-08 | n8n ↔ ComfyUI node | 🔧 Only if we serve ComfyUI on Modal |
| **RayVentura/ShortGPT** | 8.3k | MIT | 2025-02-10 | Old AI Shorts framework | ❌ Stale (2025), relies on paid TTS/APIs |
| **xCodeWraith/AI-influencer-boost** | 37 | none | 2026-11-19 | GPT-4o-based pipeline | ❌ Paid APIs, no license |

**Lean:** Engine A = **PurffleShorts** (because its REST API `/api/make` → `/api/jobs/{id}` → `/files/{id}/short.mp4` and n8n recipe are made for our orchestrator). If it proves rough on the Mac, swap to **MoneyPrinterTurbo** (same layer, 150k★, actively updated). Both MIT, both ₹0.

---

## 4. Free-credit budget math (Engine B only — optional)

| GPU (Modal) | VRAM | Rate | $30 buys | Fit for Wan 2.2 5B 720p |
|---|---|---|---|---|
| T4 | 16 GB | $0.54/hr | ~55.5 hr | ✗ not enough VRAM |
| **L4** | **24 GB** | **$0.74/hr** | **~40.4 hr** | **✓ default** |
| A10 | 24 GB | $0.99/hr | ~30.3 hr | ✓ fallback |
| A100 40 GB | 40 GB | $2.19/hr | ~13.7 hr | ✓ faster fallback |

- Wan 2.2 TI2V-5B: Apache-2.0, **720p @ 24 fps, 5 s clips**, single 24 GB GPU; supports text-to-video and image-to-video. Official note: under 9 min per 5 s 720p clip on an RTX 4090 unoptimized.
- Estimate on L4: 8–20 min per 5 s clip + 1–3 min cold start → **$0.11–$0.29 per clip** → 10 s reel = 2 clips ≈ **$0.22–$0.57** → **22 × 10 s reels ≈ $10–$25/month** inside the free $30. Benchmark in Phase 4 to replace estimates with real numbers.
- Guard: n8n logs GPU-seconds from each Modal job → stops Engine B at est. **$25/month**; Modal workspace budget **$30** is the backstop. **Engine A (default) doesn’t use this budget at all.**

---

## 5. Workflows to build

### W1 — `01-reel-factory.json` (main)
| # | Node | What it does |
|---|---|---|
| 1 | Form / Webhook Trigger (+ optional Telegram prompt) | Inputs: `prompt`, `language`, `engine` (`faceless` default / `ai_footage` / `upload`), `duration` (5–15 s for faceless; 5/10 s for ai_footage), `style/format`, `auto_post` flag |
| 2 | Code — Validate + Dedupe | Trim, clamp, `requestId`, seed; reject duplicate `requestId`; estimate credits if `ai_footage` |
| 3 | Data Table — Credit Guard | Only for Engine B: month estimated credits ≥ $25 → alert + stop (or switch to Engine A) |
| 4 | HTTP — Gemini free tier | One call → JSON: `script`, `caption`, `hashtags[]`, `title`, `music_mood`, shot prompts for Engine B; template fallback if down |
| 5 | Switch — Engine | **A** → call local renderer; **B** → Modal job; **C** → pick next file from `inbox/` |
| 6A | HTTP — PurffleShorts `POST :8765/api/make` | `{topic/brief, language, style, …}` → `job id`; poll `GET /api/jobs/{id}` (Wait 10–15 s + If loop, timeout 15 min) → `GET /files/{id}/short.mp4` download |
| 6B | HTTP — Modal `POST /jobs` → poll / download | Wan 2.2 5B, 704×1280, 24 fps, 5 s (×2 for 10 s); poll every 15–20 s, timeout 45 min; download MP4(s) + `gpu_seconds` |
| 6C | Local file trigger / folder poll | New `.mp4/.mov` in `inbox/` → normalize + caption |
| 7 | Execute Command — ffmpeg finalize + QC | Normalize to 1080×1920 9:16, H.264 yuv420p 30 fps, AAC 44.1/48 kHz, faststart, ≤25 Mbps, ≤300 MB; safe-zone crop; loudness; stitch 2 clips (Engine B) or add CC0 music (B/C); ffprobe QC gate |
| 8 | HTTP — Upload to Supabase Storage | Public bucket → URL (`reels/YYYY-MM/<requestId>.mp4`); 24 h auto-delete / cleanup |
| 9 | Telegram — Preview | Video + caption + hashtags + **Approve / Reject** URL buttons (Wait resume URLs) |
| 10 | Wait — Approval | Resume on webhook call; 24 h timeout = reject. (`auto_post` skips 9–10) |
| 11 | If — Approved? | Reject → log attempt + credits; offer re-roll (max 2); stop. Approve → continue |
| 12 | HTTP — IG create container | `POST graph.instagram.com/v27.0/{IG_ID}/media` form: `media_type=REELS`, `video_url`, `caption`, `share_to_feed=true`, `is_ai_generated=true`, `thumb_offset=0` |
| 13 | Wait 30 s + HTTP + If loop | `GET /{container_id}?fields=status_code` until `FINISHED` (max ~10 tries); `ERROR/EXPIRED` → alert, one fresh retry |
| 14 | HTTP — IG publish | `POST /{IG_ID}/media_publish` `creation_id` (with duplicate-post check on `requestId` in Data Table) |
| 15 | HTTP — Verify + Data Tables | `GET /{media_id}?fields=permalink`; append `reels_log` (engine, requestId, GPU-sec/credits, attempts, permalink); update month usage; Telegram link |
| 16 | Execute Command — Cleanup | Delete temp files, old storage objects |

Error workflow: **Error Trigger** → Telegram/email with failed node + message.

### W2 — `02-refresh-ig-token.json` (monthly)
`GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=…` → save new 60-day token in `config` Data Table (token must be ≥ 24 h old).

### W3 — `03-health-check.json` (weekly)
Check IG `/me`, publishing limit, local renderer `/api/doctor` (PurffleShorts), Ollama/Gemini key, Supabase reachability; alert only on failure.

---

## 6. Resource budget on your Mac

| Component | RAM | Disk | Notes |
|---|---|---|---|
| Docker + n8n | ~0.3–0.8 GB | ~1 GB | `docker compose up -d`; restart policy `unless-stopped` |
| Engine A renderer (PurffleShorts / MoneyPrinterTurbo) | ~1–3 GB peak during ffmpeg render | ~1–3 GB app/cache + temporary clips | Delete temp per run; 1–3 min per reel on M4 CPU |
| Engine B | ~0 on Mac (runs on Modal) | negligible | Only HTTP polling + small temp MP4 download |
| **Total** | **well under 16 GB** | **keep ≥10 GB free of your 36 GB** | Don’t install local video models |

**Mac sleep:** scheduled runs need the Mac awake — keep it plugged in, prevent sleep when on power (or run jobs on demand). If you later want 24/7 unattended, the same stack moves to a free Oracle Cloud Always Free VM.

---

## 7. Failure handling

| Failure | Behaviour |
|---|---|
| Gemini down / quota | Template fallback (raw prompt as brief + simple caption/hashtags); pipeline continues |
| Engine A renderer fails/times out | Retry once; if still failing → alert, stop; optionally switch request to Engine B or C |
| Engine B job failed/timeout | Retry once; alert; no post; credits logged |
| Credit guard hit (est. $25) | Engine B stops (switch to Engine A or manual); Engine A unaffected |
| ffmpeg / QC fails | Stop before storage/IG; keep raw clips; alert |
| Storage upload fails | Retry 2× with backoff; stop |
| Reject / re-roll | Log attempt; re-roll up to 2 (Engine A: free; Engine B: counts to guard) |
| Approval timeout 24 h | Treat as reject; notify |
| IG container `ERROR`/`EXPIRED` | Alert; don’t publish; one fresh container retry |
| IG publish 4xx/5xx | Retry once on 5xx/rate-limit; never double-post (check `reels_log` + set “publishing” marker first) |
| Token expired | Weekly health check warns early; W2 refresh prevents |

---

## 8. Setup checklist (all free)

1. **Instagram** account switched to **Professional** (Business/Creator); Meta developer app (free, Business type) → Instagram product → long-lived token (`IGAA…`) + `IG_USER_ID` (`GET /me?fields=user_id,username`).
2. **Google AI Studio** free API key (Gemini text).
3. **Stock footage** requires no credentials. Existing Pexels or Pixabay keys remain optional.
4. **Telegram bot** token from @BotFather + your chat ID.
5. **Free HTTPS tunnel** for n8n webhooks on the Mac: Tailscale Funnel (stable URL, free plan) or Cloudflare Tunnel.
6. **Supabase** free project + public bucket (no card; or Cloudflare R2 free with card).
7. **n8n** via Docker Compose on the Mac (`docker compose up -d`) + local engine container (PurffleShorts or MoneyPrinterTurbo); `ffmpeg` already installed.
8. **Optional Engine B:** Modal account (Starter, free) → `pip install modal` → `modal token new` → deploy `modal/reel_gen.py`; set workspace budget `$30`.
9. **Music:** CC0 tracks folder (or PurffleShorts built-in library / Engine A BGM).

---

## 9. Build order (after you approve)

| Phase | Deliverable | Test / exit criteria |
|---|---|---|
| 1 | Docker Compose (n8n + Engine A renderer) + folders + config; benchmark PurffleShorts vs MoneyPrinterTurbo if needed | Render 1 real reel from a prompt on your Mac; record time, RAM, disk; pick winner |
| 2 | Main workflow **dry-run**: prompt → Gemini → Engine A render → ffmpeg finalize/QC → Supabase URL → Telegram preview | Approve + Reject path works from phone; reject re-rolls |
| 3 | Instagram publish + duplicate safety + token refresh + health check | Trial Reel / test account: container `FINISHED` → published → permalink logged |
| 4 | Engine C folder upload mode + (optional) **Engine B** Modal Wan 2.2 generator + real GPU-sec credit guard + alerts | Benchmark 1 clip on L4 (time, GPU-sec, credits, quality); simulate guard hit; folder drop publishes |
| 5 | Polish + handover: README/SETUP, credentials fill, run 1 live reel | End-to-end live reel from your prompt |

---

## 10. Decisions I need before building

**Defaults I’ll assume if you say “go”:**
- **Mac only** (no Oracle VM) · **Engine A default** (PurffleShorts) + optional Engine B (Modal/Wan 2.2) + Engine C upload mode
- 16:9? No — **9:16 1080×1920** · **Telegram approval** with Approve/Reject + 2 re-rolls · **Supabase Storage** (no card) · **Gemini free tier** · Form + Webhook triggers

1. **Engine A repo:** **PurffleShorts** (API-first, n8n recipe, Indic languages) *(recommended)* or **MoneyPrinterTurbo** (150k★, most mature)? Or “try both in Phase 1 and keep the winner”?
2. **Engine B** (true AI-generated footage via Modal free credits): set it up now, or ship Engine A first and add Engine B in Phase 4?
3. **Instagram:** is the account already **Professional**? Is a Facebook Page linked to it?
4. **Approval:** Telegram bot with Approve/Reject buttons OK, or do you want auto-post with no gate?
5. **Language / voice:** English default? Any Hindi/Telugu/Tamil preference for script + voice?
6. **Default reel length (Engine A):** 15–35 s faceless reel (stock + voice) vs 30 s? For Engine B: 5 s or 10 s (two clips)?
7. **Trigger:** n8n Form + Webhook by default, add Telegram bot prompt later?

---

## 11. Risks and guardrails

- **Free tiers change.** Modal Starter $30/month included compute is current as of Dec 2026 (effective Sep 1, 2026); Gemini free quotas and Pexels/Pixabay rate limits can shift. Mitigation: Engine A needs no GPU credits; Gemini has template fallback; Engine C needs nothing; guard stops Engine B before $30.
- **Faceless ≠ generative cinema.** Engine A produces stock-footage + AI script/voice/caption reels (the popular faceless format), not Sora-style generated footage. Engine B gives real generated clips (open-model quality, slower).
- **PurffleShorts is young (157★).** Its n8n REST API fits best; MoneyPrinterTurbo (150k★) is the mature fallback — both MIT, swapped easily. Verify output quality/spec on a real render in Phase 1.
- **Edge TTS is free but unofficial.** Occasional rate limits; Engine A falls back to another voice/engine; no key required.
- **No local video model on this Mac.** 16 GB RAM / 36 GB free disk rules it out; that’s why Engine B runs on Modal.
- **Mac sleep/offline** pauses schedules and tunnels — keep awake during runs.
- **Token expiry 60 days** — W2 keeps it fresh.
- **Licensing/safety** — free stock licenses (Pexels/Pixabay) allow commercial reuse; avoid copyrighted characters/music/brands and real people’s likeness; set `is_ai_generated=true` on every post.
- **Storage retention** — Supabase objects deleted after publish / 24 h; avoids old drafts staying public (unlike catbox in the folder repo).
- **No paid escape hatch needed**, but if you ever want faster/higher-quality generative video, the pipeline’s provider switch can drop in a paid API (e.g., Replicate `prunaai/p-video` ≈ ₹22 per 10 s reel) without touching approval/publishing.
