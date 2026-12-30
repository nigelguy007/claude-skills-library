# Notes: how the get-tau.com teardown was made

Date: 2026-12-30. Target build: Vercel deployment `dpl_41fSauhKs7ZyjM9Ck3S9j8PHGVD8`.

## What was fetched

Plain HTTP GET with a desktop browser user agent:

- `https://get-tau.com/` with response headers, `/robots.txt`, `/sitemap.xml`
- `/pricing`, `/support`, `/connectors`, `/linkedin-easy-apply-automation`, `/terms`, `/privacy`, `/blog`, `/welcome`
- One blog post, to read its structured data
- `/llms.txt`, `/.well-known/security.txt`, `/manifest.webmanifest` (all 404)
- 34 static assets under `/_next/static/` that those pages reference (28 JS chunks, 6 CSS files)
- `https://connect.get-tau.com/` and its `/robots.txt` (both 404; headers kept)

Public records:

- DNS over HTTPS for A, MX, TXT, NS, DMARC and the Resend DKIM selector; A record for `platform.get-tau.com`
- Certificate-transparency search for `%.get-tau.com`
- RDAP lookup for the connect host's IP address

The documented, no-sign-in MCP connector (`/connectors` tells anyone to add it):

- `initialize` and `tools/list` on `/mcp` and `/chatgpt/job-search/mcp`
- Three read-only calls with tiny limits: `list_hiring_startups`, `search_company_jobs`, `search_remote_jobs`

REA (reverse-engineering MCP server) over a local headless Chromium:

- `inspect_web_page` on `/`
- `analyze_web_bundle` on `/` and `/welcome`
- `analyze_javascript_application` on the downloaded chunk folder
- `inspect_analysis_view` to page routes, endpoints and vendor inferences

One web search for third-party mentions of the brand and legal entity.

## What was deliberately not fetched

- Every path `robots.txt` disallows: `/api/`, `/dashboard`, `/admin`, `/start`, `/login`, `/signup`, `/verify`, `/cv`, `/questionnaire`, `/connect-linkedin`, `/paywall`, `/unsubscribe`.
- No sign-up, no email entered, no CV uploaded, no checkout opened.
- No `/api` route was requested directly. Route names in the report come from reading public JS.
- `platform.get-tau.com` and `tau-jobs.vercel.app` were not requested.
- No source maps were requested.

Disclosure: loading `/` and `/welcome` in a real browser runs the site's own scripts, which make
their normal first-party calls for any visitor (the visit beacon and, on `/welcome`, most likely
a CSRF token and an empty guest-state read). Nothing was typed or submitted, so any guest
session created holds no data and expires under the site's 48-hour rule.

## How much REA contributed

Less than the request implied. REA's bundle analyzer recovered five route patterns, Next.js and
React fingerprints, and one low-confidence endpoint candidate (`/api/visit`). It missed
the other 18 API paths because the app calls them through a small wrapper,
`m(method, path, body)`, which REA's static request extractor does not follow. Those paths, the
step machine, the plan table and the hardcoded preview numbers came from string extraction and
reading the `/welcome` chunk directly. The stack findings came mostly from response headers, DNS
and the privacy policy's subprocessor list.

## Confidence

- **High**: framework and versions, hosting, edge, payments, email, analytics id, subprocessors, onboarding steps, plan table, connector tools, job-index coverage.
- **Medium**: how features map to vendors behind the paywall (form filling, tailoring, outreach).
- **Inferred**: the remote-browser streaming technology, the web server on the connect host, the claim that Tau shares a codebase with another Oria product.
- **Unknown**: server-side behaviour of every API route; the application engine; real user counts.

Everything describes one build on one day. The site changes often (Terms and Privacy were
updated four days before this capture; the connector page two days before).

## Raw captures

Not stored in this repository. The repository is public, and the captures are another company's
HTML and JavaScript. During the session they lived in the session scratchpad under `tau/raw`
(pages, headers, connector responses) and `tau/js/app` (chunks), about 2.7 MB in total. That
directory does not outlive the session.

## Re-running

1. Fetch the page list above with `curl -A "<desktop UA>"`, saving headers for `/`.
2. Extract `/_next/static/...` asset paths from the saved HTML and download them.
3. Start Chromium with `--remote-debugging-port` on loopback, open `/` and `/welcome`, and point REA's `analyze_web_bundle` at each tab.
4. Grep the chunks for `"/api/` and read the `/welcome` page chunk around the first hit.
5. POST `initialize` then `tools/list` to `https://get-tau.com/mcp` with `accept: application/json, text/event-stream`.
