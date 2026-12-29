# weekly

Five skills for work that repeats, built from an audit of past sessions rather than from a wish list.

| Skill | Job |
|---|---|
| [`branded-document`](branded-document/) | Put The Disruptive AI Enabler branding on a Word file and export the PDF |
| [`document-sweep`](document-sweep/) | Find and remove a term across a set of files, and prove it's gone |
| [`outreach-draft`](outreach-draft/) | One short message to one named person |
| [`decision-sweep`](decision-sweep/) | What is waiting on you, as short questions |
| [`skill-intake`](skill-intake/) | Decide whether a new skill repo is worth adding |

This repo is public. Keep client names, payment details and contact details out of these files.

`branded-document` needs python-docx and LibreOffice. `document-sweep` needs lxml, and pymupdf for PDFs.

Tests, from the repo root: `python3 -m unittest tests.test_weekly_skills`

## Learning loop

After a correction, find the skill at fault, show the change to its `SKILL.md` as a diff, apply it only after the owner's OK, and add a dated line to its `CHANGELOG.md`. Installed copies in `~/.claude/skills` are overwritten by updates, so make the change here.
