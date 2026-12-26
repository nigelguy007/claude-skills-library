# idea-to-scale

27 subagents that take a product from idea to scale, run by the `/idea-to-scale` skill (`skills/nigelguy007_idea-to-scale/idea-to-scale`). The skill is the orchestrator, because subagents can't start other subagents.

| Division | Agents | Ends with |
|---|---|---|
| `discover` | framer, customer-researcher, market-validator, definer, risk-assessor, decider | Build, Pivot or Walk away |
| `build` | productiser, prototyper, engineer, hardener, release-planner, analyst | A released MVP and a data baseline |
| `launch` | strategist, video-writer, video-checker, outreach-writer, partner-scout, post-writer, day-director, leak-finder, investor-writer | A 3-day launch and one fix |
| `grow` | measurer, diagnostician, hypothesis-writer, experimenter, optimiser, scaler | Scale, Hold or Fix first |

Each agent's full name starts with its division, for example `launch-video-writer`.

## Install

Every installed agent's description is loaded into every session, so install only what you need:

```bash
./install.sh --agents --source nigelguy007_idea-to-scale
```

For the launch sprint alone, add `--division launch`. Agents load when a new session starts.

## Ground rules in every agent

- No invented customers, quotes, numbers or sources. Gaps are marked `[NEEDED: ...]`.
- Nothing is sent, posted, deployed or bought. People do interviews, filming, sending, posting and deciding.
- `scripts/venture_math.py` does the sums: views needed, funnel, idea score, priority and traffic lights.

## Credits

The methods are described here in new words. The sources are:

- Discover, Build and Grow: the [Product Lifecycle Framework](https://idea-to-scale.vercel.app/) by Chamilka Hewavitharana.
- Launch: The Launch Playbook by [@supernovalabz.ig](https://www.instagram.com/supernovalabz.ig/). Its statistics were checked at source, and the corrections are in the skill's `references/sources.md`.

Neither author made or endorsed this version.
