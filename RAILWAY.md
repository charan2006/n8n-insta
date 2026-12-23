# Reel Factory · Railway operations

## Daily use from a phone

Open the private Telegram bot. **08:00 IST** starts the morning show. The evening show renders at **18:30 IST** and releases approved videos at **19:00 IST**. Instagram processing takes additional time. Tap **Post to Instagram** or **Post now instead** to publish the exact reviewed file immediately. A dated approval schedules it. **Reject** or no decision within 90 minutes prevents publication of that preview. If a publish result is uncertain, check Instagram before submitting the topic again.

### Creator Hour · every hour at :30 IST

Starting 23 Dec 2026 at 13:30 IST, the worker makes an original Instagram tip for each hour, including overnight. Each private **Schedule** button applies to that video only. Approve before its displayed time; a rejection or missed deadline skips the slot. `/week` shows prepared slots and their current decisions.

The hourly `/expire` wake fills the next four slots, gradually extending the lead to eleven hours in the evening for overnight approvals. A dated `script-hour-YYYYMMDD-HH30` key prevents duplicates across uploads, generation and retries. Each reviewed master has a digest and its own Supabase release wake. At 18:30 the evening wake checks for the approved hourly release before starting a new evening render. The morning show, Inside Out, stories and Chintu & Bot keep their own keys.

`cloud/creator_hour.py` supplies four launch walkthroughs, four worked examples and then rotating Gemini briefs that exclude recent titles. `cloud/gold_stage.py` and `cloud/gold_render.py` create the illustrated phone, moving type, Hindi narration, highlighted Roman Hindi captions, music and effects. If a manually submitted master or script already reserves a slot, the hourly generator skips it. Launch masters can be rendered with `python /show/gold_render.py 1 2 3 4` from the mounted work directory with the same Docker environment as the stories below. Use `--preview` for contact sheets. `python3 scripts/creator_export.py` checks and packages the originals; `--review "$HOST"` also submits them for the four private decisions.

### Inside Out · 11:45 IST daily

The Dec 23–29 launch consists of seven new sound experiments. Each uses the cel-shaded studio from the separate music-box demo, eight camera sequences, Hindi narration and highlighted Roman Hindi captions. The English SRT is a separate file. The shared performance score synchronizes strikes, graphics and audio. The launch masters are rendered at 1080×1920. The memory-limited worker renders the scene at 540×960 and scales it to 1080×1920 for encoding.

From Dec 29 at 20:45 IST the hourly maintenance wake prepares the next day's 11:45 episode. The director cycles seven physical models through different sets; Gemini writes new questions and lines with recent episodes and model-specific facts as constraints. Before a review has been sent, failures can retry on overnight and morning maintenance wakes. The job key `script-inside-YYYY-MM-DD` covers exactly one slot. Approve the private Telegram card before 11:45 IST. Unanswered and rejected cards do not publish. The reserved script wake and hourly check both route through the same timed release gate. The 3 PM story is prepared after that check.

Run from the repository root with the renderer dependencies installed (`moderngl`, `numpy`, `Pillow`, `ffmpeg`, and the vendored purffle package). For voice recording use the same Python environment as the other cloud voice passes. For previews and rendering use desktop GL on macOS or EGL on Linux. Example for episode 1:

```sh
export PYTHONPATH=vendor/purffle-shorts
python3 scripts/inside_export.py voice 1
python3 scripts/inside_export.py preview 1
python3 scripts/inside_export.py render 1
python3 scripts/inside_export.py review 1 --domain "$HOST"
```

Files are under `data/work/inside/<episode>/`. The review command checks the episode date, title, spoken script, subtitles and master format before upload. An operator can withdraw an undecided generic master through `/withdraw-master` using its exact job ID and Telegram message ID. Withdrawal cannot modify approved content.

### Three O'Clock Stories · 15:00 IST daily

An independent, approval-only anthology, starting December 23, 2026. Each episode has a self-contained story, a new cast, Hindi voiceover, English captions and a closing question. The first seven episodes have hand-directed blocking. Future days use the configured Gemini model for a seven-shot screenplay, with a rotating brief, a recent-cast exclusion list and a new visual seed. The renderer draws the actors, props, sets, cuts and captions locally in the cloud worker. No external video-generation subscription is needed.

