# Pipeline

**Gate** means stop and wait for the person. **Human** marks work only a person can complete.

## Discover: should this exist?

| Step | Agent | Output | Gate or human work |
|---|---|---|---|
| 1 Frame | `discover-framer` | `venture/discover/1-frame.md` | Gate: person agrees the riskiest assumptions. Score below 18: recommend stopping here |
| 2 Discover | `discover-customer-researcher` | `venture/discover/2-customer.md` | Human: interviews. Run in kit mode, wait, then run again in synthesis mode |
| 3 Validate | `discover-market-validator` | `venture/discover/3-market.md` | Midpoint review: what was tested, learned, changed, still unknown |
| 4 Define | `discover-definer` | `venture/discover/4-define.md` | Gate: person picks a direction |
| 5 De-risk | `discover-risk-assessor` | `venture/discover/5-derisk.md` | Technical points need a senior engineer's view |
| 6 Decide | `discover-decider` | `venture/discover/DISCOVERY-BLUEPRINT.md` | Gate: Build, Build with conditions, Pivot or Walk away |

Together: step 3 can start while interviews are under way, using what is known, then be corrected afterwards.

## Build: make the first release

| Step | Agent | Output | Gate or human work |
|---|---|---|---|
| 1 Productise | `build-productiser` | `venture/build/1-scope.md` | Gate: scope locked |
| 2 Prototype | `build-prototyper` | `venture/build/2-prototype.md` | Human: test with about five target users, then run in findings mode |
| 3 Build | `build-engineer` | `venture/build/3-build.md` | Plan first. Gate: architecture approved. Then one call per slice, in order |
| 4 Harden | `build-hardener` | `venture/build/4-qa.md` | Blockers go back to `build-engineer`, then this runs again |
| 5 Release | `build-release-planner` | `venture/build/5-release.md` | Gate: audience and date. Human: the release itself |
| 6 Measure | `build-analyst` | `venture/build/6-measure.md` | Run plan mode after step 1, so events are built in. Run review mode after release, which also writes `venture/build/RELEASE-BLUEPRINT.md` |

For a prototype only: steps 1 and 2, plus step 6 in plan mode.

If step 5 picks a public launch, continue to the launch sprint. For a beta, skip to review mode.

## Launch: the 3-day sprint

| Step | Day | Agent | Output | Gate or human work |
|---|---|---|---|---|
| 1 Plan | before | `launch-strategist` | `venture/launch/1-plan.md` | Gate: five facts, target, date, readiness |
| 2 Video | 1 | `launch-video-writer` | `venture/launch/2-video.md` | Human: film it |
| 3 Check | 1 | `launch-video-checker` | `venture/launch/3-video-check.md` | Human: show it to a stranger. Check the script, then the finished video |
| 4 People | 2 | `launch-outreach-writer` | `venture/launch/4-outreach.md` and `venture/launch/4-contacts.csv` | Human: send the messages |
| 5 Paid reach | 2, optional | `launch-partner-scout` | `venture/launch/5-partners.md` | Gate: each creator and the spend |
| 6 Words | 2 | `launch-post-writer` | `venture/launch/6-posts.md` | Gate: founder would say it that way |
| 7 Run sheet | 3 | `launch-day-director` | `venture/launch/7-run-sheet.md` | Gate: go or no-go. Human: post and reply |
| 8 Results | after | `launch-leak-finder` | `venture/launch/8-results.md` | Needs real numbers. One fix, then stop |
| 9 Investors | after | `launch-investor-writer` | `venture/launch/9-investors.md` | Rooms and deck can start any time. Follow-ups wait for step 8 |

Together: 4, 5 and 6 once step 2 is approved. Paid creators need more than a day to brief, so start step 5 early or leave it out.

On launch day itself, stay available: when the person pastes comments, draft replies from `6-posts.md` in seconds and don't start an agent for each one.

## Grow: a loop, not a line

| Step | Agent | Output | Gate or human work |
|---|---|---|---|
| 1 Measure | `grow-measurer` | `venture/grow/1-measure.md` | Low trust in data: fix tracking before step 2 |
| 2 Diagnose | `grow-diagnostician` | `venture/grow/2-diagnose.md` | Gate: person agrees the constraint |
| 3 Hypothesise | `grow-hypothesis-writer` | `venture/grow/3-hypotheses.md` | Gate: person picks the tests |
| 4 Experiment | `grow-experimenter` | `venture/grow/4-experiments.md` | Gate: start. Then wait for real results and run in read mode |
| 5 Optimise | `grow-optimiser` | `venture/grow/5-optimise.md` | Specs go to `build-engineer`, then `build-hardener` |
| 6 Scale | `grow-scaler` | `venture/grow/6-scale.md` | Gate: any rise in spending. Also writes `venture/grow/GROWTH-BLUEPRINT.md` |

For a quick diagnosis: steps 1 to 3 and a 90-day plan. For a new cycle, move the old files to `venture/grow/cycle-NN/`, but keep `4-experiments.md` running so nothing is tested twice.
