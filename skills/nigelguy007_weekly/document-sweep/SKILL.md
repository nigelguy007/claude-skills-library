---
name: document-sweep
description: Finds every mention of a word, name or phrase across a set of Word, PowerPoint, Excel, PDF and text files, removes or replaces it, then proves none are left. Use when the user says "remove X from this deck", "check it's not mentioned in any other document" or "replace the old name everywhere". Not for rewriting content, or for renaming things in code.
---

# Document sweep

Paths are relative to this skill's folder.

## Steps

1. Agree the term and every way it may be written: short form, full name, plural, old spelling. Run step 2 for each one.
2. Count first: `python3 scripts/sweep.py find "TERM" FILE_OR_FOLDER ...`
   It covers headers, footers, notes, comments, tracked changes, links, sheet names, properties and file names. Name every NOT CHECKED line to the user. Hidden files are ignored.
3. Look at the pages it lists as holding pictures. The script cannot read words inside a picture, and logos and exported slides are pictures.
4. Show the list, with a proposed wording for each place. Removing a term often breaks the sentence around it, so read each one. A swap also changes names like `TERM_ID` and web addresses, so if any are listed, edit by hand instead of using replace.
5. Change copies, never originals. For a straight swap in Word, PowerPoint or Excel: `python3 scripts/sweep.py replace "OLD" "NEW" IN OUT`. It changes words only and then lists what it left (formulas, sheet names, links, alt text) for you to fix by hand. Where a sentence needs rewording, edit it directly. For a PDF, change the file it was made from. If that is gone, edit the PDF and view the page.
6. Run step 2 again on the new files. Finished means zero found, zero not checked, and every picture page viewed.
7. Report a table: file, found, changed, left. Do not replace shared copies (Drive, email) until the user says so.

## The user's rules

- When a term is removed from one document, check every other attached document too, without being asked.

## Examples

**Good.** "Remove the old supplier's name from this deck too." All 12 files in the folder are checked, not just the deck. Reply: "4 mentions in 2 files, plus 1 inside the picture on slide 9. Here is the wording I suggest for each."

**Good.** One file is password-protected. Reply: "11 files are clean. I could not open budget.xlsx, so I can't say it is clean."

**Bad.** "Done, all removed", after checking only the text of the one file that was named.

## After a correction

If the user corrects the result, show the change to this file as a diff. Apply it only after their OK, then add a line to CHANGELOG.md.
