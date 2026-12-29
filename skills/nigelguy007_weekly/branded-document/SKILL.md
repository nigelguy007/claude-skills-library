---
name: branded-document
description: Puts The Disruptive AI Enabler logo, fonts and colours on a finished Word document such as minutes, a report, a proposal or an invoice, and exports a matching PDF. Use when the user says "add my branding", "put my logo on this" or "brand the minutes". Not for creating the document in the first place, JulieMango or client brands, flyers, or slide decks.
---

# Branded document

Changes how a document looks, never what it says.

## Steps

1. Check the brand. This skill is only for The Disruptive AI Enabler. If the document is for JulieMango or a client, stop and say so.
2. Get the Word file. If there is only a PDF, ask for the file it was made from. If the content is not written yet, write it first and get it agreed.
3. Fetch the logo and fonts. Paths here are relative to this skill's folder:
   `bash scripts/fetch_brand.sh WORKDIR`
4. Apply the branding to a new file:
   `python3 scripts/brand_docx.py IN.docx OUT.docx --logo WORKDIR/logo-onlight.png --label "Meeting minutes | 9 Dec 2026"`
   It also lists text and cell colours that were set by hand, which it leaves alone because they may carry meaning (red warnings). Ask before changing them.
   It prints what it replaced in every header and footer, including pictures and watermarks, and any box or heading colour it changed. If that text mattered (a reference number, a confidentiality line), tell the user.
5. Export and look: `soffice --headless --convert-to pdf OUT.docx`, turn each page into a picture with `pdftoppm -r 70 -png`, and view every page. Check the logo is on page 1, tables are readable and nothing has moved off the page.
6. Read the document once as its recipient. List anything that looks like a private working note (doubts, cash flow, "to confirm"). Do not delete it. Ask.
7. Give the user both files, Word and PDF.

## The user's rules

- Logo, font and branding come from thedisruptiveaienabler.com.
- Never change the original file.

## Brand facts

Headings Bricolage Grotesque, body Inter Tight. Ink `#0A0A0C`, copper `#A9673A`, amber `#D99A5C`, cream `#F5F0E6`. The site's logo has cream lettering for dark backgrounds, so white pages need the dark-lettering version that step 3 makes.

## Invoices

- Take the number, client details, payment details and terms from the user's last invoice. Never from memory, and never save them in this skill.
- Read back the number, total and due date before calling it finished.
- Ask whether any line has to be billed separately, such as an honorarium.

## Examples

**Good.** "Add my logo and branding to the minutes." The Word file is branded into a new file, every page is viewed, and Word and PDF come back with "The last section reads like notes to yourself. Remove it before you send this?"

**Good.** "Brand this proposal", with only a PDF attached. Reply: "I need the Word version to do this properly. Do you have it?"

**Bad.** The branding looks right, but a typo in a name was corrected and a paragraph tightened without asking.

## After a correction

If the user corrects the result, show the change to this file as a diff. Apply it only after their OK, then add a line to CHANGELOG.md.
