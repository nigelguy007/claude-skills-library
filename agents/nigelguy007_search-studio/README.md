# search-studio

One subagent, `seo-aeo-agent`, that runs the 23 SEO and AEO modules bundled in
the `seo-aeo` skill (`skills/takiw3_hermes-seo-aeo-agent`, from
[takiw3/hermes-seo-aeo-agent](https://github.com/takiw3/hermes-seo-aeo-agent), MIT).

It has two modes:

- **Task**: routes a request to the one to three modules that fit.
- **Full run**: works through all 23 in order. Each ends as `done`,
  `partial` or `blocked` (with the missing input) or `not_applicable` (with the reason) in a ledger
  that `run_ledger.py check` verifies.

It writes to `seo-aeo/<site-host>/<date>/` in the working directory. It never
publishes, sends, schedules or changes a live site.

Install (the skill must be installed too):

```bash
./install.sh --source takiw3_hermes-seo-aeo-agent
./install.sh --agents --source nigelguy007_search-studio
```

Then ask Claude Code to "use the seo-aeo-agent to do a full run on
https://example.com", or type `/seo-aeo audit https://example.com`.
