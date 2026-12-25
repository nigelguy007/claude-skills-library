#!/usr/bin/env bash
# Download the slides of one carousel, or a single image.
#
#   fetch-images.sh <job_dir> <post_url> [carousel]
#
# Reads  <job_dir>/imageurls.txt
# Writes <job_dir>/slide_01.jpg, slide_02.jpg ... in order, and status.txt
#
# Apify's basic mode returns only a carousel's cover. Pass "carousel" and, when
# there is one URL or none, the real slides are looked up with yt-dlp (free).
set -euo pipefail

JOB=${1:?usage: fetch-images.sh <job_dir> <post_url> [carousel]}
POST=${2:?usage: fetch-images.sh <job_dir> <post_url> [carousel]}
KIND=${3:-}
RETRY_WAIT=${RETRY_WAIT:-8}
STATUS="$JOB/status.txt"
LIST="$JOB/imageurls.txt"
: > "$STATUS"
touch "$LIST"

note() { echo "$*" | tee -a "$STATUS"; }
lines() { grep -c . "$1" || true; }

if [ "$KIND" = carousel ] && [ "$(lines "$LIST")" -lt 2 ]; then
  for attempt in 1 2 3; do
    yt-dlp --skip-download --ignore-no-formats-error --no-warnings --print '%(thumbnail)s' -- "$POST" \
      2>"$JOB/yt-dlp.log" | grep '^https://' > "$JOB/slides.txt" || true
    if [ "$(lines "$JOB/slides.txt")" -gt 1 ]; then cp "$JOB/slides.txt" "$LIST"; break; fi
    [ "$attempt" = 3 ] || sleep "$((RETRY_WAIT * attempt))"
  done
  [ "$(lines "$LIST")" -gt 1 ] || note "slides: COVER ONLY (the other slides could not be fetched)"
fi

n=0
failed=0
while IFS= read -r url; do
  [ -n "$url" ] || continue
  n=$((n + 1))
  out=$(printf '%s/slide_%02d.jpg' "$JOB" "$n")
  curl -fsS --proto '=https' --max-time 60 --retry 2 -o "$out" -- "$url" || { rm -f "$out"; failed=$((failed + 1)); }
done < "$LIST"

note "images: $((n - failed)) of $n"
[ "$failed" -eq 0 ] || note "slides: FAILED for $failed of $n"
[ "$n" -gt "$failed" ]
