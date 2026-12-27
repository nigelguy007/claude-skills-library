#!/usr/bin/env bash
# Download one reel, pull its key frames and transcribe it.
#
#   reel-breakdown.sh <job_dir> <post_url>
#
# Reads  <job_dir>/videourl.txt (falls back to yt-dlp when it is missing or expired)
# Writes <job_dir>/frame_1..5.jpg  at 0.1s, 2s, 3s, the middle and the end
#        <job_dir>/transcript.txt  empty when there is no speech
#        <job_dir>/status.txt      what worked and what didn't
set -euo pipefail

JOB=${1:?usage: reel-breakdown.sh <job_dir> <post_url>}
POST=${2:?usage: reel-breakdown.sh <job_dir> <post_url>}
HERE=$(cd "$(dirname "$0")" && pwd)
VIDEO="$JOB/video.mp4"
STATUS="$JOB/status.txt"
RETRY_WAIT=${RETRY_WAIT:-8}
: > "$STATUS"

note() { echo "$*" | tee -a "$STATUS"; }

playable() { [ -s "$VIDEO" ] && ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO" >/dev/null 2>&1; }

fetch() {
  if [ -s "$JOB/videourl.txt" ]; then
    # A dropped transfer still looks playable, so curl itself has to succeed.
    if curl -fsS --proto '=https' --max-time 120 --retry 2 -o "$VIDEO" -- "$(head -n1 "$JOB/videourl.txt")" && playable; then
      note "video: cdn"
      return 0
    fi
  fi
  rm -f "$VIDEO"
  yt-dlp -q --no-warnings --retries 3 -f 'b[ext=mp4]/bv*+ba/b' --merge-output-format mp4 -o "$VIDEO" -- "$POST" || true
  if playable; then note "video: yt-dlp"; return 0; fi
  return 1
}

if ! fetch; then
  note "video: FAILED (link expired, post removed, or Instagram is rate-limiting)"
  exit 1
fi

DURATION=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VIDEO")
note "duration: ${DURATION}s"
i=0
for t in $(awk -v d="$DURATION" 'BEGIN {
  last = d - 0.5; if (last < 0) last = 0
  n = split("0.1 2 3", early, " ")
  for (k = 1; k <= n; k++) if (early[k] < last) print early[k]
  if (d / 2 > 3) printf "%.2f\n", d / 2
  printf "%.2f\n", last
}'); do
  i=$((i + 1))
  ffmpeg -nostdin -v error -y -ss "$t" -i "$VIDEO" -frames:v 1 -vf "scale=720:-2" -q:v 3 "$JOB/frame_$i.jpg" || true
  [ -s "$JOB/frame_$i.jpg" ] || i=$((i - 1))
done
note "frames: $i"

: > "$JOB/transcript.txt"
has_audio() { [ -s "$1" ] && [ -n "$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$1" 2>/dev/null)" ]; }

# Instagram's CDN sometimes hands out a video-only stream, so a file without
# audio doesn't prove the reel is silent. Ask yt-dlp for the sound first.
SOUND="$VIDEO"
if ! has_audio "$VIDEO"; then
  SOUND="$JOB/sound.m4a"
  for attempt in 1 2 3; do
    if yt-dlp -q --no-warnings --force-overwrites -f 'ba/b' -o "$SOUND" -- "$POST" 2>"$JOB/yt-dlp.log"; then break; fi
    [ "$attempt" = 3 ] || sleep "$((RETRY_WAIT * attempt))"
  done
  if [ ! -s "$SOUND" ]; then
    note "transcript: FAILED (the download has no sound and the audio could not be fetched; the reel may still have speech)"
    exit 0
  fi
  if ! has_audio "$SOUND"; then
    note "transcript: no audio track"
    exit 0
  fi
fi
ffmpeg -nostdin -v error -y -i "$SOUND" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$JOB/audio.wav"
if uv run --quiet "$HERE/transcribe.py" "$JOB/audio.wav" > "$JOB/transcript.txt" 2> "$JOB/transcribe.log"; then
  note "transcript: $(wc -w < "$JOB/transcript.txt" | tr -d ' ') words, $(grep -o 'language: .*' "$JOB/transcribe.log" || true)"
else
  note "transcript: FAILED (see transcribe.log)"
fi
