# claude-skills-library

About 3,040 [Claude Code](https://claude.com/claude-code) skills collected from open-source repositories, plus a one-command installer that puts them all in `~/.claude/skills` so every project can use them.

- Skills live under [`skills/`](skills/), namespaced by origin as `skills/<owner>_<repo>/...`.
- [`SKILLS.md`](SKILLS.md) lists every skill, its source repository and what triggers it.

## Install

On any machine with `git` and `python3`:

```bash
curl -fsSL https://raw.githubusercontent.com/nigelguy007/claude-skills-library/HEAD/bootstrap.sh | bash
```

Or clone first:

```bash
git clone https://github.com/nigelguy007/claude-skills-library.git
cd claude-skills-library && ./bootstrap.sh
```

Restart Claude Code afterwards. Run the same command again to update.

### Automatic updates

`install.sh` registers a Claude Code SessionStart hook (`scripts/autoupdate.sh`). Whenever a session starts or resumes, it checks this repo's default branch at most once an hour. If `main` has moved, it fast-forwards the local clone and reinstalls the skills in the background. Anyone who installed with `bootstrap.sh` (family machines included) gets merges to `main` without re-running anything after their next install.

- It only fast-forwards. A clone with local edits or commits is left alone, and the reason is written to `~/.claude/skills-autoupdate.log`.
- The same check updates the `marketing-skills` plugin ([coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills)) where it is already installed; it never adds it. A new version loads in the next session, or straight away after `/reload-plugins`. To cover another plugin, add it to `AUTOUPDATE_PLUGINS` in `scripts/autoupdate.sh`.
- Run an update immediately: `bash ~/claude-skills-library/scripts/autoupdate.sh --now`.
- Opt out: `SKIP_AUTOUPDATE=1 ./install.sh` (no hook), or `SKILLS_AUTOUPDATE=0` in the environment (hook does nothing).
- Trust: this runs code from `main` on every machine that installed the library, so anyone who can push to `main` can change what runs there. Keep write access to this repo tight. The plugin update extends that trust to `coreyhaines31/marketingskills`: whatever is pushed there reaches those machines unreviewed.
- Cloud sessions whose container is still running from before the hook existed: ask Claude to run the `sync-skill-sessions` skill, which messages only those sessions.

- Skills already in `~/.claude/skills` are never overwritten. Name collisions are installed as `<owner>_<repo>_<name>`.
- To install a single collection: `./install.sh --source <owner>_<repo>`.
- To search what's installed: `./find-skill.sh <keyword>`.
- Collections with a router `SKILL.md` at their root (gstack, avoid-ai-writing, linkedin-skills) also get the skills nested under it installed. If a skill with that name is already there from another install, such as gstack's own setup, that copy is kept.
- Sources listed in [`external_sources.json`](external_sources.json) (currently [transitions.dev](https://github.com/Jakubantalik/transitions.dev)) are cloned from upstream each time you install. Their licences don't allow redistributing them, so they aren't committed here.
- The official design sources (impeccable, make-interfaces-feel-better, GSAP, transitions.dev) are installed first and keep the bare skill names. Third-party copies of the same skills are namespaced.
- [`skills/nexu-io_open-design/`](skills/nexu-io_open-design/) holds 112 skills from [nexu-io/open-design](https://github.com/nexu-io/open-design); the 57 upstream skills this library already has from their original sources are left out. Only the skills are vendored: the OpenDesign app and its `od` daemon/MCP server are not installed (`od` isn't on npm and needs a from-source Node 24 build plus a running local daemon).
- [`skills/oil-oil_oil-motion/`](skills/oil-oil_oil-motion/) is the full original [oil-oil/oil-motion](https://github.com/oil-oil/oil-motion), pinned to one commit. Processing existing video needs no key. Generating new key frames and video calls ZenMux and is billed; see that folder's README for the key.
- [`skills/Jakeschincariol_founder-skill/`](skills/Jakeschincariol_founder-skill/) is [Jakeschincariol/founder-skill](https://github.com/Jakeschincariol/founder-skill) pinned to one commit, with one change: the "Use when" sentence of each description is narrowed to the founder pack, so its eleven skills don't answer general pricing, competitor, marketing or branding requests that other skills here already cover. Start a run with `/founder-board`.
- Official vendor skills, each pinned to one upstream commit with its LICENSE kept beside it (refreshed 2026-11-29):
  - [anthropics/skills](https://github.com/anthropics/skills) `e4bb5d9`: 14 skills. `brand-guidelines`, `canvas-design`, `internal-comms`, `theme-factory` and `webapp-testing` are left out because the ComposioHQ copies of them are already installed under those names.
  - [supabase/agent-skills](https://github.com/supabase/agent-skills) `c9be0e9` (MIT): 2 skills.
  - [cloudflare/skills](https://github.com/cloudflare/skills) `ff191de` (Apache-2.0): 24 skills.
  - [hashicorp/agent-skills](https://github.com/hashicorp/agent-skills) `5e30fa5` (MPL-2.0): 20 Terraform/Packer/Vault skills.
  - [trailofbits/skills](https://github.com/trailofbits/skills) `149d7b2` (CC-BY-SA-4.0; changes to these files must keep that licence): 99 security skills.
  - [huggingface/skills](https://github.com/huggingface/skills) `aafb3ad` (Apache-2.0): 20 skills.
  - [ClickHouse/agent-skills](https://github.com/ClickHouse/agent-skills) `0d6915c` (Apache-2.0): 11 skills.
  - Only the skill folders and the root LICENSE/NOTICE/README were copied. Plugin hooks, MCP configs and test suites from those repos are not installed.
- After adding or removing skills, run `python3 scripts/build_skills_index.py` to rebuild `SKILLS.md` from what's on disk. It works in a fresh checkout too: rows for sources in `external_sources.json` are kept as written while those sources aren't fetched. Its tests run with `python3 -m unittest discover -s tests`.

## Claude Code on the web (cloud sessions)

Add this to your cloud environment's **Setup script** (environment menu in the session title bar → Edit), so every new session in every repo gets the skills:

```bash
# --- claude-skills-library: install all skills into ~/.claude/skills ---
git clone --depth 1 https://github.com/nigelguy007/claude-skills-library.git ~/claude-skills-library \
  && bash ~/claude-skills-library/install.sh || true
(pip install --quiet scrapling scrapegraphai agent-reach geo-optimizer-skill >/tmp/skill-tools-install.log 2>&1 &) || true
```

The `pip` line installs the command-line tools that some skills (Scrapling, Agent-Reach, GEO Optimizer) call. It runs in the background.

`install.sh` also runs [`scripts/setup_claude_flow.sh`](scripts/setup_claude_flow.sh), which does `npm install -g claude-flow@3.38.20` and `claude mcp add -s user claude-flow -- npx claude-flow@3.38.20 mcp start`. Any setup script that runs `install.sh` therefore gets claude-flow too, so you don't need to add those lines yourself. Cloud containers are rebuilt for every session and the setup script runs each time, so the install happens again in each new session. The first install takes about a minute. Re-runs skip the npm step. Set `SKIP_CLAUDE_FLOW=1` to opt out, or `CLAUDE_FLOW_VERSION` to pin a different version.

It also runs [`scripts/setup_api_anything.sh`](scripts/setup_api_anything.sh), which does `npm install -g api-anything@0.3.1`, records shared-catalog uploads as **off**, and runs `claude mcp add -s user api-anything -- api-anything mcp`. Set `SKIP_API_ANYTHING=1` to opt out, `API_ANYTHING_VERSION` to pin another version, or `API_ANYTHING_SHARE=1` to opt in to sharing learned operations with the public catalog.

It also runs [`scripts/setup_agent_reach.sh`](scripts/setup_agent_reach.sh), which removes the unrelated PyPI package named `agent-reach` if present, installs [Agent Reach](https://github.com/Panniantong/Agent-Reach) v1.6.0 from GitHub (`uv tool install git+https://github.com/Panniantong/Agent-Reach@v1.6.0`), and runs `agent-reach setup` (default channels: web, youtube, github, v2ex, bilibili). Set `SKIP_AGENT_REACH=1` to opt out, `AGENT_REACH_VERSION` to pin another tag, or `AGENT_REACH_LANG=zh` for the Chinese skill text.

It also runs [`scripts/setup_openworker.sh`](scripts/setup_openworker.sh), which installs the [OpenWorker](https://github.com/andrewyng/openworker) headless CLI v0.3.4 from GitHub (`uv tool install git+https://github.com/andrewyng/openworker@v0.3.4`). The PyPI package named `openworker` is not this project's release and is not used. It installs the `openworker` command only: it does not enroll the machine, store a model key or start a server. Set `SKIP_OPENWORKER=1` to opt out or `OPENWORKER_VERSION` to pin another tag.

It also runs [`scripts/setup_coverage.sh`](scripts/setup_coverage.sh), which pip-installs [coverage](https://github.com/coveragepy/coveragepy) and [pytest-cov](https://github.com/pytest-dev/pytest-cov) 7.1.0 into the default `python3`, so `python3 -m coverage` and `pytest --cov=...` work in every session. coverage is pinned to the newest release that supports the `python3` it finds: 7.18.0 on Python 3.11 and newer, 7.16.2 on 3.10, 7.10.7 on 3.9. Below 3.9 it skips with a warning. It doesn't reach a project's own virtualenv: tests that run inside one need both packages in that environment. On a system-managed `python3` pip refuses, and the script warns and carries on (it never passes `--break-system-packages`). Set `SKIP_COVERAGE=1` to opt out, or `COVERAGE_VERSION` / `PYTEST_COV_VERSION` to pin other versions.

## Subagents

[`agents/`](agents/) holds Claude Code subagents, namespaced the same way as `agents/<owner>_<repo>/<division>/<agent>.md`. Currently that's the 282 agents from [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents) (MIT), in 18 divisions: engineering, design, marketing, sales, testing and so on.

[`agents/nigelguy007_book-studio/`](agents/nigelguy007_book-studio/) adds 8 book-writing agents (idea → outline → chapters → edits → KDP launch), run by the `/write-book` skill. Install them with `./install.sh --agents --source nigelguy007_book-studio`.

[`agents/nigelguy007_search-studio/`](agents/nigelguy007_search-studio/) adds `seo-aeo-agent`, which runs the 23 SEO and AEO modules in the `/seo-aeo` skill, one at a time or as a full run with a ledger. Install it with `./install.sh --agents --source nigelguy007_search-studio`.

[`agents/nigelguy007_klint-studio/`](agents/nigelguy007_klint-studio/) adds 22 marketing specialists built from Klint AI playbooks plus `klint-orchestrator`, run by the `/klint` skill. Install them with `./install.sh --agents --source nigelguy007_klint-studio`.

They are **not** installed by default. Every installed agent's description goes into every Claude Code session, so 282 of them cost context and make Claude pick the wrong one more often. Install only the divisions you use:

```bash
./install.sh --agents --division engineering --division testing   # into ~/.claude/agents
./install.sh --agents                                              # all of them
```

- Agents already in `~/.claude/agents` are never overwritten. An agent whose file name or `name:` is already taken is skipped and listed.
- Re-running replaces the previous agent install. A `--division` run replaces it with just those divisions.
- For cloud sessions, add `bash ~/claude-skills-library/install.sh --agents --division <name> || true` to the setup script after the skills line. Agents load when a session starts.

## claude.ai chat and the Desktop chat app

Chat can't read `~/.claude/skills`. Skills there are uploaded as zips in claude.ai → Settings → Capabilities → Skills. Build upload-ready zips with:

```bash
python3 scripts/package_for_claude_ai.py make-plan geo-optimizer free-llm-apis
```

Pick the few you actually use in chat. Uploading thousands isn't practical, and overlapping skills make Claude pick the wrong one more often.

## Licensing

Every skill belongs to its original authors and keeps their licence. Each collection's source is linked in [`SKILLS.md`](SKILLS.md), and newer collections record the exact upstream commit in `.vendor-info.json`. Check a collection's upstream licence before reusing it. If you're an author and want your work removed, open an issue.

## Security

Skills run as code, since Claude loads `SKILL.md` and may execute the scripts beside it. New sources are scanned with `scripts/scan_skill_source.py` before they're added, but review anything you plan to rely on.