**Private Telegram examples**

```text
/story A grandmother enters her first race | comic
/reel How a kite stays in the air | 25 | explainer | swara | paper
/style neon
/styles
```

- `/story` and `/reel` request a private preview. Approving that preview posts immediately. `/style NAME` saves a one-use selection for the next custom video without an inline style. `/style auto` clears it. An inline style applies only to that request. `/draft` writes text only; it doesn't use up the style.
- `/script 1 | tomorrow 16:10 | The Last Bus | retro` followed by dialogue schedules exact spoken lines. `Narrator:`, `Chintu:`, `Bot:` and `Teacher:` are voice slots. The new director casts original characters. The title and time are editable before submitting.
- `/styles` lists the seven edit families: `cinema` (tracking and iris cuts), `comic` (impact frames and speed lines), `snow` (stepped motion and light fades), `masala` (crash zooms and confetti), `neon` (rain and light streaks), `paper` (layered silhouettes and wipes), `retro` (grain and shutters). Automatic custom generation avoids the six most recent edit selections. The 15:00 rotation uses all seven styles each week in a shuffled order after launch. Each new tutorial render varies the presenters and edit, too.

**Operations.** Supabase's existing hourly `reel-factory-expire` maintenance wake calls `/expire` at minute 15 UTC. Its 11:45 IST run queues a new episode, with catch-up checks at 12:45, 13:45 and 14:45. Each date has a single durable `script-story-YYYY-MM-DD` key. The worker creates a preview unless a master already occupies that date. A successful render reserves a `/script-release` wake for 15:00 with the standard retry window. This uses the `scripts` wake table documented below. The owner must approve the exact Telegram message before 15:00; rejection or expiry skips that day. A restart or duplicate request cannot replace an existing decision.

To export the launch week from the project root:

```sh
mkdir -p data/work/story-films
docker run --rm --memory=425m -v "$PWD/cloud:/show:ro" -v "$PWD/vendor/purffle-shorts:/src:ro" \
  -v "$PWD/scripts/story_export.py:/export.py:ro" -v "$PWD/data/work/story-films:/work" \
  -e PYTHONPATH=/src:/show -e OPENBLAS_NUM_THREADS=1 -e STUDIO3D_LOW_MEMORY=1 -e FPS=30 \
  -e LANGUAGE=hi --entrypoint python reel-factory-purffle:local -u /export.py
```

Append `--preview` for contact sheets, or episode numbers to render a subset. `python3 scripts/cloud.py "$HOST" story-review --day 2026-12-23` checks and uploads one launch master for its private decision. Omit the day to offer all seven before the first deadline. The morning, evening and Chintu slots use their own keys.

### Instagram drafts and weekly plan

- `/draft An old man gets his childhood kite back.` returns a scored English script, timed screen cues and an editable `/script` message with Hindi dialogue and English captions. The example time is a placeholder. Edit it and send the message back to request a render. Review the resulting video separately.
- `/week` reads the current seven-day IST calendar, including advance decisions and the independently scheduled comedy and custom Reels. **Scheduled** means already approved. **Review** means an open decision. **Day-of review** and **18:30 review** are projections. Use `/status` for published links.
- For a downloadable snapshot, run `python3 scripts/ig_export.py "$HOST"` (Pillow) for PNG and CSV, or `python3 scripts/cloud.py "$HOST" week` for JSON.

The pinned [Instagram Agent Skill](vendor/instagram-agent-skill/SOURCE.md) supplies `ig-reel` (26 formulas, hook scoring, beat timing), `ig-human` (copy cleanup and voice checks) and `ig-plan` (weekly editorial guidance). See [the December plan](INSTAGRAM-WEEK.md). The writing process uses the configured Gemini provider and receives no publishing credentials. The scores describe English copy, not predicted reach; speech and reactions determine the recorded duration. A draft has no approval buttons, wake or video. Only the separately submitted script enters the Studio3D pipeline.

To reproduce the study demo from the project root with the existing local renderer:

