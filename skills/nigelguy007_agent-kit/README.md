# agent-kit

Two working agents built as Claude Code skills. Each one pairs a tested Python script (standard library only) with a SKILL.md that tells Claude how to use the script's output.

| Skill | What it does |
|---|---|
| [`kb-support-agent`](kb-support-agent/) | Answers support questions only from your approved documents, cites the section used, and hands off to a human in code when the answer is missing or the case is sensitive. Includes an eval runner and a deployable chatbot system prompt. |
| [`competitor-watch`](competitor-watch/) | Snapshots public competitor pages, compares each run with the last, ignores cosmetic changes, and produces a dated change digest. Respects robots.txt; JavaScript pages can be imported from a browser capture. |

Run the tests:

    python3 -m pytest -q kb-support-agent/tests competitor-watch/tests

Both were built to fill gaps found when mapping the guide "7 AI Agents You Can Build Using Claude Opus 5.5" against existing skills: the other five agents in it are already covered by installed skills.
