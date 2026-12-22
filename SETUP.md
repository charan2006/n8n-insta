# Client setup · Mac

For a server that runs while the Mac is offline, see [Architecture and 24/7 hosting](HOSTING.md).

## 1. Prepare the folder

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Compose 2.24.4+ and Python 3.10+. Start Docker. Unzip the project, open Terminal in the folder containing `docker-compose.yml`, then run:

```sh
python3 scripts/manage.py init
open -e .env
```

Initialization creates a private `.env` with a random renderer token. On subsequent runs it preserves your settings. Edit the file as plain text, one value per line. Keep it on the client’s machine. Use free-tier projects without paid billing.

## 2. Connect the accounts

| Service | What to put in `.env` |
|---|---|
| [Google AI Studio](https://aistudio.google.com/apikey) | `GEMINI_API_KEY`. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. If it fails, the renderer tries `GEMINI_FALLBACK_MODEL` (`gemini-3.1-flash-lite`) with the same key. Choose models available on the project's free tier; leave the fallback empty to disable it. |
| Animation | Runs locally. Leave `PEXELS_API_KEY=` and `PIXABAY_API_KEY=` empty. |
| [Telegram BotFather](https://t.me/BotFather) | Create a dedicated bot with `/newbot`. Save `TELEGRAM_BOT_TOKEN`, then send `/start` in the bot’s private chat. Run `python3 scripts/manage.py chat` and enter your numeric `TELEGRAM_CHAT_ID`. If empty, send `/start` again and rerun. Keep webhooks and other bot pollers disabled. |
| [Supabase](https://supabase.com/dashboard) | Create a Free project. Enter `SUPABASE_URL` (`https://PROJECT.supabase.co`) and the server-side legacy `service_role` JWT as `SUPABASE_SERVICE_KEY`. Leave `SUPABASE_BUCKET=reels`. |
| [Instagram API](https://developers.facebook.com/docs/instagram-platform/) | Enter the Professional account’s numeric `IG_USER_ID`, `IG_ACCESS_TOKEN`, and the matching `IG_GRAPH_HOST` below. |

**Instagram setup:** In Instagram, open **Account type and tools → Switch to professional account** and select Creator or Business. Use the account’s Instagram **user ID**, not its username, Page ID or app ID. Choose the matching login method:

- **Instagram Login:** `IG_GRAPH_HOST=graph.instagram.com`. No Facebook Page required. In Meta for Developers, create an Instagram API app with Instagram Login. Add the client’s account, accept the tester invitation if prompted, and authorize `instagram_business_basic` and `instagram_business_content_publish`. Generate a long-lived Instagram token in the app setup or exchange the short-lived token per Meta’s guide.
- **Facebook Login:** `IG_GRAPH_HOST=graph.facebook.com`. Use the Instagram account linked to the Facebook Page, with access to the Page and `instagram_basic` and `instagram_content_publish` permissions. Enter the Facebook Login token in `IG_ACCESS_TOKEN`. Confirm the account shown by `doctor` is the intended destination.

Development-mode access is limited to eligible app roles; serving unrelated accounts may require Meta approval.

## 3. Install and verify

Save `.env`, then run:

```sh
python3 scripts/manage.py bucket
bash scripts/install.sh
python3 scripts/manage.py doctor
```

The bucket command creates a dedicated public MP4 bucket or checks the existing one. It refuses to make a private bucket public. The installer builds both images, starts the renderer, and imports and publishes the two n8n workflows. First builds can take several minutes. Create the local owner account at [n8n](http://127.0.0.1:5678/) on first use.

For an **already installed** stack, apply credential changes with `docker compose up -d` while idle, then run the doctor. A plain restart does not reload `.env`.

## 4. First live test

1. Open [New Reel](http://127.0.0.1:5678/form/reel-factory). Try `How does GPS work without mobile data?` → Explainer → 20 → Male — Madhur.
2. Check the Hindi voice, English on-screen subtitles, animation, facts and English post text in Telegram. Tap **Reject** on the first test. Check that the preview is marked rejected and nothing appears on Instagram.
3. Submit again. When the client is ready for a real public post, tap **Post to Instagram**. Verify the confirmation link, the account, and playback on Instagram.

The form acknowledges submission immediately. The video usually arrives later. Only an approved file is uploaded to Supabase. After Instagram publishes, n8n attempts to delete that public copy. If publishing or cleanup fails, check Instagram before retrying and remove any leftover `reels/<request-id>.mp4` from the bucket once processing has ended.

## Operations

- Docker runs in the background. You can close Terminal. Enable **Start Docker Desktop when you sign in** in Docker Desktop settings. Keep the Mac awake, online and connected to power with the lid open. On a MacBook, **System Settings → Battery → Options → Prevent automatic sleeping on power adapter when the display is off** lets the display sleep while the Mac works.
- n8n starts one tech explainer daily at **08:00 Asia/Kolkata**. Rendering takes time before the Telegram preview arrives. A missed run can catch up later that day when n8n resumes. A dated file in `data/state` prevents duplicate daily attempts. Manual submissions are independent. If a daily attempt fails, resubmit via the form.
- `REEL_DAILY_ENABLED=false` pauses automatic generation; apply via `docker compose up -d` between jobs. The daily list cycles through 37 tech subjects with three alternating angles. Edit **Daily Tech Topic** in `scripts/build-workflow.py`, regenerate and reimport to customize. `REEL_DEFAULT_DURATION` sets the target length and `REEL_TTS_VOICE` selects Madhur or Swara.
- Set `REEL_APPROVAL_TIMEOUT_MIN` in `.env` to change the default 90 minutes. `REEL_WATERMARK=@yourhandle` adds optional branding. The bot only publishes after you tap **Post to Instagram** on that specific preview.
- If the Mac sleeps during Instagram processing and misses the deadline, n8n allows one two-minute recovery window to recheck the same approved video after waking. It does not resend the publish request. Keep the Mac awake through the confirmation for reliable posting.
- Check execution details in n8n. A handled failure sends a Telegram alert; a broken bot may prevent notifications. A Telegram 409 usually means a competing poller or webhook. For Gemini quota errors, wait for quota reset or select another free model.
- For Instagram Login, refresh a long-lived token before expiry, typically around day 50: `python3 scripts/manage.py refresh`. It must still be valid and at least 24 hours old. For Facebook Login, check expiration in Meta’s Access Token Debugger, renew via Meta, update `.env`, and run `docker compose up -d` between jobs.
- Local raw files, renders and QC reports remain in `data/work`, `data/purffle/output` and `data/out`. Archive or remove old media between jobs. Preserve `data/state`, `.env`, and Docker volume `reel-factory_n8n_home` (database and encryption key).
- The lock expires after 15 minutes without a heartbeat. For a stale lock after an interrupted job: `docker compose stop n8n`, `python3 scripts/manage.py unlock`, then `docker compose up -d n8n`.
- The editor and renderer bind to localhost. Only trusted administrators should edit workflows: this installation allows filesystem access and command execution for rendering.
