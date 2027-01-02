#!/usr/bin/env bash
# Browse the skills inside FounderOS without loading them all into Claude.
#   founderos.sh list [word]   skills, optionally filtered by name or description
#   founderos.sh show <name>   print one skill (name or group/name)
#   founderos.sh path          folder holding the download
# Downloads only the skill folders, once, at a pinned commit that passed a security scan.
set -euo pipefail
REPO="${FOUNDEROS_REPO:-https://github.com/Bennettxai/FounderOS}"
COMMIT="${FOUNDEROS_COMMIT:-f44c33bcec0ced76df3ebbfec32be7d7115a166b}"
CACHE="${FOUNDEROS_CACHE:-$HOME/.cache/founderos}/$COMMIT"
ROOTS=(services/canopy/library/skills desktop/backend-go/skills optimal-engine/skills)

usage() { sed -n '2,5p' "$0" | cut -c3-; }

fetch() {
  [ -f "$CACHE/.complete" ] && return 0
  mkdir -p "$(dirname "$CACHE")"
  local tmp; tmp="$(mktemp -d "$CACHE.XXXXXX")"
  if ! { git -C "$tmp" init -q \
      && git -C "$tmp" remote add origin "$REPO" \
      && git -C "$tmp" sparse-checkout set "${ROOTS[@]}" \
      && git -C "$tmp" fetch -q --depth 1 --filter=blob:none origin "$COMMIT" \
      && git -C "$tmp" checkout -q FETCH_HEAD; }; then
    rm -rf "$tmp"
    echo "error: could not download FounderOS from $REPO" >&2
    return 1
  fi
  touch "$tmp/.complete"
  # Another session may have finished first; keep its copy.
  if [ -f "$CACHE/.complete" ]; then rm -rf "$tmp"; else mv "$tmp" "$CACHE"; fi
}

skills() { (cd "$CACHE" && find "${ROOTS[@]}" -name SKILL.md | sort); }

list() {
  local word="${1:-}" file name description
  while IFS= read -r file; do
    name="$(basename "$(dirname "$(dirname "$file")")")/$(basename "$(dirname "$file")")"
    description="$(sed -n 's/^description: *//p' "$CACHE/$file" | head -n 1 | cut -c1-160)"
    if [ -z "$word" ] || printf '%s %s' "$name" "$description" | grep -qiF -- "$word"; then
      printf '%s - %s\n' "$name" "$description"
    fi
  done < <(skills)
}

show() {
  local name="$1" matches count
  matches="$(skills | grep -F -- "/$name/SKILL.md" || true)"
  count="$(printf '%s' "$matches" | grep -c . || true)"
  case "$count" in
    0) echo "error: no FounderOS skill called '$name'. Try: list" >&2; return 1 ;;
    1) cat "$CACHE/$matches" ;;
    *) echo "error: several skills are called '$name'. Use group/name:" >&2; list "/$name" >&2; return 1 ;;
  esac
}

case "${1:-}" in
  list) fetch; list "${2:-}" ;;
  show) [ -n "${2:-}" ] || { usage >&2; exit 2; }; fetch; show "$2" ;;
  path) fetch; echo "$CACHE" ;;
  *) usage >&2; exit 2 ;;
esac
