# Tau (get-tau.com) teardown

Generated 2026-12-30 from the public, unauthenticated surface only. Build observed:
Vercel deployment `dpl_41fSauhKs7ZyjM9Ck3S9j8PHGVD8`, Next.js build `7Hz7aLmIFoZtIy3mps8ne`.

**Scope note.** The Terms of Use (updated 2026-12-26) contain no reverse-engineering clause.
They do forbid probing systems without permission, and `robots.txt` disallows `/api/`,
`/dashboard`, `/admin`, `/start`, `/login`, `/signup`, `/verify`, `/cv`, `/questionnaire`,
`/connect-linkedin`, `/paywall` and `/unsubscribe`. None of those were requested. Everything
past the paywall (the job queue, the form filler, the remote-browser session) is therefore
inferred from public code and policy text, not observed. See `NOTES.md` for the exact fetch list.

## 1. TL;DR

- **What it is.** An AI job-application agent for LinkedIn Easy Apply, sold by Oria One Inc.
  (Delaware). It scores Easy Apply jobs against a CV, fills the forms and submits from the
  user's own LinkedIn account, with per-job approval by default and "Autopilot" on higher plans.
  $49 / $99 / $199 a month, 5-day card-required trial, 5 / 10 / 15 applications a day.
- **What it is under the hood.** A Next.js app on Vercel that glues bought parts together:
  Anthropic for CV parsing and drafting, Apify for LinkedIn job and profile data, GoLogin for
  the browser profiles that hold users' LinkedIn sessions, Neon Postgres, Resend, and Stripe
  plus Dodo Payments as merchants of record. The one piece that looks self-hosted is the
  remote-browser gateway at `connect.get-tau.com`.
- **Where the moat is.** Not in the stack; every layer is a vendor. What cannot be bought is
  the operating knowledge: keeping LinkedIn accounts unrestricted at a given daily volume,
  filling Easy Apply form variants reliably, and score quality. Distribution is the second
  asset: 133 blog posts, all dated October to December 2026 in the sitemap, and a free MCP
  connector for Claude and ChatGPT.
- **Weakest claims.**
  1. The onboarding preview shows "60+ open roles match you", "15+ people likely hiring" and
     "10+ hiring posts likely" before the email gate. In this build those three numbers are
     string literals in the client bundle, rendered whatever the search returns.
  2. "5,000+ candidates are already applying on autopilot." The domain's first TLS certificate
     in the public logs is dated 2026-08-28 and Autopilot is a Pro/Max feature. One web search
     found no outside corroboration.
  3. The whole product runs against LinkedIn's rules. Tau says so itself, which is unusual in
     the category, but it also admits it "cannot measure how much" its limits lower the risk.

## 2. Product overview and surfaces

