# Reel Factory · hosting and moving off the Mac

## Desktop-free hosting plan

Use the [Railway + Supabase runbook](RAILWAY.md) for the no-card deployment. The schedule starts generation at **08:00 Asia/Kolkata**; the preview arrives after rendering. Only **Post to Instagram** authorizes publication. Reject or no response within 90 minutes means no post.

### 1. Choose the host: no-card route first

The no-card option uses [Railway Free](https://docs.railway.com/pricing/free-trial) and the [Supabase scheduler](https://supabase.com/docs/guides/functions/schedule-functions). A lightweight Python worker replaces n8n on this path. The schedule runs outside Railway and can wake the service. The private Railway volume holds pending video and approval state. The alternative below keeps both Docker Compose containers, including the n8n editor, on an always-on VM.

**VM alternative:** [Oracle's verification FAQ](https://www.oracle.com/in/cloud/free/faq/) requires a credit card or qualifying debit card and excludes PIN-based, virtual, single-use and prepaid cards. The rest of this guide describes the VM path for an eligible account or another Linux provider.

Start with an **Oracle Cloud Always Free Ampere A1** Ubuntu VM if the home region has capacity. Target 2 OCPUs, 12 GB RAM and a 50 GB persistent boot disk, subject to the account's free allowance. Verify that compute, networking, storage and backups fit the free quotas before provisioning. Use a client-owned cloud account with MFA and billing alerts. The target is ₹0/month within free limits; free capacity and uninterrupted uptime are not guaranteed. If a client needs predictable availability, use a paid Linux VM with 4 vCPUs, 8 GB RAM and 50+ GB persistent disk instead.

Keep **both** n8n and PurffleShorts/Studio3D on the VM with Docker Engine and Compose. CPU rendering avoids GPU rental. No desktop app, public n8n editor, domain, home router forwarding or permanently open SSH connection is needed. The cloud provider's browser console is the recovery route. For optional manual topics and editor access from a phone, use a private VPN with an authenticated HTTPS proxy to `127.0.0.1:5678` restricted to the owner; set the n8n external editor/form URLs and secure cookies for that HTTPS address. Keep `8765` private. Daily Telegram approvals need no VPN.

### 2. Stage the server without touching live posting

- Upload the credential-free `Reel-Factory-Client.zip` to a private release location. From the cloud shell or server console, download and unpack it, install Docker Engine, Compose, Python and `unzip`, then run `python3 scripts/manage.py init`. Avoid any dependency on files served from the Mac.
- Provision the server's `.env` privately, with mode `0600`. Preserve the existing Facebook Login settings for `@techwithus2025`. Start with `REEL_DAILY_ENABLED=false`, `REEL_RENDER_TIMEOUT_MIN=45` and a **separate test bot** or mock endpoints. Never attach two pollers to the production bot.
- Build both images on the target CPU architecture. Use the existing Compose volume for n8n and persistent `data/` mounts. Verify write access for UID 1000, Docker startup at boot, and `restart: unless-stopped` on both services. Install the workflows and set up the n8n owner account privately.
- Render a 30-second and a 60-second example. Measure time, memory and MP4 size on the actual VM. Check Studio3D, Hindi voice, English text, 1080×1920 at 30 fps, Telegram delivery, rejection and timeout. If renders approach 45 minutes, resize the VM or adjust the timeout before switching over.

### 3. Make unattended operation recoverable

These are deployment tasks to complete before relying on the VM for client delivery:

| Failure | Planned response |
|---|---|
| VM, Docker or scheduler unavailable | Use an external missed-heartbeat monitor with a phone/email alert independent of n8n. Send distinct heartbeats for the daily start and preview; alert if neither a preview nor failure is recorded by 09:00 IST. |
| Renderer or API disruption | Check service health and retry temporary failures with bounded backoff. Preserve the daily request ID. Alert on exhausted retries or invalid credentials. |
| Restart during approval or publication | Persist request ID, file hash, Telegram message ID, decision, deadline, Instagram container ID and final media ID on disk. Resume only the same approved file. If approval cannot be verified, request it again. On an uncertain publish response, reconcile with Instagram before any retry; never blindly repeat `media_publish`. |
| Storage fills | Alert at 80% disk use. Prune completed work files after 7 days and archived MP4s after 30 days, subject to client retention needs. Exclude active jobs, state, credentials and databases. Check for abandoned Supabase uploads after processing has ended. |
| Lost disk or reclaimed VM | Take encrypted nightly off-host backups of consistent database snapshots, n8n encryption key, `data/state`, renderer history and pending media. Keep credentials separately recoverable. Restore to a clean VM with scheduling disabled and test before enabling the bot. |
| Meta token expires | Check access daily, record expiry where available, and notify the owner in advance. Facebook Login may require occasional Meta reauthorization via browser. Update the server secret and recreate n8n while idle. |

### 4. Cut over once

1. Pick a time between jobs, well away from 08:00 IST. Finish or reject any pending preview. Confirm the Mac queue is empty and `data/state/reel.lock` is absent.
2. Stop the Mac stack once and prevent it from restarting as a second scheduler. Transfer the final `data/state/` including daily markers and Telegram offsets. Preserve the renderer history if desired. If the desktop is already offline, keep it offline until its old deployment can be disabled; reconcile the day's last post and outstanding approvals before switching on the server.
3. Configure the production bot and account on the VM, run the [installation checks](#move-to-a-linux-vm-with-a-fresh-n8n-installation), and verify the account with `python3 scripts/manage.py doctor`. If today's run is already accounted for, retain its date marker. Enable `REEL_DAILY_ENABLED=true` and apply with `docker compose up -d`. Verify the next 08:00 IST trigger.
4. Keep the Mac off. Reject a cloud-generated test and confirm no upload. For the first approved Reel, verify one Instagram permalink, Telegram confirmation and removal of the temporary Supabase object. No test post without approval.

### 5. Acceptance and rollback

Handover after **two consecutive daily runs with the Mac off**, one successful approved publication, a rejection/timeout test, a VM reboot test, an external outage alert and a backup restore drill. A browser and Telegram should suffice for administration and approval. For rollback, stop the faulty server, restore the last known-good release and latest state on a replacement VM, reconcile any in-flight post, then enable one poller and scheduler. Keep the Mac out of the recovery path.

## What runs where on the Docker Compose alternative

```text
Docker host (Mac or Linux server)
  n8n :5678  ────────>  purffle :8765
   |  08:00 IST or form   |  Gemini API → text, storyboard, animation choices
   |                      |  Edge TTS → Hindi audio and word timing
   |                      |  Studio3D → local 3D models, lights and animation
   |                      |  English text + FFmpeg → MP4
   |  <───────────────────┘
   |  Quality checks → Telegram bot → private preview
   |  Reject / timeout → stop
   └─ Approve → Supabase Storage → Instagram → link in Telegram
                temporary copy removed after successful publication
```

The two containers communicate over the private Compose network. The renderer does not have the Instagram token. n8n calls Instagram and checks processing status. Telegram approval uses outbound long polling. Neither service needs a public web address. The Telegram bot and Instagram remain online when the Mac is off, but **only the computer running both containers can create a Reel, process approvals and post**.

| Location | Contents |
|---|---|
| `http://127.0.0.1:5678` | n8n editor and execution history |
| `http://127.0.0.1:5678/form/reel-factory` | Manual topic form |
| `http://127.0.0.1:8765` | Local PurffleShorts Studio |
| Docker volume `reel-factory_n8n_home` | Database, owner login, encryption key, scheduler state |
| `data/state/` | Daily attempt markers, Telegram offsets, current job lock |
| `data/purffle/` | Renderer history, scripts, voice timings, storyboards and rendered videos |
| `data/work/`, `data/out/` | Downloaded inputs, finished MP4s and QC results |
| `.env` | Private credentials; excluded from the distribution ZIP |

## 24/7 options

Use a continuously powered Linux machine with Docker Engine and Compose v2.24.4+, Python 3.10+, an internet connection and persistent disk. An existing spare computer avoids a hosting subscription. On a server, choose a general-purpose ARM64 or x86-64 VM, ideally 4 CPU cores, 8 GB RAM or more and 50+ GB disk to start. No display or GPU is required. CPU speed affects rendering time. Monitor disk usage; renders and previews accumulate.

Oracle Cloud [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) currently list an Ampere A1 allowance equivalent to **2 OCPUs and 12 GB RAM**. Select only eligible free resources in the home region. Capacity varies and Oracle can reclaim idle instances. Check availability and the cost estimate in the console. A paid VM is the more predictable choice for a client. Hosting n8n alone leaves rendering dependent on the Mac.

## Move to a Linux VM with a fresh n8n installation

This installs the two published workflows from the ZIP. Existing n8n logins, local edits, and execution history stay on the Mac. Keep the Mac's Docker volume for rollback. If you need that history on the server, restore an offline backup of the entire n8n volume including its encryption key before starting n8n, and skip the import if retaining local workflow edits.

1. Prepare an Ubuntu VM with [Docker Engine and the Compose plugin](https://docs.docker.com/engine/install/ubuntu/), Python 3 and `unzip`. Use a non-root SSH account able to run Docker. Allow inbound SSH from your IP. Leave 5678 and 8765 bound to localhost as supplied.
2. From the project folder on your Mac, replace `ubuntu@YOUR_SERVER` with the SSH destination. Transfer the ZIP and build while the existing installation is still live:

   ```sh
   export HOST=ubuntu@YOUR_SERVER
   scp Reel-Factory-Client.zip "$HOST":~/
   ssh "$HOST" 'unzip -q Reel-Factory-Client.zip && cd Reel-Factory && python3 scripts/manage.py init && docker compose build'
   ```

3. Wait until no Reel is running or awaiting approval. Stop the Mac stack **before** enabling the server. Only one scheduler and Telegram poller should be active. Transfer `.env` and the small `data/state` directory privately over SSH:

   ```sh
   test ! -e data/state/reel.lock && docker compose stop
   docker compose ps
   ```

   Continue only once both containers have stopped.

   ```sh
   scp .env "$HOST":~/Reel-Factory/.env
   scp -r data/state "$HOST":~/Reel-Factory/data/
   ssh "$HOST"
   ```

4. On the server, make the bind mounts writable by the n8n container (UID 1000 for the supplied image). Set `REEL_RENDER_TIMEOUT_MIN=45` in `.env` for a slower VM. Keep `REEL_DAILY_ENABLED=true` and the existing Facebook/Instagram login settings.

   ```sh
   cd ~/Reel-Factory
   chmod 600 .env
   sudo chown -R 1000:1000 data/state data/out data/work
   sudo systemctl enable --now docker
   bash scripts/install.sh
   python3 scripts/manage.py doctor
   docker compose ps
   ```

5. From your Mac, use a private SSH tunnel for the editor and form. Create the new n8n owner login, submit a test and reject it in Telegram. Close the tunnel when done; the server keeps running. The server uses `Asia/Kolkata` for scheduling even if its OS uses UTC.

   ```sh
   ssh -N -L 5678:127.0.0.1:5678 -L 8765:127.0.0.1:8765 "$HOST"
   ```

6. Confirm the next scheduled preview arrives with the Mac disconnected. Keep the old Mac stack stopped. For rollback, stop the server while idle, copy its latest `data/state` back, then run `docker compose up -d` on the Mac. Never run the same bot on both installations.

## 3D style and quality

The visual reference is [this public tutorial](https://www.instagram.com/reel/DfuSlsKBls0/). The style uses a dark wine background, cream and gold headings, a tilted accent behind key words, a segmented progress line, step titles, illustrative device interfaces and short word-highlighted English subtitles. The illustrations are original. No footage, audio or character from the reference is inserted.

Gemini chooses scene headings, focus labels, objects, motion cues and interactions. `products.py` builds meshes, `meshes.py` renders them with perspective, depth, four-sample anti-aliasing and studio lighting, and `studio3d.py` composites the typography and encodes the video once at 1080×1920, 30 fps, H.264, AAC 48 kHz. The renderer uses Mesa software OpenGL in Docker. This is an AI-directed 3D graphics workflow with a finite object library, best suited to technology tutorials. It does not use a hosted generative video model. Review generated facts and illustrative screens before publishing.

Outfit typeface: [SIL Open Font License](vendor/purffle-shorts/purffle_shorts/type/OFL.txt). Globe texture derived from [Natural Earth](https://www.naturalearthdata.com/) public-domain land polygons.
