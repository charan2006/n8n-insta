#!/usr/bin/env bash
# finalize-video.sh <request_id> <purffle_video_id>
#
# 1. downloads the rendered reel from the local PurffleShorts renderer
# 2. normalises it to Instagram Reels spec (1080x1920, 9:16, H.264, AAC 48 kHz, faststart)
# 3. runs QC and prints a one-line JSON report on stdout (exit 1 if any check fails)
#
# Files:  /files/work/<request_id>-raw.mp4  ->  /files/out/<request_id>.mp4 (+ .qc.json)
set -euo pipefail

REQUEST_ID="${1:?usage: finalize-video.sh <request_id> <purffle_video_id>}"
PURFFLE_ID="${2:?usage: finalize-video.sh <request_id> <purffle_video_id>}"

PURFFLE_URL="${PURFFLE_URL:-http://purffle:8765}"
WORK_DIR="${WORK_DIR:-/files/work}"
OUT_DIR="${OUT_DIR:-/files/out}"
mkdir -p "$WORK_DIR" "$OUT_DIR"

RAW="$WORK_DIR/${REQUEST_ID}-raw.mp4"
FINAL="$OUT_DIR/${REQUEST_ID}.mp4"
QC_FILE="$OUT_DIR/${REQUEST_ID}.qc.json"

# ── 1. Download from PurffleShorts (local container, no auth needed for /files)
curl -fsS --retry 3 --retry-delay 2 --max-time 180 \
  -o "$RAW" "${PURFFLE_URL}/files/${PURFFLE_ID}/short.mp4"

# ── 2. Normalise to Reels spec
#     - 1080x1920 canvas, preserve aspect, pad if needed
#     - constant 30 fps, H.264 High@4.1, yuv420p, closed GOP (2 s), up to 10 Mbps
#     - AAC 192k, 48 kHz, stereo
#     - moov atom at front (faststart)
#     - if the input has no audio track, add a silent stereo track
HAS_AUDIO="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_type -of csv=p=0 "$RAW" | head -n 1 || true)"
EXTRA_INPUTS=()
AUDIO_MAP=()
if [[ -n "$HAS_AUDIO" ]]; then
  AUDIO_MAP=(-map 0:a:0)
else
  # no audio track in the render: add 15 min of silence and trim to the video
  EXTRA_INPUTS=(-f lavfi -t 900 -i anullsrc=r=48000:cl=stereo)
  AUDIO_MAP=(-map 1:a:0)
fi

# Studio3D is already delivery-encoded. Preserve exact pixels and sound, then run the same QC.
SOURCE_TAG="$(ffprobe -v error -show_entries format_tags=comment -of default=nw=1:nk=1 "$RAW")"
if [[ "$SOURCE_TAG" == "ReelFactory-Studio3D-v1" && -n "$HAS_AUDIO" ]]; then
  cp "$RAW" "$FINAL"
else
  ffmpeg -hide_banner -loglevel error -y \
  -i "$RAW" ${EXTRA_INPUTS[@]+"${EXTRA_INPUTS[@]}"} \
  -map 0:v:0 ${AUDIO_MAP[@]+"${AUDIO_MAP[@]}"} \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,format=yuv420p" \
  -c:v libx264 -preset veryfast -crf 20 -profile:v high -level 4.1 \
  -maxrate 10M -bufsize 20M -g 60 -keyint_min 60 -sc_threshold 0 \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -shortest \
  -movflags +faststart "$FINAL"
fi

# ── 3. QC — enforce Meta Reels specs
SIZE_BYTES="$(wc -c < "$FINAL" | tr -d '[:space:]')"
DURATION="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FINAL")"
VCODEC="$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$FINAL")"
WIDTH="$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$FINAL")"
HEIGHT="$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$FINAL")"
PIX_FMT="$(ffprobe -v error -select_streams v:0 -show_entries stream=pix_fmt -of csv=p=0 "$FINAL")"
FPS_RAW="$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$FINAL")"
ACODEC="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$FINAL" || true)"
SAMPLE_RATE="$(ffprobe -v error -select_streams a:0 -show_entries stream=sample_rate -of csv=p=0 "$FINAL" || true)"
FPS="$(awk -v r="$FPS_RAW" 'BEGIN { split(r, a, "/"); if (a[2] == 0 || a[2] == "") { print 0 } else { printf "%.2f", a[1] / a[2] } }')"

MOOV_OFFSET="$(grep -abo -m1 'moov' "$FINAL" | head -n 1 | cut -d: -f1 || true)"
MDAT_OFFSET="$(grep -abo -m1 'mdat' "$FINAL" | head -n 1 | cut -d: -f1 || true)"

FAILURES=()
[[ "$VCODEC" == "h264" ]] || FAILURES+=("vcodec=$VCODEC (want h264)")
[[ "$WIDTH" == "1080" && "$HEIGHT" == "1920" ]] || FAILURES+=("size=${WIDTH}x${HEIGHT} (want 1080x1920)")
[[ "$PIX_FMT" == "yuv420p" ]] || FAILURES+=("pix_fmt=$PIX_FMT (want yuv420p)")
awk -v f="$FPS" 'BEGIN { exit !(f >= 23 && f <= 60) }' || FAILURES+=("fps=$FPS (want 23-60)")
[[ "$ACODEC" == "aac" ]] || FAILURES+=("acodec=$ACODEC (want aac)")
[[ "$SAMPLE_RATE" == "48000" ]] || FAILURES+=("sample_rate=$SAMPLE_RATE (want 48000)")
awk -v d="$DURATION" 'BEGIN { exit !(d >= 3 && d <= 900) }' || FAILURES+=("duration=$DURATION (want 3-900 s)")
(( SIZE_BYTES <= 300 * 1024 * 1024 )) || FAILURES+=("size=$SIZE_BYTES bytes (max 300 MB)")
[[ -n "$MOOV_OFFSET" && -n "$MDAT_OFFSET" && "$MOOV_OFFSET" -lt "$MDAT_OFFSET" ]] || FAILURES+=("moov/mdat order (faststart missing: moov=$MOOV_OFFSET mdat=$MDAT_OFFSET)")

FAILED_STR="$(printf '%s; ' "${FAILURES[@]:-}" | sed 's/; $//')"
jq -cn \
  --arg requestId "$REQUEST_ID" \
  --arg file "$FINAL" \
  --arg purffleId "$PURFFLE_ID" \
  --arg vcodec "$VCODEC" --arg acodec "$ACODEC" --arg pix_fmt "$PIX_FMT" \
  --argjson width "$WIDTH" --argjson height "$HEIGHT" \
  --argjson fps "$FPS" --argjson sample_rate "${SAMPLE_RATE:-0}" \
  --argjson duration "$DURATION" --argjson bytes "$SIZE_BYTES" \
  --argjson faststart "$([[ -n "$MOOV_OFFSET" && -n "$MDAT_OFFSET" && "$MOOV_OFFSET" -lt "$MDAT_OFFSET" ]] && echo true || echo false)" \
  --argjson ok "$([[ ${#FAILURES[@]} -eq 0 ]] && echo true || echo false)" \
  --arg failures "$FAILED_STR" \
  '{ok:$ok, requestId:$requestId, file:$file, purffleId:$purffleId, vcodec:$vcodec, acodec:$acodec, pix_fmt:$pix_fmt, width:$width, height:$height, fps:$fps, sample_rate:$sample_rate, duration:$duration, bytes:$bytes, faststart:$faststart, failures:$failures}' \
  | tee "$QC_FILE"

[[ ${#FAILURES[@]} -eq 0 ]]