```sh
mkdir -p data/work/ig-demo
docker run --rm -v "$PWD/cloud:/show:ro" -v "$PWD/vendor:/vendor:ro" \
  -v "$PWD/scripts/ig_demo.py:/ig_demo.py:ro" -v "$PWD/data/work/ig-demo:/work" \
  -e PYTHONPATH=/vendor/purffle-shorts:/show -e FPS=30 -e LANGUAGE=hi \
  -e OPENBLAS_NUM_THREADS=1 -e LP_NUM_THREADS=2 -e STUDIO3D_LOW_MEMORY=1 \
  --entrypoint python reel-factory-purffle:local -u /ig_demo.py
```

Add `--preview` after `/ig_demo.py` for a storyboard. `python3 scripts/cloud.py "$HOST" demo-review --day YYYY-MM-DD` sends the checked master to private Telegram review for 17:00 IST. The authenticated `/script-preview` upload rechecks the digest and format, reserves the script wake, and deduplicates the same master across dates. An expired or rejected card cannot be reused.

### Custom scripts

Send `/script PART | WHEN | TITLE` on the first line of a Telegram message, then the exact spoken script below it. For example:

```text
/script 3/7 | tomorrow 17:07 | The Deadline
Chintu: बॉट, असाइनमेंट हो गया? | Bot, is my assignment ready?
Bot: Yes. I also submitted it under my name.
Chintu: My deadline is in five minutes!
```

- One command in a message queues an individual render. `3` and `3/7` are both valid. Each submission has its own review card. Telegram retries of the same update are deduplicated.
- Use `today`, `tomorrow` or `YYYY-MM-DD` followed by a time in IST. A time alone means today. Allow enough time for rendering, queuing and review. The card expires at the selected time. Even Part 1 waits for its specified time. **Schedule** approves the reviewed file; rejection or no response skips it.
- Provide an English title (55 characters max) and up to 90 spoken words in 18 lines, capped at three words per second. Aim for 55–70 words per 30s. Plain lines are narration. Hindi in Devanagari gets automatic English subtitles unless supplied after `|`. English uses the submitted wording. The default is exactly 30s. Append `| comic | 25s` for a specific style and duration (15s–60s). Very long speech can fail the timing check; shorten it and resubmit.
- The worker stores the script and release time on its persistent volume. It registers just the Unix minute in the service-only Supabase `reel_factory_wakes` table before sending the preview. Run `python3 scripts/cloud_schedule.py scripts --domain "$HOST"` once to install the table and `reel-factory-scripts` job. The database checks locally each minute; `/script-release` wakes Railway only at reserved times and 2, 5 and 15 minutes later. The worker checks approval, time and file hash. Expired jobs cannot enter the publication queue.

#### Bulk import

