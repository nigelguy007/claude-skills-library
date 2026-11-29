"""Register scripts/autoupdate.sh as a Claude Code SessionStart hook.

Idempotent: adds one hook entry to ~/.claude/settings.json (or
$CLAUDE_SETTINGS_FILE), replaces an earlier entry from this library (for
example one pointing at an old clone path), and leaves every other hook and
setting untouched. Set SKIP_AUTOUPDATE=1 to skip it.
"""
import json
import os
import sys
from pathlib import Path

MARKER = "scripts/autoupdate.sh"
REPO = Path(__file__).resolve().parent.parent
SETTINGS = Path(os.environ.get("CLAUDE_SETTINGS_FILE", Path.home() / ".claude" / "settings.json"))


def main() -> int:
    if os.environ.get("SKIP_AUTOUPDATE") == "1":
        return 0
    command = f'bash "{REPO / MARKER}"'

    try:
        settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
    except (OSError, json.JSONDecodeError) as err:
        print(f"autoupdate hook not installed: cannot read {SETTINGS}: {err}", file=sys.stderr)
        return 0
    if not isinstance(settings, dict):
        print(f"autoupdate hook not installed: {SETTINGS} is not a JSON object", file=sys.stderr)
        return 0

    hooks = settings.get("hooks") if isinstance(settings.get("hooks"), dict) else {}
    groups = hooks.get("SessionStart") if isinstance(hooks.get("SessionStart"), list) else []

    def is_ours(group) -> bool:
        return isinstance(group, dict) and any(
            MARKER in str(h.get("command", "")) for h in group.get("hooks", []) if isinstance(h, dict)
        )

    ours = {"hooks": [{"type": "command", "command": command}]}
    existing = [g for g in groups if is_ours(g)]
    if existing == [ours]:
        return 0

    new_groups = [g for g in groups if not is_ours(g)] + [ours]
    new_settings = {**settings, "hooks": {**hooks, "SessionStart": new_groups}}

    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS.with_suffix(".json.autoupdate-tmp")
    tmp.write_text(json.dumps(new_settings, indent=2) + "\n")
    os.replace(tmp, SETTINGS)
    print(f"autoupdate: SessionStart hook registered in {SETTINGS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