| Surface | URL | What it is |
|---|---|---|
| Marketing site | `/`, `/pricing`, `/linkedin-easy-apply-automation`, `/connectors`, `/support`, `/terms`, `/privacy` | Next.js App Router route group `(marketing)` |
| Blog | `/blog` + 133 posts | SEO content, single listed author |
| Guest onboarding | `/welcome` | Route group `(welcome)`. No sign-up: CV, LinkedIn link or full name in, teaser matches out. Guest data kept 48 hours |
| App | `/dashboard/jobs`, `/dashboard/settings?tab=plan` (names seen in public code only) | Job queue, settings, billing portal link |
| Remote browser | `connect.get-tau.com` (iframe) | Where the user signs in to LinkedIn; Tau keeps the session |
| MCP connector | `https://get-tau.com/mcp`, `https://get-tau.com/chatgpt/job-search/mcp` | 9 read-only tools, no auth, no account |
| Other hosts named | `platform.get-tau.com` (in the connect host's `frame-ancestors`), `tau-jobs.vercel.app` (Vercel project alias) | Not fetched |

Onboarding state machine, from the public `/welcome` chunk:

```
entry -> pick -> scan -> roles -> companies -> countries -> search -> preview -> email -> code -> paywall
```

- **entry**: upload CV (PDF/DOCX, 4 MB max), paste a `linkedin.com/in/...` link, or type a full name.
- **pick**: a name lookup returns people with that name; the visitor picks themself.
- **scan**: profile read, with "Spotting your strongest story" and "Estimating seniority" copy.
- **roles**: up to 15 role rows (ids `s1`-`s6` suggested, `own-1`-`own-9` user-added), up to 8 picked.
- **companies**: size (5 buckets), industry (12), market (b2c, b2b, marketplace, enterprise).
- **countries**: 33 options (US, UK, "Anywhere in the EU", EU members, CA, CH, NO) and remote / hybrid / on-site.
- **search / preview**: live LinkedIn search with a fallback to "Tau's own job index"; teaser cards.
- **email / code**: one-time code, no password; creating the code creates the account.
- **paywall**: plan pick, then hosted checkout, then `/dashboard/jobs`.

## 3. Feature inventory

Confidence: **High** = named subprocessor or explicit code path. **Medium** = policy text plus matching header or string. **Inferred** = reasoning only.

| Feature | Claim | Likely implementation | Confidence |
|---|---|---|---|
| CV to structured profile | "Your CV becomes a structured profile you can edit" | Upload to a multipart endpoint, parsed by Anthropic models | High (privacy policy names Anthropic "including parsing CVs") |
| LinkedIn profile import | Paste link or type name, "we'll read your public LinkedIn profile" | Apify actor for people search and profile read, with a daily cap | High (client error codes `cap`, `disabled`, `no_results`; Apify is a named subprocessor) |
| Job discovery | "Scans the whole LinkedIn": vacancies, hiring posts, hiring managers | Apify live LinkedIn search; fallback to an in-house index. Reasons exposed to the client: `not_approved`, `owner_cap`, `apify_cap`, `source_error` | High |
| Own job index | Not marketed on the site; exposed through the connector | Weekly snapshot of about 94-100 large companies' ATS boards (Greenhouse URLs observed), 47 AI startups / 183 roles in UK and Europe, daily pulls from Himalayas, Jobicy and Remote OK | High (connector responses, snapshot dates 2026-12-28 and 2026-12-30) |
| Fit score | 0-100 "Match" per job, minimum-score bar for Autopilot | LLM scoring against the parsed profile and preferences | Medium |
| Easy Apply form fill | "Forms filled from your profile, questionnaire and answers" | Browser automation inside a GoLogin cloud profile holding the user's LinkedIn cookies; saved-answer store (work authorization, languages, education, salary currency) | Medium (GoLogin named for "connected browser profiles"; enums in public bundle) |
| Ask-don't-guess | Uncertain questions return to the user; application waits | Queue of pending questions, daily digest email | Medium |
| Autopilot (Pro, Max) | Auto-approve at or above a minimum score, inside the daily limit | Scheduler plus rate limiter; "Tau searches every morning" | Medium |
| Tailored CV (Pro, Max) | Reorders the CV per job, "only facts already in your resume" | Anthropic rewrite with a constraint prompt, rendered to a file | Medium |
| Outreach (Max) | Drafts a note to the hiring manager, user approves | Hiring-manager lookup via Apify, Anthropic draft, sent through the LinkedIn session | Medium |
| LinkedIn connect | "Sign in once in a secure browser window that Tau runs" | Remote browser streamed into an iframe from `connect.get-tau.com` over WSS | High for the shape, Inferred for the streaming tech |
| Billing | Trial, three tiers, cancel in portal | Stripe Checkout; Link (Stripe) or Dodo Payments as merchant of record by country | High |
| MCP connector | Job search and resume checks inside Claude / ChatGPT, no account | Stateless JSON-RPC route on the same Vercel app; deterministic tools, no LLM call | High |

Connector tools (all flagged read-only, idempotent): `search_startup_jobs`, `search_company_jobs`,
`search_remote_jobs`, `link_job_site_searches`, `list_hiring_startups`, `check_resume`,
`compare_resume_to_job`, `plan_follow_ups`, `calculate_search_funnel`.

## 4. Pricing and monetization

| Plan | Price | Daily apps | Monthly cap | Searches | Autopilot | Tailored CV | Outreach |
|---|---|---|---|---|---|---|---|
| Trial (5 days, card required) | $0 | 5 | none listed | 3 | yes | yes | no |
| Starter | $49/mo | 5 | 100 | 1 | no | no | no |
| Pro (recommended) | $99/mo | 10 | 300 | 3 | yes | yes | no |
| Max | $199/mo | 15 | none listed (15/day is about 450) | 5 | yes | yes | yes |

- Cost per application at full use: Starter $0.49, Pro $0.33, Max about $0.44.
- Starter's daily limit (5 x 30 = 150) is higher than its monthly cap (100). A daily user hits the cap around day 20.
- The trial is Pro with Starter's daily limit. Users who like Autopilot in the trial lose it on Starter, which pushes them to $99.
- No annual plan, no refunds for partial periods (the merchant of record may refund under its own policy).
- Unit economics read: per application the variable costs are an LLM call or three, an Apify run share and browser-profile minutes. At $0.33-$0.49 revenue per application the gross margin should be comfortable unless LinkedIn friction forces retries.
- The public bundle carries a `billing.mode` of `mock` or `stripe`, and a "No card asked. Nothing is charged." branch for mock mode. Mock mode is presumably for staging or pre-launch; it is not what the marketing pages describe.

## 5. Tech stack

| Layer | Finding | Evidence |
|---|---|---|
| Framework | Next.js 15.5.23, App Router, React 19.2 canary, webpack | `window.next` version string and reconciler version in public chunks; `x-matched-path`, `vary: rsc` headers |
| Hosting | Vercel, region `iad1`, project `tau-jobs` | `x-vercel-id`, `?dpl=` asset parameter, `tau-jobs.vercel.app` in the visit tracker's own-host list |
| Edge | Cloudflare proxy and DNS in front of Vercel | `server: cloudflare`, `cf-ray`, Cloudflare nameservers, email-obfuscation script |
| Database | Neon Postgres | Privacy policy, section 5 |
| LLM | Anthropic | Privacy policy, section 5 |
| LinkedIn data | Apify | Privacy policy; `apify_cap` reason code in the client |
| Browser profiles | GoLogin | Privacy policy |
| Remote browser gateway | Separate host, 155.117.44.206, not behind Cloudflare; strict CSP with `connect-src 'self' wss://connect.get-tau.com`; `frame-ancestors` limited to the main and platform hosts | Response headers on `/` of that host (a bare 404); `alt-svc: h3` with a 30-day max-age suggests Caddy (inferred) |
| Auth | Custom email one-time-code, no third-party auth SDK | `request-code`, `verify`, `resend-code` paths in the bundle; no Clerk, NextAuth or Supabase fingerprints |
| CSRF | Double-submit cookie `oria_csrf` and header `x-csrf-token`, signed token (`43.43` base64url), global `fetch` wrapper that retries once on 403 | Root layout chunk |
| Validation | Zod schemas shared with the client | `/welcome` chunk |
| UI | Tailwind plus hand-written BEM-style CSS (`tau-`, `wl-` prefixes), GSAP, Framer Motion | CSS and chunk fingerprints |
| Payments | Stripe Checkout and billing portal; Link (Stripe) and Dodo Payments as merchants of record | `form-action` in CSP, Terms section 4, allow-list of checkout hosts in the bundle |
| Email out | Resend on Amazon SES | `resend._domainkey` DKIM record, `send.` subdomain SPF `include:amazonses.com` |
| Email in | Namecheap Private Email | MX records |
| Analytics | GA4 `G-ZZC9LCHE2S` with Consent Mode; first-party beacon `POST /api/visit` (UUID, landing path, UTM, referrer host), skipped when Global Privacy Control is set | Home HTML, root layout chunk |
| Shared codebase | Cookie `oria_csrf` and storage key `oria-theme` carry the parent company's name, not the product's | Bundle strings. Suggests Tau sits on a shared Oria platform or was renamed (inferred) |

API route names seen in public code (listed, never called): `/api/visit`, `/api/auth/csrf`,
`/api/auth/request-code`, `/api/auth/verify`, `/api/auth/resend-code`, `/api/welcome`
(DELETE = discard), `/api/welcome/state`, `/cv`, `/lookup`, `/linkedin`, `/prefetch`, `/pick`,
`/prefs`, `/search`, `/preview`, `/step`, `/finish`, `/api/billing/checkout`, `/api/plan/mock`.

## 6. Inferred data model

```
Visit            id (uuid), landing_path, utm_*, referrer_host
GuestSession     48h TTL; step; mode; timezone
├─ Resume        parsed CV or LinkedIn profile (experience, languages, seniority estimate)
├─ Prefs         roles[{id, title, keywords, level}], picked[<=8], sizes[], industries[],
│                markets[], countries[<=12], modes[remote|hybrid|onsite]
└─ SearchRun     status (not_run|queued|loading|results|failed), phase (index|final),
   │             source (index_only|live), reason (not_approved|owner_cap|apify_cap|source_error)
   └─ Match      matchId, title, company, logoUrl, place, pay, score 0-100
Account          email (one-time-code login)
├─ Billing       mode (mock|stripe), trial, subscribed, mor, paywallDue, tier (trial|starter|pro|max)
├─ Profile       editable structured profile
├─ Questionnaire work authorization (citizen|permanent|visa), language level, education,
│                salary currency (USD|GBP|EUR|CHF|CAD), saved answers
├─ LinkedInLink  GoLogin profile id, session cookies, connected/disconnected
├─ Search (1|3|5 by plan) -> Job -> Approval (user | autopilot at min score)
│     └─ Application  answers filled, tailored CV file, status
├─ Question      pending items only the user can answer; daily digest
└─ OutreachDraft hiring manager, note, approved/sent (Max)
JobIndex         weekly company-board snapshot, weekly startup list, daily remote-board pull
```

## 7. Go-to-market

- **SEO at volume.** 133 posts; by sitemap `lastmod`: 4 in October, 41 in November, 88 in December 2026. 72 slugs end in `-era-<8 hex>`, a generator signature. One listed author. Competitor-name pages target AIApply, LazyApply, Simplify, Teal, JobCopilot, Jobright, Jobscan and LoopCV; 40 slugs contain "linkedin".
- **AI-assistant distribution.** The MCP connector gives away job search and resume checks without an account, and the connector page promotes directory listing in Claude and ChatGPT. It is a top-of-funnel channel with near-zero marginal cost because the tools do no LLM work.
- **Reverse-trial funnel.** Value first (matches before sign-up), email gate, then a card-required trial that includes Pro features.
- **Positioning.** "Matched, not mass": a 15-a-day ceiling framed as account safety, against tools advertising up to 1,500 a day. Cites Huntr Q2 2026 data and labels it self-reported and non-causal.
- **Candour as a wedge.** The site states plainly that LinkedIn forbids this kind of automation.

## 8. Stress test

1. **Hardcoded teaser numbers.** `"60+"`, `"15+"` and `"10+"` are constants in the `/welcome` chunk, rendered as the headline of each preview card. Real job rows and the "+N more, ranked by fit" footer come from the search; the headline does not. The people and posts cards are placeholders built from companies in the job results and are labelled "Estimate"; the jobs card ("Easy Apply, last 30 days") is not.
2. **"5,000+ candidates ... on autopilot."** Unverified. First certificate for the domain: 2026-08-28. One web search for the brand and legal entity returned only the company's own pages. That is thin evidence of absence, not proof the number is wrong.
3. **Hero salaries.** "New offer - Stripe EUR 320,000" and similar carry a small "Illustrative examples, not Tau customers" label. Honest, and easy to miss.
4. **"Scans the whole LinkedIn."** The client has four separate reasons to fall back from live LinkedIn search to the in-house index, including a per-user daily cap and a global Apify cap. The index covers roughly 100 companies plus a 200-role startup list. On a capped day, "the whole LinkedIn" is that index.
5. **Platform dependence.** LinkedIn can end the product by tightening detection. GoLogin is anti-detect tooling; using it is an admission that the traffic has to look human. Tau's own text: "we cannot measure how much it lowers the risk."
6. **Security posture versus what it holds.** Tau stores LinkedIn session cookies. Against that: the enforced CSP is only `frame-ancestors 'none'; base-uri 'self'` (the full policy is report-only and allows inline scripts), DMARC is `p=none`, there is no `security.txt`, no trust page and no SOC 2 statement. HSTS, `nosniff` and frame blocking are in place.
7. **`/api/plan/mock` in the production bundle.** A client-callable route that takes a tier. Whether the server refuses it in production was not tested and should not be by an outsider. If this is your product, check it.
8. **Scaled content.** 88 posts carry a December `lastmod`, close to three a day if that date tracks publication (the one post checked was published 2026-12-17). One byline plus generator-style slugs is the pattern search engines' scaled-content policies target.
9. **Connector privacy claim.** "Does not send your text to any other company or AI model" is consistent with the tool design (counting and matching, no generation). Not verifiable from outside.

## 9. What it would take to build a competitor

| Capability | Buy or build | Vendor seen here |
|---|---|---|
| Web app and hosting | Buy | Vercel, Cloudflare |
| Database | Buy | Neon |
| CV parsing, scoring, drafting | Buy | Anthropic |
| LinkedIn job and profile data | Buy | Apify |
| Persistent logged-in browser profiles | Buy | GoLogin |
| Streaming a remote browser into the page for login | Build (or adopt an open-source remote-browser stack) | Self-hosted at `connect.` |
| Easy Apply form filler | Build | In-house |
| Payments and tax | Buy | Stripe (Link as merchant of record), Dodo Payments |
| Transactional email | Buy | Resend |
| Job index for fallback and the free connector | Build, cheaply | Public ATS boards and remote-board APIs |

What cannot be bought: tolerance data (what volume and pacing keeps accounts alive), form-fill
reliability across Easy Apply variants, answer quality on screening questions, and the SEO and
assistant-directory footprint. A competent small team could reproduce the visible product in
weeks. Reproducing the account-safety record takes months of live accounts, and LinkedIn
controls whether that record keeps its value.