Paste 2–30 commands in one message, each starting a new line, or send a UTF-8 `.txt` document (up to 256 KiB, 8192 characters per command). `/help` supplies examples with upcoming dates. See the [sample batch](README.md#schedule-your-own-script-from-telegram).

The preview lists every episode, IST slot, title, style, duration and any errors. **Edit** closes the draft and returns a TXT to correct and upload. **Cancel** discards it. **Approve All** requires every command to pass, rechecks reservations and commits the complete queue in one transaction. Relative dates are fixed when imported. Existing episode numbers in an active numbered run and existing slots are protected. Rendering runs in the background within a rolling 72-hour window. Every finished video needs its own approval.

#### Directed scenes and artwork

See [the example screenplay](scripts/ensemble_demo.txt). Use `[CAST]` to define speakers and appearances, `[SCENE]` with `[00:03]` or `[00:03–00:06]` for shots and actions, then `[DIALOGUE]` with `Name (to Other): words`. Only labelled lines are spoken in a directed script. Narration is off camera unless the cast specifies a visible narrator. The director uses 2–4 second shots at 1080×1920, 30 fps. Voice timing drives word highlights and mouth movement; translated words are paced across the spoken line.

For original characters, the worker searches Openverse for public-domain illustrations. Only a generic role keyword is sent. The renderer checks metadata, resolution, detail, contrast and silhouette, then caches selected cutouts (12 MB total). Unmatched original roles use local jointed illustrations. For custom art, attach a transparent PNG as a file captioned `/actor NAME`. A four-pose horizontal strip (listening, small mouth, open mouth, reaction) gives more precise mouth animation than a single standing portrait.

Three reviewed [CC0](https://creativecommons.org/publicdomain/zero/1.0/) illustrations discovered via Openverse are bundled with hand-placed animation joints: [blue wizard](https://www.rawpixel.com/image/7118835/png-sticker-public-domain), [brown owl](https://www.rawpixel.com/image/10093095/png-people-cartoon) and [orange robot](https://www.rawpixel.com/image/6727533/png-sticker-tape). The renderer moves their eyes, mouths and limbs using the dialogue timing and action cues. Try [The Last Star](scripts/storybook_demo.txt) for a full example. `metadata.json` records the image sources.

Recognizable Marvel roles require supplied artwork. When a design is unavailable, the private preview shows an original cast proposal. **Use original cast** (or **Approve All · original cast** for a batch) accepts the listed new designs and name changes in the title, spoken lines, subtitles and directions. Cancel leaves nothing queued for that proposal. The original slot, episode number, style, duration and separate video approval are preserved. A cast choice cannot approve a publication.

`/marvel` shows the persistent rendering switch. `/marvel pause` holds unfinished Marvel scripts; `/marvel resume` allows new submissions only. Old paused jobs stay paused. Previously offered or approved masters retain their individual deadlines and decisions. Reject any unwanted existing previews before submitting replacements.

For low disk space, provision a **private** Supabase bucket named `reel-factory-private` in the service project. The worker verifies the remote SHA-256 before offloading a local review master, then verifies it again on retrieval before approved publication. Terminal copies are cleaned up during hourly maintenance.

### Evening series

AI Day Rescue turns a spoken list of errands into a timed plan, adapts to a delay, asks for help and protects a surprise. The visual reference was [this Reel](https://www.instagram.com/reel/DhHsGgqptzX/): grid paper, kinetic typography, animated corrections and a presenter who changes poses. The story, voice, artwork and score are original.

`cloud/evenings.py` defines a separate twelve-concept rotation. Negative series numbers isolate its scripts in SQLite. The unique `evening-YYYY-MM-DD` job is prepared at 18:30. Early reviews are `early-YYYY-MM-DD`. An early approval or rejection consumes just that evening; an unanswered offer needs a fresh review at 18:30. The evening release requires an explicit decision for that date. If a regular review is approved after 19:00, it posts on approval within its window. Both shows use the same hash checks and publication recovery.

For an optional advance review of the first five evening masters, export with `--evening`, then before 18:30 on launch day run `python3 scripts/cloud.py "$HOST" evening-review --part 1` and repeat through 5. The private uploads are checked and sent individually to Telegram. Part 1 is today, Part 5 is four days later. Check `/status` for upcoming decisions.

**Advance review of the launch album:** Each separate reply to an album video shows the proposed Instagram caption and its date. **Approve & schedule** reserves that exact file for the stated date at 08:00 IST. Instagram processing takes additional time. **Reject** skips that slot. An unanswered advance offer expires after 90 minutes. The regular daily render then requests a new, separate approval on the day. `/status` shows upcoming decisions. Each video requires its own approval.

Operators can issue a launch offer with `python3 scripts/cloud.py "$HOST" advance --part 1 --message VIDEO_MESSAGE_ID` after exporting the five masters and sending the album to the configured private chat. Use each original Telegram video message ID with its matching part on the same day, before the first daily episode. Part 1 is tomorrow; Part 5 is five days from today. Railway retrieves the replied-to video from Telegram, checks it against the local master hash, and then enables the buttons. No public media URL is needed for review.

### Chintu & Bot

Episode 1 has **Post now** and **Reject**. The first card expires after 90 minutes or at the end of the launch day in India, whichever comes first. Episodes 2–7 have separate dated buttons for 5 PM IST on the following six days. Approve each before its stated slot. A rejection or expiry skips only that episode. Check `/status` for decisions and published links.

After deploying the worker, run on launch day:

```sh
python3 scripts/chintu_export.py --render-missing
python3 scripts/cloud_schedule.py chintu --domain "$HOST"
python3 scripts/cloud.py "$HOST" chintu-review
```

The operator uploads private, pre-rendered files to `/chintu-preview`. The first card fixes the launch date. To resume a partial upload use `chintu-review --day YYYY-MM-DD --part N` with the original launch date. The persistent keys `chintu-s1-p1` through `chintu-s1-p7` prevent duplicates. Each callback must come from the owner on the original Telegram message. Approval of Episode 1 queues it immediately. The other approved files wait on the Railway volume; no Mac, local poller or render is needed for publication.

Supabase `reel-factory-chintu` calls `/chintu-release` at 11:30 UTC (17:00 IST) with duplicate-safe wakes at 17:05 and 17:15 IST. The SQL date filter limits HTTP requests to the six release dates. The worker skips stale releases at 18:00 IST, verifies the reviewed hash before upload and shares the existing single-publish barrier. The comedy track has its own duration range and does not advance either tutorial calendar.

### Creator Circle rapid launch

**Creator Circle** is a separate seven-part 3D launch series. Every part is exactly 20 seconds, with Hindi narration and English burned-in captions, Instagram descriptions and Telegram copy. Approved parts release one every 30 minutes at **6:00, 6:30, 7:00, 7:30, 8:00, 8:30 and 9:00 PM IST**. The regular 18:30 evening preview and 19:00 evening release stay independent and keep running in parallel.

To send the seven launch masters for review on the day, run:

```sh
python3 scripts/cloud.py "$HOST" burst-review
```

Omit `--part` to upload all seven in order, or add `--part 1` through `--part 7` to send one at a time. Each video is checked locally, uploaded privately to Railway, checked again, and sent as its own Telegram card. Use **Approve**, **Reject**, or **Approve all pending** on any card. Every part requires an explicit decision before its own slot time. Rejected or expired parts are deleted and never published. Only approved files in `scheduled`/`ready` state are selected by `/burst-release`; each release rechecks the file hash and uses the same single-publish barrier as the daily shows.

The worker endpoints are authenticated with the control token for `/burst-preview` and the cron token for `/burst-release`. The Supabase job `reel-factory-burst` polls every five minutes from 12:00 to 16:55 UTC (5:30–10:25 PM IST) and posts only a part whose approved slot is due. Enable it on an existing deployment with `python3 scripts/cloud_schedule.py burst --domain "$HOST"`. `disable` removes it together with the morning and evening jobs. `burst-retime --day YYYY-MM-DD` moves today's pending rapid parts to the current 6 PM schedule and refreshes their Telegram cards. Jobs use `burst-YYYY-MM-DD-pN` keys and `scheduled_at` in the shared SQLite queue, which is migrated automatically on restart.

### Series format

The scheduled show is a five-part no-code AI tutorial. Each 15–20 second part has a question, a prompt you can copy, an example answer and a choice or next step. Two original 3D presenters share a Hindi conversation with animated expressions and gestures. The characters react to the dialogue; questions invite viewers to respond in Instagram comments. These are standard MP4 videos, not clickable polls.

| Five-day run | Concept | Editing treatment |
|---|---|---|
| 1 | AI Trip Club: one chat plans a Jaipur weekend | Travel postcard, illustrated skyline, animated luggage and map props |
| 2 | AI Kitchen: turn a short ingredient list into dinner for four | Market awning, green and orange, sliding shopping cards |
| 3 | Inbox Rescue: messy notes to a polished reply | Lavender desktop windows |
| 4 | Pet Radio: write a funny pet radio show | Neon arcade, retro grid and shutter cuts |
| 5 | Study Buddy: practise, quiz and review | Ruled notebook and taped notes |
| 6 | Pocket Studio: plan a short phone video | Film-strip framing and cinema transitions |
| 7 | Wish Factory: make a birthday treasure hunt | Balloons and falling confetti |
| 8 | AI Job Lab: rehearse a job interview | Newsroom, ticker and sliding prompt panels |
| 9 | Smart Cart: compare grocery prices | Receipts, checkboxes and barcode graphics |
| 10 | Mystery Club: solve a detective game | Pinboard, clues and magnifying glass |
| 11 | Speak Easy: practise a café conversation | Hanging lights and highlighted lettering |
| 12 | Sunday Club: plan a day with friends | Park skyline and rising cards |

`cloud/episodes.py` contains two edited launch scripts and a rotating set of twelve concepts. Gemini plans later series five scripts at a time. A completed plan is saved in the `series` table on the Railway volume. A new video is rendered daily, not five uploads at once. Each delivered daily preview consumes its episode, including one rejected or left to expire. A failed render does not advance the story. A manual topic never advances it. After five previews, a new concept, set, palette and score start. `scripts/test_cloud.py` checks rotation, calendar boundaries and approval handling.

Visual references: [Ordinary Folk's Gemini motion study](https://www.ordinaryfolk.co/project/gemini) for meaningful animated type, [Salsa](https://www.ordinaryfolk.co/project/google-doodle-salsa) for rhythmic character interactions, and the original reference Reel for highlighted captions. Models, typography layouts, dialogue, motion, and background score are created for this project.

- `/status` — show recent jobs, deadlines and published links.
- `/reel How does wireless charging work?` — queue a custom topic in English or Hindi.
- `/reel How does wireless charging work? | 30 | explainer | swara` — optional duration (15–60 seconds), style and voice. Styles: `explainer`, `facts`, `story`, `listicle`, `myth`, `quiz`, `motivational`. Voices: `madhur` or `swara`. The duration is a target; spoken length varies.

## Where the work happens

```text
Supabase Cron (GMT) → authenticated /daily → Railway studio3d
Telegram /reel     → verified /telegram   ↗       │
                                          persistent SQLite queue
                                                  ↓
                          Gemini → Edge Hindi voice → 3D + FFmpeg → QC
                                                  ↓
                                   private Telegram video + caption
                                                  ↓
                    reject / expiry → stop   approve → verify file hash
                                                  ↓
                                    Supabase temporary public object
                                                  ↓
                                     Instagram → Telegram permalink
```

The Railway path uses one Python worker, **one replica** and a persistent `/state` volume. The local n8n editor, form and Mac Docker services are optional alternatives. Never start the local production poller while the webhook is registered. Port 8080 exposes the worker, not the Studio editor. Only `GET /health` is anonymous.

- Supabase `reel-factory-daily` wakes Railway at 02:30 UTC, with a second wake at 02:40 for cold starts. Both use the same `daily-YYYY-MM-DD` primary key based on IST. If another Reel is waiting, the daily request queues behind it.
- `reel-factory-evening` wakes `/evening` at 13:00 and 13:30 UTC, each with a duplicate-safe ten-minute retry. To add it to an existing deployment, use `python3 scripts/cloud_schedule.py evening --domain "$HOST"`.
- `reel-factory-expire` checks stale jobs hourly at minute 15 UTC. Each callback checks its own deadline even if cleanup has not run.
- `reel-factory-burst` polls `/burst-release` every five minutes from 12:00 to 16:55 UTC. Unapproved, rejected or expired rapid parts are never selected.
- The worker stores a file hash, caption, Telegram message, decision, Instagram container and media IDs in `/state/jobs.sqlite`. Only the configured private Telegram account can approve its own preview. The worker checks the file hash again before upload. The renderer child receives only rendering settings and the Gemini key.
- Pending approvals survive restarts. A restart while rendering marks the job interrupted. An approved job can resume before `media_publish`. If publication was already attempted, the worker flags it as uncertain instead of repeating the request. Check the account and the Supabase bucket for an abandoned upload. Confirmed posts, rejected previews and expired files are removed from the volume. Download important videos from Telegram before deleting the chat.

## Billing and recovery

Check [Railway usage](https://railway.com/dashboard) and the [current Free plan terms](https://docs.railway.com/pricing/free-trial). New workspaces can start on a 30-day trial with $5 in one-time credit. **At trial end or credit exhaustion, select Free on the [Plans page](https://railway.com/workspace/plans) and redeploy the existing service if it stops.** Keep the volume. Free services may sleep; Supabase and Telegram can wake them. Usage, temporary service limits, or expired Meta credentials can interrupt delivery. No Mac needs to run for these services. Renew Facebook Login through Meta, then replace `IG_ACCESS_TOKEN` in Railway and deploy while idle.

Pause one or both schedules in Supabase Dashboard → Cron by deactivating `reel-factory-daily` and/or `reel-factory-evening`. Leave expiry cleanup enabled. A backup of the volume and separately recovered service secrets are required to restore a lost instance. Before reactivating the bot on a new instance, reconcile any in-flight publication.

## Provision a new deployment

For operators only. Use an account with access to the intended Railway workspace, Supabase project and Telegram bot. Set up `.env` as in [SETUP.md](SETUP.md). Use Python 3.11+, Node/npm and the CLIs below. Source deployments upload only the allowlisted build files.

1. Run `npx --yes @railway/cli login` and `npx --yes supabase@latest login`. Create or link the Railway project, add an empty `studio3d` service, mount a 0.5 GB volume at `/state`, and assign a Railway-provided domain targeting port 8080. Set limits of 1 vCPU and 0.5 GB RAM. Keep one replica. Set `HOST` to the exact generated service hostname with no `https://` prefix.
2. Generate **three different** long random URL-safe strings and keep them in a password manager. Store them locally in files `data/cloud-control.key`, `data/cloud-cron.key` and `data/cloud-webhook.key` with mode 0600. Set Railway variables `CONTROL_TOKEN`, `CRON_TOKEN` and `WEBHOOK_TOKEN` to the corresponding values. In Supabase Vault create `reel_factory_cron` with only the cron token. Enable `pg_cron` and `pg_net` on the same project. No token belongs in Git or in an HTTP URL.
3. Set `REEL_MODE=staging`, `PORT=8080`, `GEMINI_API_KEY`, `LLM_MODEL` (the value of `GEMINI_MODEL`), `GEMINI_FALLBACK_MODEL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `IG_GRAPH_HOST`, `IG_GRAPH_VERSION`, `IG_USER_ID`, `IG_ACCESS_TOKEN`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` and `SUPABASE_BUCKET` as Railway service variables. Optionally set `WATERMARK`. Keep the local stack running during staging.

   ```sh
   python3 scripts/railway_deploy.py
   python3 scripts/cloud.py "$HOST" preflight
   python3 scripts/cloud.py "$HOST" test --topic 'How do headphones reduce background noise?' --duration 30
   python3 scripts/cloud.py "$HOST" status --id TEST_ID
   python3 scripts/cloud_schedule.py check --domain "$HOST"
   python3 scripts/cloud_schedule.py response --id REQUEST_ID
   ```

   Substitute returned IDs. Confirm `tested` and HTTP 200. Staging cannot publish. The latest successful test MP4 can be offered for approval after cutover.

4. Switch `REEL_MODE` to `live` and deploy. Verify `live: true` and the intended account. Between jobs, verify the Mac queue is empty and no preview is pending. Stop local Docker before registering the webhook. Schedule only once and avoid switching during the 08:00–08:10 IST wake window.

   ```sh
   python3 scripts/cloud.py "$HOST" status
   python3 scripts/cloud.py "$HOST" preflight
   test ! -e data/state/reel.lock && docker compose stop
   python3 scripts/cloud.py "$HOST" attach
   python3 scripts/cloud_schedule.py enable --domain "$HOST"
   python3 scripts/cloud_schedule.py status
   python3 scripts/cloud.py "$HOST" review-test --id TEST_ID
   ```

5. Confirm `/status` works from Telegram. Reject a preview to test cleanup, then check the first intentionally approved post and its Instagram link. Verify the next scheduled start with the Mac off. Test the authorization and restart logic offline using `python3 scripts/test_cloud.py` (requires `requests`).

**Rollback:** Disable scheduling with `python3 scripts/cloud_schedule.py disable`, resolve any pending review or uncertain publish, run `python3 scripts/cloud.py "$HOST" detach`, and stop the Railway deployment. Check whether today's generation already ran before enabling the alternative local schedule. Preserve the Railway volume and local n8n volume. Run `docker compose up -d` only after the webhook has been removed.
