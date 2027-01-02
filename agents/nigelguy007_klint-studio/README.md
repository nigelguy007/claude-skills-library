# klint-studio

22 marketing specialists, one for each document in a set of Klint AI playbooks, plus `klint-orchestrator` and the `/klint` skill (`skills/nigelguy007_klint-studio/klint`) that route work between them.

Install both parts:

```bash
./install.sh --source nigelguy007_klint-studio
./install.sh --agents --source nigelguy007_klint-studio
```

**`/klint` is the working orchestrator.** It runs in the main conversation, so it can start agents and ask for approval. The `klint-orchestrator` agent uses the same rules, but it can start specialists only where `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is 2 or more. Claude Code cloud sessions set it to 1, and there the agent returns a plan instead.

Type `/klint` followed by the goal, or ask for one specialist by name. The Klint connector (`https://mcp.tryklint.ai/mcp`) must be connected for live social data.

## Which document became which agent

| Document | Agent |
|---|---|
| The AI Recipe Influencer Playbook · Klint AI | `klint-ai-influencer` |
| The $0 App Marketing Playbook · Klint AI | `klint-app-marketing` |
| The AI Marketing Engineer orchestrator playbook · 10 Agent Skills · Klint AI | `klint-brand-systems` |
| The Citation Outreach Kit · Klint AI | `klint-citation-outreach` |
| The Content Discovery Skill · Klint AI | `klint-content-discovery` |
| The Content Machine · Klint AI | `klint-content-machine` |
| The Cookbook Skill · Klint AI | `klint-cookbook-writer` |
| Higgsfield's Five Marketing Plays · Klint AI | `klint-growth-plays` |
| The AI Marketing Engineer Playbook · Klint AI | `klint-growth-systems` |
| The Keyword Gap Playbook · Klint AI | `klint-keyword-gap` |
| The 5-Rule Meta Ads Audit · Klint AI | `klint-meta-ads-auditor` |
| The Mindshare Arbitrage System · Klint AI | `klint-mindshare-arbitrage` |
| The Parasite SEO Playbook: 15 Sites · Klint AI | `klint-parasite-seo` |
| The Quote Post Playbook · Klint AI | `klint-quote-post` |
| The Search Console Regex · Klint AI | `klint-search-console` |
| The AI Marketing Engineer Stack · Klint AI | `klint-stack-setup` |
| The $2,000 TikTok Launch Plan · Klint AI | `klint-tiktok-launch` |
| The AI Video Factory: every prompt and skill · Klint AI | `klint-video-editor` |
| The AI Video Factory: Start Here · Klint AI | `klint-video-factory` |
| Use Claude to Build a Viral Content System | `klint-viral-system` |
| The Vox Video Factory · Klint AI | `klint-vox-video` |
| The YouTube Listicle Prompt · Klint AI | `klint-youtube-listicle` |

## Why the "orchestrator playbook" is not the orchestrator

"Orchestrator" is in that file's title but nowhere in its text. It is a training guide to ten marketing skills, and a near twin of "The AI Marketing Engineer Playbook": half of its topics appear in both. It has no routing, no hand-offs, and no mention of most of the other documents. Used as the orchestrator it would leave most of the team unreachable. Two of its ideas were kept for the whole studio: agents start in draft mode, and shared brand files come before content. Its own topics live in `klint-brand-systems`.

## How it stays safe

- Every specialist has a tool allowlist with no email, calendar, scheduler or ad-account tools. Those with `Bash` (video, setup, tracking and API work) could reach the network from a shell, so for them draft-only is an instruction and not a technical block.
- Spending, sending, publishing, installing and deleting wait for the user.
- Where a source gave weak advice, the agent says so and uses a safer rule. Examples: the day-3 ad check, TikTok revenue maths, and booking three quote posts up front.

## Source and rights

The documents belong to Klint AI and their authors, so they are not copied here. The agents describe the methods in new words and can read the originals from the user's own Google Drive. `klint-vox-video` is based on a prompt shared by Trey (@treyscalez).
