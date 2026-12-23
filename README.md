# Reel Factory · AI tutorials and animated comedy

Two independent **15–20 second** tutorials a day show people how to use AI without coding. In each five-part story the next prompt builds on the previous result. Dialogue is in Hindi, with English prompts, examples, captions and private Telegram reviews.

| IST | Launch story | Treatment |
| --- | --- | --- |
| 8:00 AM | AI Trip Club: plan a weekend trip | Niko and Tara, animated 3D travel postcards |
| 5:00 PM | Chintu & Bot: seven CS student sketches | 3D character comedy, Hindi dialogue and English punchlines. Episode 1 posts on approval. |
| 7:00 PM | AI Day Rescue: turn a dictated note into a plan and handle a late start | Mira, illustrated motion graphics, live checklists and animated corrections |

Morning generation starts at 8 AM unless a decision is already on file. Evening generation starts at 6:30 PM for the 7 PM slot. Topics and art direction rotate after five episodes per show. Manual topics are separate.

**Each Reel needs your Telegram approval.** “Post to Instagram” or “Post now instead” starts publication now. A dated Approve button reserves just that video for its listed date. Reject skips the part. An expired button cannot publish. See [advance review](RAILWAY.md#daily-use-from-a-phone) for timing.

### Chintu & Bot

**AI Wrapped**, **Make It Shorter**, **The 2 a.m. Genius**, **Say It Properly**, **Confidently Wrong**, **The Interview** and **No AI Day** run 20–25 seconds each. Chintu wears orange headphones and a varsity jacket. Bot has a speaking LED face and a hovering body. The sketches use audio-driven mouth movement, reaction shots, animated props, English subtitles, and an on-screen follow request so the dialogue ends on the joke.

```sh
python3 scripts/chintu_export.py --render-missing
```

Requires the local Docker renderer and FFmpeg described below. The export decodes each master, checks the script, spoken-line subtitles, hash, format and duration, then packages the seven MP4s, SRTs, contact sheets, checksums, Instagram copy and schedule in `data/out/Chintu-and-Bot.zip`. Use `--launch YYYY-MM-DD` to reproduce the original schedule when repackaging. See [cloud launch](RAILWAY.md#chintu--bot) for approvals.

### Creator Circle rapid series

For launch bursts, **Creator Circle** is a separate seven-part Studio3D track. Each episode is 20.0 seconds, with Hindi dialogue, English burned-in captions and English Instagram copy, and releases every 30 minutes from 6:00 PM to 9:00 PM IST. It meets the same Telegram approval gate as the daily shows: only preview cards approved before their own deadline can enter the release queue. The regular 8 AM morning and 6:30 PM/7 PM evening shows keep their own calendars and are not skipped.

```sh
python3 scripts/burst_export.py
```

The export checks all seven masters and creates `data/out/Creator-Circle.zip` with MP4s, English subtitles, Instagram captions, the release schedule and a storyboard.

## Cloud operation

With the [Railway deployment](RAILWAY.md), Supabase Cron triggers Studio3D. Send `/reel How do noise-cancelling headphones work?` to your Telegram bot for a custom topic. Approve or reject from your phone. The computer can be powered off. Do not start local n8n while the cloud workflow owns the bot.

### Schedule your own script from Telegram

Send one `/script` for an individual video, paste up to 30 commands together, or attach a UTF-8 `.txt` file. Type `/help` for bulk examples or `/script` for scene syntax.

```text
/script 1/30 | tomorrow 16:10 | Deadline Panic | comic | 30s
Chintu: Did you finish my assignment?
Bot: Yes. I put my name on it.

/script 2/30 | tomorrow 17:15 | The Missing Page | cinema
Chintu: Where did you put my name?
Bot: On the second page.
```

Review the batch summary in IST. **Edit** returns the text as a file, **Cancel** discards the draft, and **Approve All** reserves the slots for generation. Each rendered video still needs **Schedule** before its own deadline. [Times, artwork, voices and limits](RAILWAY.md#custom-scripts).

Start with **AI Trip Club**: choose a weekend destination, split the budget, map the route, check the facts and make a rainy-day backup. **AI Kitchen** follows in a new market-themed set. Later series include email help, study skills and creative games. `/status` shows the next part. Manual requests are separate from the daily series.

### Export the launch series locally

To make all five travel videos for review, use Docker, Python 3.11+ with Pillow and requests, and FFmpeg including ffprobe. The first series uses edited scripts and needs internet access for the Hindi voices. This command runs standalone render containers without starting the Telegram bot.

```sh
docker build -t reel-factory-purffle:local vendor/purffle-shorts
python3 scripts/series_export.py --render-missing
python3 scripts/series_export.py --evening --render-missing
```

Each export checks all five files, then creates `data/out/AI-Trip-Club.zip` or `data/out/AI-Day-Rescue.zip` with MP4s, English subtitles, Instagram captions and a visual storyboard. Completed work in `data/work/trip/` or `data/work/rescue/` is reused. Omit `--render-missing` to check and repackage existing masters.

Mira's editable artwork is in `cloud/mira.svg`. To update her animation layers after editing, install `resvg-py` and Pillow and run `python3 scripts/illustrate.py`. The PNG layers are included, so production needs no drawing tool or paid video service.

## Local n8n alternative

The optional Docker Compose workflow uses the earlier standalone tech-explainer format. The series scheduler and two-presenter renderer are in `cloud/`.

1. Follow [SETUP.md](SETUP.md) for the one-time install, credentials, and first live test.
2. Keep the Mac awake and Docker Desktop running. Open the [form](http://127.0.0.1:5678/form/reel-factory) or the [n8n execution history](http://127.0.0.1:5678/).
3. Find finished MP4s and quality reports in `data/out/`. The Telegram confirmation contains the Instagram link when available.

**Budget:** Designed for ₹0 recurring service fees within free quotas. Engine A uses Gemini for scripts and animation direction, Edge TTS for voice, local Mesa, Pillow and FFmpeg for rendering, and a temporary Supabase public object after approval.

**Animation:** Gemini directs a library of original 3D tech models. Studio3D renders each scene with perspective, animated parts, studio lighting, numbered chapters and highlighted captions timed to the Hindi voice. See `animation_engine` and `storyboard` in `data/purffle/output/<render>/metadata.json`.

**Local hosting:** Closing Terminal is fine. Keep Docker running and the Mac awake and online through posting. See the [hosting options](HOSTING.md#desktop-free-hosting-plan) or [Operations](SETUP.md#operations) for catch-up and pause controls.

## Verification

The local integration suite uses the actual n8n workflows and FFmpeg with simulated renderer, Telegram, Supabase and Instagram endpoints. It exercises approval, rejection, timeout, queued submissions and error handling. A live test requires the client’s accounts.

```sh
python3 scripts/mock_e2e.py --restore
```

Requires a built n8n image, `.env` initialized, and `ffmpeg` on the Mac. Uses separate Docker storage, port 15678, and local stub port 9999. Report: `data/work/mock-e2e-report.json`.

## Local maintenance

- `docker compose stop` / `docker compose up -d` — stop / start the local stack between jobs.
- `python3 scripts/manage.py doctor` — check readiness without posting.
- `python3 scripts/manage.py refresh` — refresh a valid long-lived Instagram Login token and reload n8n between jobs. Renew Facebook Login tokens through Meta.
- `python3 scripts/build-workflow.py` — regenerate both JSON files after editing the workflow generator. `bash scripts/import-workflows.sh` replaces the matching workflow IDs and publishes them.

The bundled [PurffleShorts renderer](vendor/purffle-shorts/README.md) includes its [MIT license](vendor/purffle-shorts/LICENSE), bilingual scripting, keyless media search and automatic Gemini model fallback. English subtitles follow each Hindi scene’s voice timing; the English words are paced within each scene.
