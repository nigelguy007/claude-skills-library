---
name: competitor-watch
description: >-
  Monitor public competitor web pages (pricing, plans, features, homepage)
  on a schedule, keep dated snapshots, and write a change digest that keeps
  what actually changed (quoted before and after) separate from what it might
  mean. Ignores cosmetic churn like copyright years and cookie banners.
  Respects robots.txt. Use when the user says "watch my competitors", "did
  competitor X change their pricing", "competitor monitoring", "weekly
  competitor report", or wants to track rival websites over time.
---

# competitor-watch

A script takes the snapshots and does the comparison, so nothing in the report
is a guess. Claude reads the comparison and writes the digest.

```bash
python3 scripts/watch.py run --config competitors.json --state competitor-watch
python3 scripts/watch.py import --state competitor-watch --name Acme --url https://acme.example/pricing --file capture.md
```

Paths are relative to this skill's folder. `competitors.json` and the state
folder live in the user's project.

## 1. Set up (first time only)

1. Copy `templates/competitors.json` into the user's project and fill it with
   real competitors. Pick 1 to 3 pages each that matter: pricing, plans,
   features, homepage. More pages means more noise, not more insight.
2. Only public pages. Never add pages behind a login or paywall, and never
   work around a robots.txt block.
3. Run once. Every page comes back `first_snapshot`. That is the baseline;
   there is nothing to report yet. Say so.

## 2. Each run

1. Run `watch.py run`. It prints and saves `state/changes-<stamp>.json` with one
   entry per page: `status` is `changed`, `no_change`, `first_snapshot` or
   `error`, plus `added` and `removed` lines and `cosmetic_ignored`.
2. For an `error` or `warning` mentioning JavaScript: capture the page another
   way (Firecrawl scrape as markdown, or the browser skill), save the text and
   run `watch.py import` for that page. For `blocked by robots.txt`, drop the
   page and tell the user.
3. For each `changed` page, write a digest entry:
   - **Observed:** the `removed` and `added` lines, quoted exactly. Pair them
     where one replaced the other ("$79/month" became "$99/month").
   - **Type:** pricing, offer or package, product or feature, positioning,
     audience, proof (testimonials, logos, numbers), or call to action.
   - **Possible meaning:** one or two readings, labelled as interpretation,
     with low, medium or high confidence and why.
   - **Verify by:** what would confirm it.
   - **Relevance to us:** none, watch or act, tied to the user's own offer
     (ask once what it is and remember it in the report header).
4. Save the report as `reports/competitor-watch-<date>.md`: a three-line top
   summary (most important change, what to do this week, what to check next
   run), then one section per competitor, then a line listing unchanged pages
   and errors.
5. "No meaningful changes this run" is a valid report. Never inflate a wording
   tweak into a strategy shift, and never treat a change as proof a
   competitor's strategy is working.

## 3. Schedule it (only when the user asks)

Offer a weekly run once the first two runs work. Use the session's scheduled
task tool if there is one, with a prompt like "Run competitor-watch on
competitors.json and write this week's digest". Never schedule without the
user saying yes, and pick a weekday time outside 6 to 9am Pacific.
If they want the digest by email, create a draft for them to send; do not
send it yourself.

## Rules

- Do not copy competitor wording into suggestions for the user's own copy.
- Keep snapshots; they are the evidence. Don't delete old ones to tidy up.
- One request per page per run, at least 3 seconds apart on the same site.
