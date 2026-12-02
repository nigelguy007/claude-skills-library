#!/usr/bin/env bash
#
# Install skills from this repo into your global Claude Code skills directory
# (~/.claude/skills) so they are available in every project.
#
# Usage:
#   ./install.sh                              # install every skill
#   ./install.sh --source emilkowalski_skills # install just one collection
#   ./install.sh --agents                     # install subagents into ~/.claude/agents
#   ./install.sh --agents --division engineering  # just one agent division
#
# Set CLAUDE_SKILLS_DIR (or CLAUDE_AGENTS_DIR) to install somewhere else.
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required" >&2
  exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)'; then
  echo "error: python3 3.6+ is required (found: $(python3 --version 2>&1))" >&2
  echo "hint: install a newer python3 (e.g. 'brew install python3') and re-run, or set PATH so a newer python3 is found first." >&2
  exit 1
fi

bash "${SCRIPT_DIR}/scripts/setup_claude_flow.sh"
bash "${SCRIPT_DIR}/scripts/setup_api_anything.sh"
bash "${SCRIPT_DIR}/scripts/setup_agent_reach.sh"
bash "${SCRIPT_DIR}/scripts/setup_watch_skill.sh"
bash "${SCRIPT_DIR}/scripts/setup_openworker.sh"
bash "${SCRIPT_DIR}/scripts/setup_coverage.sh"
# Self-updating: a SessionStart hook pulls this library and reinstalls when the
# default branch moves (scripts/autoupdate.sh). SKIP_AUTOUPDATE=1 opts out.
chmod +x "${SCRIPT_DIR}/scripts/autoupdate.sh" 2>/dev/null || true
python3 "${SCRIPT_DIR}/scripts/install_autoupdate_hook.py" || true

if [ "${1:-}" = "--agents" ]; then
  shift
  exec python3 "${SCRIPT_DIR}/install_global_agents.py" "$@"
fi

python3 "${SCRIPT_DIR}/install_global_skills.py" "$@"

# newskills2026: remade JulieMango skills, installed last so they win on name collisions.
# Non-fatal; set SKIP_NEWSKILLS=1 to opt out.
if [ "${SKIP_NEWSKILLS:-0}" != "1" ]; then
  NS_SRC="${HOME}/newskills2026-src"
  if [ -d "$NS_SRC/.git" ]; then
    git -C "$NS_SRC" pull --ff-only -q || true
  else
    git clone --depth 1 https://github.com/nigelguy007/newskills2026 "$NS_SRC" || true
  fi
  if [ -f "$NS_SRC/install.sh" ]; then
    bash "$NS_SRC/install.sh" || echo "newskills2026 install failed (non-fatal)"
  else
    echo "newskills2026 not available (non-fatal)"
  fi
fi
