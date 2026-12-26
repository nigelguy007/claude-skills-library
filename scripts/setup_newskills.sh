#!/usr/bin/env bash
#
# Install newskills2026 (the remade JulieMango skills) over the library's
# skills, so the remade version wins wherever both have the same name.
# Must run after every install_global_skills.py run, which puts the library's
# versions back.
#
#   bash scripts/setup_newskills.sh           # fetch, then install (install.sh)
#   bash scripts/setup_newskills.sh --reapply # only where it was installed before (autoupdate.sh)
#   bash scripts/setup_newskills.sh --repair  # as --reapply, and only if a remade skill is missing
#
# Never fails the caller. Set SKIP_NEWSKILLS=1 to opt out.

[ "${SKIP_NEWSKILLS:-0}" = "1" ] && exit 0

MODE="${1:-}"
NS_SRC="${HOME}/newskills2026-src"
DEST="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
MARKER=".juliemango-newskills"  # written by newskills2026's own install.sh

remade_skill_missing() {
  local src
  for src in "$NS_SRC"/skills/*/; do
    src="${src%/}"
    [ -f "$DEST/${src##*/}/$MARKER" ] || return 0
  done
  return 1
}

if [ -n "$MODE" ] && [ ! -f "$NS_SRC/install.sh" ]; then
  exit 0
fi
if [ "$MODE" = "--repair" ] && ! remade_skill_missing; then
  exit 0
fi

if [ -d "$NS_SRC/.git" ]; then
  git -C "$NS_SRC" pull --ff-only -q || true
elif [ -z "$MODE" ]; then
  git clone --depth 1 https://github.com/nigelguy007/newskills2026 "$NS_SRC" || true
fi

if [ -f "$NS_SRC/install.sh" ]; then
  bash "$NS_SRC/install.sh" || echo "newskills2026 install failed (non-fatal)"
else
  echo "newskills2026 not available (non-fatal)"
fi
exit 0
