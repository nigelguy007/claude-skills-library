#!/usr/bin/env bash
#
# Keep ~/.claude/skills in step with this library's default branch, and the
# plugins in AUTOUPDATE_PLUGINS in step with their marketplaces.
#
# install.sh registers this as a Claude Code SessionStart hook, so it runs
# whenever a session starts or resumes, on cloud sessions and on local
# machines alike. It never blocks or fails a session: the work runs in the
# background and every error is only logged.
#
#   bash scripts/autoupdate.sh          # hook mode: at most once per interval, in the background
#   bash scripts/autoupdate.sh --now    # check and install immediately, in the foreground
#
# Environment:
#   SKILLS_AUTOUPDATE=0                 turn it off
#   SKILLS_AUTOUPDATE_INTERVAL=3600     seconds between checks (default 1 hour)
#   SKIP_NEWSKILLS=1                    leave newskills2026 out
#
# Safety: it only fast-forwards. A checkout with local edits or local commits
# is left alone and the reason is logged. Plugins are only updated where they
# are already installed, never added.

[ "${SKILLS_AUTOUPDATE:-1}" = "0" ] && exit 0

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG="${HOME}/.claude/skills-autoupdate.log"
STAMP="${REPO}/.git/autoupdate-last-check"
INTERVAL="${SKILLS_AUTOUPDATE_INTERVAL:-3600}"
# Claude Code's own plugin auto-update is off wherever DISABLE_AUTOUPDATER is
# set, which includes cloud sessions, so these are updated here instead.
AUTOUPDATE_PLUGINS="marketing-skills@marketingskills"
INSTALLED_PLUGINS="${HOME}/.claude/plugins/installed_plugins.json"
FORCE=0
[ "${1:-}" = "--now" ] && FORCE=1

update_plugins() {
  command -v claude >/dev/null 2>&1 || return 0
  local plugin
  for plugin in $AUTOUPDATE_PLUGINS; do
    grep -qF "\"$plugin\"" "$INSTALLED_PLUGINS" 2>/dev/null || continue
    claude plugin marketplace update "${plugin#*@}" </dev/null \
      && claude plugin update "$plugin" </dev/null \
      || echo "plugin update failed: $plugin"
  done
}

update() {
  set +e
  cd "$REPO" || return 0
  [ -d .git ] || { echo "not a git checkout: $REPO"; return 0; }

  local now last
  now=$(date +%s)
  last=$(cat "$STAMP" 2>/dev/null || echo 0)
  if [ "$FORCE" -eq 0 ] && [ $((now - last)) -lt "$INTERVAL" ]; then
    return 0
  fi
  echo "$now" > "$STAMP"

  echo "--- $(date -u '+%Y-%m-%dT%H:%M:%SZ') checking $REPO"
  update_plugins
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "skipped: the checkout has local edits"
    return 0
  fi

  local branch
  branch=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')
  branch=${branch:-$(git rev-parse --abbrev-ref HEAD)}
  if ! git fetch --quiet origin "$branch"; then
    echo "skipped: fetch failed (offline?)"
    return 0
  fi

  local before
  before=$(git rev-parse HEAD)
  if [ "$before" = "$(git rev-parse FETCH_HEAD)" ]; then
    echo "up to date at ${before:0:8}"
    # Repairs machines where an older version of this hook displaced them.
    bash "$REPO/scripts/setup_newskills.sh" --repair
    return 0
  fi
  if ! git merge --quiet --ff-only FETCH_HEAD; then
    echo "skipped: cannot fast-forward (local commits?)"
    return 0
  fi
  echo "updated ${before:0:8} -> $(git rev-parse --short HEAD); reinstalling skills"
  python3 "$REPO/install_global_skills.py" | tail -3
  bash "$REPO/scripts/setup_newskills.sh" --reapply
  python3 "$REPO/scripts/install_autoupdate_hook.py"
}

mkdir -p "$(dirname "$LOG")"
if [ "$FORCE" -eq 1 ]; then
  update 2>&1 | tee -a "$LOG"
else
  ( update >>"$LOG" 2>&1 & )
fi
exit 0
