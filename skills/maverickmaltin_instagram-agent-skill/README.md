# The Instagram agent skill

Connect Claude to your Instagram. Thirteen free Claude skills, each doing a
different job on your account:

- **Reel scripts** off 26 proven hook formulas, with your hook **scored before
  you film it**.
- **Comments** on other people's posts and **replies** to the comments on yours.
- A **profile rewrite**, so more of the people who visit follow you.
- A **weekly plan**: what to post, when to post it, and who you're creating it for.
- **The virality skill**: finds the reels blowing up in your niche right now,
  breaks down why they went viral (the hooks, the structures), and turns that
  into brand new scripts written in your voice for your audience.
- **The humanizer**: strips the em dashes, the AI-sounding words and the
  invisible characters out of every draft, then scores it on five AI-detection
  checks.

Free, MIT. No signup, no API key. **Nothing gets posted until you say yes.**
These skills write. You post.

Built on [Jake Schincariol's instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill),
which did the hard work. This copy keeps his 13 skills and tools and adds a
one-line install, a virality skill that writes full scripts, and a few fixes
([what's different](#whats-different-in-this-copy)).

## Install in 30 seconds
1. Open the **Claude desktop app** and click **Code**. Under the message box,
   keep **Local** picked and choose a folder.
2. Paste this link and say **install this skill**:

```
https://github.com/maverickmaltin/instagram-agent-skill
install this skill
```

3. Start a new Code chat and try it: *write me a reel about* and one idea.

You need a paid Claude plan (Pro or higher), because the Code tab isn't on the
Free plan. It has to be **Code**: pasting the link into a normal chat doesn't
install anything.

### What "install this skill" does

It puts the 13 skill folders in `~/.claude/skills/`, where Claude Code finds
personal skills in every session. On a Mac, Linux, or Windows with Git Bash,
that's one command:

```bash
mkdir -p ~/.claude/skills && cd ~/.claude/skills && curl -fsSL https://github.com/maverickmaltin/instagram-agent-skill/archive/refs/heads/main.tar.gz | tar -xz && cp -R instagram-agent-skill-main/skills/ig-* . && rm -rf instagram-agent-skill-main && ls -d ig-*
```

It downloads this repo, copies the 13 `skills/ig-*` folders across, deletes the
download and lists what's installed: `ig-audit` to `ig-viral`. Cloning the repo
and copying the same folders does the same thing. `templates/voice.md` stays
where it is: the skills write your own voice file from your reels the first
time.

After installing:

- **New skills show up in a new Code chat.** If typing `/ig-` shows nothing,
  start one, or type `/reload-skills`.
- **Python 3 runs the tools** (the hook scorer, the beat sheet, the humanizer's
  scores). Check with `python3 --version`. On a Mac, if it's missing, a box
  from Apple offers to install it for free.
- **The virality skill needs Claude in Chrome** (next section).

To remove it all: `rm -rf ~/.claude/skills/ig-* ~/.claude/instagram` (the
second folder holds your voice file, swipe file and log).

### Other ways to install

- **As a plugin**, inside Claude Code: `/plugin marketplace add maverickmaltin/instagram-agent-skill`,
  then `/plugin install instagram-agent@instagram-agent-skill`. Plugin commands
  get a prefix: `/instagram-agent:ig-reel`.
- **For one project only:** copy the `skills/ig-*` folders into that project's
  `.claude/skills/` instead.
- **No Claude Code?** Paste any single `SKILL.md` at the top of a chat and it
  runs as a mode. You lose the Python tools (the hook scorer, the beat sheet,
  the humanizer's scores), which is most of the point of `/ig-reel` and
  `/ig-human`.

## Connect Chrome for the virality skill

The virality skill reads reels the way you do: in your own Chrome, where you're
already logged in to Instagram. It uses the free
[Claude in Chrome](https://support.claude.com/en/articles/12012173) extension,
which comes with paid Claude plans.

1. In Chrome, add **Claude in Chrome** from the Chrome Web Store and sign in
   with the same Claude account.
2. In the Claude app, open **Plugins > Connectors** (**Customize > Connectors**
   on some accounts) and switch on **Claude in Chrome**.
3. Log in to Instagram in that Chrome yourself.

Then start a new Code chat and say: *find the reels blowing up in my niche right
now, figure out exactly why they went viral and turn them into brand new
scripts in my voice.*

If Claude opens its own built-in browser instead, Instagram won't be logged in:
say "use my Chrome", or set **Preferred browser** to Chrome in the app's
Settings. In Claude Code in a terminal, start it with `claude --chrome`.

The skill only reads: it never likes, follows, comments, DMs or posts, and it
never asks for your password.

## Try these first

| Say this | What you get |
| --- | --- |
| `/ig-reel` + one idea | Three hooks from 26 formulas, scored, then the full script, on-screen text and a timed beat sheet |
| *Find the reels blowing up in my niche right now, figure out exactly why they went viral and turn them into brand new scripts in my voice* | The virality skill: the top reels in your niche, why each one worked, and three new scripts in your voice |
| *Plan my week on Instagram* | What to post each day, when, who each post is for, and 10 accounts to engage with |
| *Rewrite my profile, my handle is @you* | A score out of 100 and the rewrites, fix-first |
| `/ig-comment` + a post you pasted | Two comment options, different types, humanized |
| `/ig-reply` + your comments | Every comment sorted, replies written in the order that matters |

The first time, a skill asks for three of your own reels (or captions) and
writes `~/.claude/instagram/voice.md` from them. Every skill reads that file,
so everything after sounds like you. You can also fill in
[`templates/voice.md`](templates/voice.md) yourself.

## The thirteen

| command | what it does |
| --- | --- |
| `/ig-reel` | One idea into a Reel. Three hooks from [26 formulas](skills/ig-reel/hooks.json), scored before you film, then the script, the on-screen text and a timed beat sheet. |
| `/ig-viral` | **The virality skill.** Finds the reels blowing up in your niche right now, ranks them by how far each beat its own account's usual views, breaks down why they went viral, and writes brand new scripts in your voice. |
| `/ig-caption` | The caption, linted. Shows you the 125 characters the feed actually shows before the tap. |
| `/ig-carousel` | Swipe posts. The cover that earns the swipe, slide copy, and the 1080x1350 files. |
| `/ig-story` | The daily story sequence, which sticker does which job, and the DM funnel that starts with them moving first. |
| `/ig-profile` | Scores your profile against a [12-part rubric](skills/ig-profile/rubric.json) out of 100, then rewrites it in fix-first order, so more of the people who visit follow. |
| `/ig-plan` | Plans your week: what to post, which format, when, who each post is for, and the 10 accounts to engage with. |
| `/ig-human` | **The humanizer.** Kills the em dashes and AI-sounding words, strips the invisible characters, scores the draft on five AI-detection checks. See below. |
| `/ig-comment` | Comments on other people's posts. Nine types, picked by what the post actually is. Never "🔥🔥🔥". |
| `/ig-reply` | Replies to the comments on your posts. Sorts into keyword / lead / substance / question / support / noise, then writes in that order. |
| `/ig-dm` | The keyword delivery, the first message, the collab pitch, and the two follow-ups. Two. |
| `/ig-repurpose` | One video, podcast or newsletter into a week of reels and carousels that each stand alone. |
| `/ig-audit` | Post-mortem on what you already posted. Ranks by outlier multiple and sends per reach, not views. |

## The five tools that actually run

No dependencies, no network, nothing uploaded. They run on your machine, on
your text. Claude runs them for you inside the skills; to run one by hand, use
the paths below from the repo folder (or `~/.claude/skills/` once installed).

### Hooks

```bash
python3 skills/ig-reel/hookscore.py hooks.txt          # rank your options
python3 skills/ig-reel/beats.py script.txt --target 30 # time it before you shoot it
```

```
HOOK RANKING
==============================================================================
->  85.6 STRONG  Nobody tells you that your first 30 reels are supposed to f...
        weakest: SPECIFICITY (75)
    81.4 STRONG  I lost $18,000 because of one missing contract.
        weakest: ADDRESS (70)
    54.4 OK      Stop scrolling if you want to grow on Instagram in 2026 🔥
        weakest: STAKES (70)
        dealbreaker: Opens with "stop scrolling". Asking for attention proves
                     you have not earned it.
     9.6 WEAK    Hey guys, today I wanted to talk about content strategy
        weakest: FRONTLOAD (0)
        dealbreaker: Greeting. Nobody came to the feed to be greeted.
```

`beats.py` estimates how long each line takes to say, stacks them into
timecodes, and flags the four things that kill a Reel in the edit: a hook that
runs past three seconds, a beat long enough for the viewer to leave, a run of
lines with nothing concrete in them, and no loop back to the first line.

```
BEAT SHEET  ·  73 words  ·  ~26.6s at 165 wpm  ·  target 30.0s
========================================================================
  0:00.0   2.9s  HOOK    I lost $18,000 because of one missing contract.
  0:02.9  14.6s  MID     Here is the exact clause I now put in every single...
                         ^ 14.6s on one beat
  0:17.4   2.9s          Section 4. Payment on delivery, not on approval.
  0:20.4   2.9s          Approval is a feeling. Delivery is a date.
  0:23.3   3.3s  CTA     That one word change is worth $18,000 to me.
------------------------------------------------------------------------
  - Beat 2 runs past 4s. Either split the line or change what is on screen
    inside it. A static frame is where people leave.
  - Loops: the last beat repeats "$18,000" from the hook. Second watches are
    free reach.
  - 3.5s under target. Either add 9 words or shoot it short. Short is usually
    right.
```

### The caption

```bash
python3 skills/ig-caption/caption.py caption.txt --keywords "client contracts,freelance pricing"
```

Instagram gives a caption about 125 characters in the feed and hides the rest
behind a tap. Almost every caption that fails, fails there. So the first thing
this prints is that window, as a box, the way a scrolling stranger reads it:

```
  WHAT THE FEED SHOWS
  +------------------------------------------------------+
  | I lost $18,000 because of one missing clause in a    |
  | contract, and the worst part is that I had read the  |
  | thing twice before I si                              |
  +-------------------------------------------- ... more +

  PASS  LENGTH            389 / 2200 characters
  WARN  FIRST LINE        133 characters, so it gets cut at 125 mid-thought
  PASS  HOOK IS CONCRETE  2 numbers or names in the visible window
  PASS  HASHTAGS          3 tags: #freelance #contracts #agencyowner
  PASS  ONE ASK           one call to action: comment a keyword
  WARN  SEARCH TERMS      1/2 present. Missing: client contracts
```

It enforces the current hashtag cap, which is **five per post**, not thirty.
Instagram cut it on 18 December 2025.

### The humanizer (`/ig-human`)

```bash
python3 skills/ig-human/humanize.py draft.txt --report # clean it, show every change
python3 skills/ig-human/detect.py draft.txt            # score it, five checks
python3 skills/ig-human/detect.py before.txt after.txt # prove the delta
```

**What comes out automatically:**

- **Invisible characters.** Zero-width spaces and joiners, word joiners, soft
  hyphens, byte-order marks, Unicode tag characters, invisible separators,
  non-breaking and narrow spaces. Your keyboard does not make these. They
  survive copy-paste and they are invisible in every editor you own.
- **Typography.** Em dash to comma, en dash to hyphen, curly quotes to
  straight, ellipsis to three dots, and the orphaned punctuation that leaves.
- **The lexicon.** 154 stock words and phrases with plain-English replacements.
  The last block of it is Instagram-specific: "stop scrolling", "in today's
  video", "follow for more", "tag someone who needs this", "the algorithm
  loves", "run don't walk". It lives in
  [`slop.json`](skills/ig-human/slop.json) and it is meant to be edited.

**What gets flagged instead of fixed:** "It's not just X, it's Y", rule-of-three
triads, the video preamble, emoji bullet lists, three shouted words in a row,
hashtag walls, reflex follow bait, uniform sentence length. Changing the shape
of a sentence needs judgement, so those come back for a rewrite rather than
getting mangled by a regex.

Run against a caption written to be as bad as possible:

```
  BURSTINESS    ###################.....  78.4
  SPECIFICITY   #############...........  53.6    3.4 concrete markers per 100 words
  SLOP DENSITY  ........................   0.0    20 stock terms, 23.0 per 100 words
  FINGERPRINT   ################........  68.7    1 em dash
  VOICE         #################.......  70.0    9 structural tells
  ------------------------------------------------------------
  HUMAN SCORE   ########................  32.5   FLAGGED
```

After `humanize.py`, with the flagged structures still unrewritten:

```
  HUMAN SCORE   ###################.....  79.7   PASS    (+47.2)
```

### The swipe file (inside the virality skill)

```bash
python3 skills/ig-viral/swipe.py captured.tsv --out ~/.claude/instagram/swipe.md
```

Raw views are not evidence. A 2,000,000-follower account doing 400,000 views
had a quiet Tuesday. A 4,000-follower account doing 400,000 views found
something. `swipe.py` ranks on the multiple over each account's own median,
names the hook formula, and prints what separates the top third from the
bottom third.

```
SWIPE FILE  ·  4 reels  ·  4 accounts  ·  baseline: account median
==============================================================================
    60.0x  hook  57  #9  The Steal              @c                 180,000
           "steal this four line follow up it took me two years"
    37.5x  hook  86  #3  Nobody Tells You       @a                 412,000
           "nobody tells you that your first 30 reels are supposed to flop"
     1.3x  hook  13  -   unclassified           @b               1,200,000
           "in this video I am going to show you my morning routine"
```

## What Jake actually measured, which is the part worth reading

*Jake Schincariol's notes from building the hook scorer, in his words.*

I did not want to publish a hook scorer on the claim that it feels right, so I
tested it. The corpus is **74 real short-form hooks**: the first three seconds
of the auto-caption track from the top eight and bottom eight performing shorts
on each of five channels, view counts from 931 to 550,000.

They are YouTube Shorts rather than Reels, because Instagram does not hand you
view counts you can collect without logging into somebody's account, and
scraping it would violate the Terms this repo tells you not to violate. The
hook grammar is the same and the sourcing is public. That is a real limitation
and it is stated here rather than buried.

**Three results, two of them uncomfortable:**

**1. It catches bad hooks well.** Against ten hooks written deliberately badly,
AUC 0.83, and nine of the ten scored below the median of the real corpus. If
your hook opens on a greeting, a preamble or nothing concrete, this tells you.

**2. It does not pick winners.** Separating a good creator's hits from that
same creator's misses: **AUC 0.56, where 0.50 is a coin flip.** Of the five
checks, only SPECIFICITY separated the bands meaningfully, by 60 points of
median. STAKES and ADDRESS had identical medians in both bands, which means on
this corpus they measured nothing.

So the honest use is: kill the obviously weak hooks before you shoot them, then
trust your own retention graph. Nothing that reads text can tell you which of
two decent hooks will travel, because that is decided by your face, your edit,
your audio and who Instagram shows it to.

**3. The formula classifier was broken and the test is what caught it.** The
`match` regexes in `hooks.json` were written off my own templates, and they
named **8%** of real hooks. People do not speak in templates. Rewriting them
against actual transcribed speech took it to **49%**, and four formulas went
into the set because they kept appearing and were not there: Contrarian Flip,
The Statistic, The Reveal, Someone Else's Result, plus The Superlative. On the
other 51% it abstains, which is correct: a lot of short-form is podcast clips
that have no hook formula at all.

One fixed bug worth naming: `SPECIFICITY` only counted digits, so "zero
dollars" and "three marketing books" scored as having nothing concrete in them.
Spoken hooks say their numbers out loud.

If you re-run this on a bigger or cleaner corpus and get a different answer, I
would rather know. The measurement script is not in the repo because it depends
on `yt-dlp`, but the method is four lines and is written out in
[`/ig-viral`](skills/ig-viral/SKILL.md).

## The fine print, which is the honest part

**These skills do not post to Instagram.** There is a real Content Publishing
API for Professional accounts, and it needs a Meta developer app, a linked
Page, a long-lived token and app review, which is not a thing a skill can hand
you. Everything else people use to automate posting, commenting, following or
DMing is browser automation or a third-party tool, and both violate
[Instagram's Terms of Use](https://help.instagram.com/581066165581870) and get
accounts action-blocked. So every skill here ends the same way: a copy-ready
block, and you post it. That is not a limitation bolted on afterwards, it is
the design, and it is why the approval gate is real rather than a setting.

The one exception is keyword auto-replies in DMs, which Instagram supports
through its own tools and approved partners, and which only fire after somebody
comments first. `/ig-dm` says where that line is.

**`/ig-viral` reads, it does not scrape.** Ten accounts, a dozen reels each, at
human speed, with you driving your own browser. It never asks for your password
and never logs in as you. Automated collection at volume is the thing that gets
accounts restricted, and a crawler is not what this is.

**The five detection checks are local heuristics, not detector APIs.** They are
modelled on the signals public detectors key on and they run entirely on your
machine. They are not GPTZero, Originality, Copyleaks, Winston or Turnitin,
they do not call those services, and they cannot promise those verdicts. Fixing
what they measure tends to move those numbers, because they are measuring the
same underlying things. That is the whole claim. Nobody can honestly sell you
"undetectable", and anybody who does is selling you something.

**The invisible-character pass is real and it is narrow.** It removes the
zero-width and format characters that end up in generated text and survive a
copy-paste. That is a genuine, checkable fingerprint. It is not a claim about
defeating a cryptographic watermarking scheme, and this repo does not make one.

**Nothing here fabricates.** No invented metrics, clients or outcomes go under
your name. If a draft needs a number you have not given, it comes back with
`{{your number}}` in it and a flag, every time.

**Platform numbers go stale.** The hashtag cap moved from 30 to 5 in December
2025 while this repo was being written, and the linter had the old number in it
until the fact got checked. If something here contradicts what Instagram is
doing when you read it, Instagram is right.

## Files

```
skills/ig-reel/hooks.json          26 hook formulas: template, example, on-screen line,
                                   what it is for, how it gets ruined, and a match regex
skills/ig-reel/hookscore.py        the five-property hook panel
skills/ig-reel/beats.py            script to timed beat sheet
skills/ig-caption/caption.py       the truncation preview and the caption linter
skills/ig-human/slop.json          the lexicon: 154 terms, 18 invisible classes, 16 tells
skills/ig-human/humanize.py        the three cleaning passes
skills/ig-human/detect.py          the five-check panel
skills/ig-viral/swipe.py           outlier ranking and formula classification
skills/ig-profile/rubric.json      the 100-point profile score
templates/voice.md                 your voice profile. Fill this in first.
```

## What's different in this copy

Everything above is Jake's work. Changes in this copy, Dec 2026:

- **One-line install from the Code tab.** Paste the link and say "install this
  skill". It works on a fresh setup (creates `~/.claude/skills` if it's missing)
  and doesn't need git.
- **The virality skill goes further.** It finds the accounts in your niche
  itself, says why each top reel went viral (hook, structure, how far it beat
  its account), and writes three full scripts in your voice, each with a scored
  hook and a beat sheet. It reads through your own Chrome and never clicks like,
  follow, comment or DM.
- **The weekly plan says who each post is for.**
- **The profile skill can read your profile** in your browser instead of asking
  for screenshots.
- **Fixes:** the Python tools are found from any folder (`${CLAUDE_SKILL_DIR}`),
  dollar amounts in the skills no longer get garbled by Claude Code's argument
  substitution, and `swipe.py --out swipe.md` no longer crashes.
- **The humanizer says when its score misleads:** very short text like a bio,
  words a draft names on purpose, and reel scripts written one beat per line
  (it now scores a script as spoken sentences).
- **Humanizer fixes from a real run:** curly apostrophes no longer hide AI
  phrases or contractions from the score, "delve into" counts once instead of
  twice, spelled-out numbers ("five times") count as specifics like digits do,
  and deleting a phrase no longer leaves stray punctuation behind ("But,
  that's").
- **Fixes from the reel and plan runs:** the humanizer no longer drops the
  comma at the end of a line or capitalises a beat that carries on a sentence
  (it said "0 removed" while changing 9 lines of a script), and it now says
  how many lines it changed. Scripts written one beat per line score as
  spoken sentences. Names like ChatGPT, GitHub and LinkedIn count as specifics
  in every score (hashtags don't), and a name can be a hook's payload. The
  Reveal (#24) is no longer marked down for opening "This is the new". A
  reel's payoff lands before the halfway mark, as `hooks.json` says, and the
  weekly plan uses your own posting-time numbers when you have them and builds
  around posts that already have a date.

## Credit

Made by Jake Schincariol, [opusjake.ai](https://opusjake.ai). The original is
[github.com/Jakeschincariol/instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill).
This copy is kept by Maverick Maltin ([@mavgpt](https://www.instagram.com/mavgpt/)).
Not affiliated with Instagram or Meta.

Sibling repo, same idea for LinkedIn:
[linkedin-agent-skill](https://github.com/maverickmaltin/linkedin-agent-skill).

## License

MIT, Jake's license, kept as is. Take it, change it, ship it.
