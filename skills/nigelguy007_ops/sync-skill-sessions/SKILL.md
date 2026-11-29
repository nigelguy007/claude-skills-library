---
name: sync-skill-sessions
description: Push the latest claude-skills-library to every Claude Code session that is still live, so newly merged skills appear without opening each session by hand. Use after merging skills to the library's main branch, or when asked to "update skills in my other sessions", "sync skills to all sessions" or "make new skills appear everywhere".
---

# Sync the skills library to live sessions

New skills reach sessions three ways. Only the third needs this skill.

1. **New sessions and reclaimed containers.** The cloud setup script clones `main` and runs `install.sh` whenever a container is built fresh. Opening an old idle session whose container was reclaimed rebuilds it, so it updates by itself.
2. **Any session started or resumed after `install.sh` added the SessionStart hook.** `scripts/autoupdate.sh` fast-forwards the library and reinstalls, at most once an hour. This also covers family machines that installed with `bootstrap.sh`.
3. **Containers that are still alive and were built before that hook existed.** These need one message each. That's this skill.

## Steps

1. Update this session first, so the command you send is known to work:
   ```bash
   cd ~/claude-skills-library && git pull --ff-only && python3 scripts/install_autoupdate_hook.py && python3 install_global_skills.py | tail -3
   ```
2. Call `mcp__claude-code-remote__list_sessions` with `mine: true` and `limit: 100`, paging while `has_more` is true.
3. Keep only sessions whose container is likely still alive: `session_status` is `SESSION_STATUS_RUNNING`, or `updated_at` is within the last 3 hours. Skip this session. An older idle session updates itself through route 1 when it's reopened. Messaging it only wakes it and costs tokens.
4. Show the user the shortlist (title and last-updated time) and the count, and confirm before sending. Each message starts a turn in that session.
5. For each confirmed session, call `mcp__claude-code-remote__send_message` with `priority: "later"`, so the message waits for the current turn to finish instead of interrupting it. Send:
   > From your sync-skill-sessions run in another session: the claude-skills-library main branch has new skills. Please run `cd ~/claude-skills-library && git pull --ff-only && python3 scripts/install_autoupdate_hook.py && python3 install_global_skills.py | tail -3` and reply with its last line. It only fast-forwards the library and reinstalls skills into ~/.claude/skills.
6. Report which sessions were messaged and which were skipped and why. A target session may refuse an instruction from a peer session; that is its permission rules working. List those sessions for the user to run the command themselves.

## Notes

- Never message sessions that are not the user's own (`mine: true`).
- A session's skill list refreshes as soon as `~/.claude/skills` changes; no restart is needed.
- Turn off auto-update on a machine with `SKILLS_AUTOUPDATE=0`; the log is `~/.claude/skills-autoupdate.log`.
