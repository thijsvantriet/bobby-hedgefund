# Pilot report, November 2026

Status: **complete; the owner's go or no-go is below** (spec, section 7). Written 2026-12-03, after the extra
rounds with all three AI funds.

Paper money only. Pilot trades do not count, and nothing here is investment advice.

## In short: the full setup (added 2026-12-03)
- Three rounds ran with **all three AI funds** (Careful, Bold, Debate): 2026-11-30, 12-01 and 12-03. A fourth, on
  12-02, broke off after its first step because the session had been opened in plan mode (fault 12).
- A full round takes **9 to 13 minutes** of its 45, about **13 million tokens** with two deep analyses and **22
  million** with four, mostly read from the cache.
- It uses **about a quarter of a five-hour limit** (cap: half) and, estimated, **about 4% of the weekly limit** on a
  normal day with four analyses (cap: about 5% a round, 25% a week). Five rounds a week come to **roughly 18 to
  20% of the week**: under the cap, with little room. No step down is needed to start.
- **Every one of the 99 agent runs was used**: none thrown away. The fixes of 2026-11-27 held; refused reads fell
  to 6 to 11 a day, and none cost an answer.
- The three repeated runs did their job on the normal day: the Debate fund's three runs named three different
  companies, so it bought nothing.
- What the agents miss most is still **the trial registry records** (63 lines on 12-03 alone). Proposal 1 stays
  the first thing to build before go-live.

## In short: the pilot week (Careful fund only)
- Five rounds ran on five working days (2026-11-23 to 27), **all with the Careful fund only**. The spec wanted
  all three AI funds on days 4 and 5; they were not started in time, so the full setup is measured on the extra
  rounds above.
- A Careful-only round takes **3 to 5 minutes** of its 45 and about **4 million tokens**, mostly read from the
  cache. It uses **5 to 7% of a five-hour limit** and **less than 1% of the weekly limit** (day 5: 19% before and
  after the round). Both are far below the caps (half a five-hour limit, about 5% of the week per round).
- The agents ran on the models and efforts of their files every time. 93 of 97 answers were used; the four that
  were thrown away all had causes that are now fixed.
- The agents most often missed the **trial registry records themselves** and **basic company documents**. The
  second is partly fixed (recent filings are now in the folder); the first is the main proposal before go-live.
- Estimate for three funds made before measuring: about **twice** the Careful-only use. Measured: three to five
  times (see "The full setup" below).

## The full setup: three AI funds (2026-11-30 to 12-03)
From each round's `usage.json`, as in the week above.

| Date | Extras (deep analyses) | Minutes | Agent runs | Answers used | Forecasts | Orders | Tokens (million) | Five-hour % start → end | Week % start → end |
|---|---|---|---|---|---|---|---|---|---|
| 11-30 | weekly (2) | 9 | 27 | 27 | 28 | 4 buys | 13.8 | ? → 22 | ? → 57 |
| 12-01 | monthly (2) | 9 | 28 | 28 | 33 | 2 buys | 12.8 | ? → 25 * | 57 → 74 ** |
| 12-02 | none | – | – | – | – | – | – | – | – (broke off, fault 12) |
| 12-03 | none (4) | 13 | 44 | 44 | 52 | 2 buys, 1 reduce | 22.2 | 0 → 25 | 0 → 4 (new week) |

\* The five-hour window began with this round, so its start was 0. \*\* Other Claude sessions of the owner ran in the
same minutes, and the account's weekly figure follows use with a delay (the same thing happened on 11-25), so this
jump is not the round's alone.

**The weekly figure, estimated.** The weekly percentage the account shows is not a clean measure for one round:
it trails behind and includes all other use. So the share was worked out a second way: over the week of 11-26 to
12-01, the rounds' tokens (weighted by kind: output and newly cached text count more than cache reads) as a share
of all Claude Code tokens of that week, times the week's rise in percentage points. That gives **about 2.5% of the
week for a full round with two analyses and about 4% with four**, which matches the 4% read directly at the end of
12-03. It is an estimate: use outside Claude Code on this machine is not in it, which would make the true share
smaller, not larger.

**Over a week**, with one weekly-extra day (two analyses) and four normal days: about 2.5 + 4 × 4 ≈ **18 to 20% of
the weekly limit**, under the owner's cap of 25%. Per round about 4%, under the "about 5%" of the spec. The
five-hour limit is clearly fine: a quarter, against a cap of half. **No step of the spec's scale-down list is needed
to start**; the spec's rule (a week above 25% means the next step down at once) covers the risk.

**Minutes per step** (12-03, the normal day): checks and preparation 0.8, screening 0.3, deep analysis 2.5,
bull and bear 3.8, decisions (nine manager runs) 5.3, everything after that under 0.5. The slowest step, the
managers, is far from its limit (minute 38).

**Tokens per role** on 12-03 (normal day, 22.2 million in all): analysts and the results reader 7.9 million (36%),
the three managers 6.3 million (28%; Bold alone 3.4), the leading session 4.2 million (19%), bull and bear 3.7
million (16%), screening 0.1 million. Every run used the model and effort of its file.

**The three repeated decisions**

| Date | Careful | Bold | Debate |
|---|---|---|---|
| 11-30 | Aurinia 3 of 3: bought | Vir 3 of 3 and Aurinia 3 of 3: bought; Ionis 1 of 3: not | Aurinia 3 of 3: bought |
| 12-01 | nothing, 3 of 3 | Phathom 3 of 3: bought | Phathom 3 of 3: bought |
| 12-03 | TG Therapeutics 2 of 3: bought; Vir reduced, 3 of 3; BioCryst 1 of 3: not | BioCryst 2 of 3: bought; Ionis 1 of 3: not | three runs, three companies: nothing |

On the two extra days with few analyses the runs agreed fully; on the normal day they split, and the rule kept
the fund out of a buy that only one run wanted. The managers bought quite readily in the first days of a fund
(cash only), which is expected and worth watching in the first live month.

**The weekly check on the screening** ran for the first time on 11-30: Opus judged again the 20 companies the
screening (Haiku) passed over in the week before, and would have looked deeper at **5 of the 20**. The spec's rule
(section 3): more than 2 of 20 two weeks in a row moves the screening to a stronger model. This is the first
week above it; the next weekly check decides.

**Did the fixes hold?** Yes. No answer was thrown away (99 of 99), against 4 of 97 in the pilot week. Refused
reads: 6, 11 and 7 a day (5 to 26 before), now mostly searches across a folder that are refused with a pointer,
and a few attempts by a manager to read another fund's file, which the reading check refused as it should. Lines
about missing filings fell from 33 to 46 a day to 16 to 33. Missing trial records did not fall (40, 15, 63).

The decision log is one unbroken chain and all fund books recompute from it to the cent (`bobby-log verify`,
`bobby-funds check`, 2026-12-03).

## Usage per round
From each round's `usage.json` (the session's own records; tokens are exact, percentages are the account's and
include the owner's other Claude use at the same time).

| Day | Date | Minutes | Agent runs | Answers used | Companies with news / judged / flagged / analysed | Forecasts | Orders | Tokens (million) | Five-hour % at end | Week % start → end |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 11-23 | 5 | 12 | 11 | 4 / 4 / 1 / 2 (a weekly day: at most 2) | 9 | 1 buy | 2.6 | 5 | ? → 30 |
| 2 | 11-24 | 4 | 23 | 23 | 11 / 11 / 5 / 4 | 33 | none | 4.2 | 7 | ? → 34 |
| 3 | 11-25 | 5 | 20 | 20 | 23 / 23 / 10 / 4 | 25 | 1 buy | 4.1 | 7 | 34 → 51 * |
| 4 | 11-26 | 4 | 22 | 20 | 28 / 3 / 3 / 4 (25 lost, see faults) | 15 | none | 4.4 | 6 | ? → 1 (new week) |
| 5 | 11-27 | 3 | 20 | 19 | 1 / 1 / 1 / 4 | 18 | none | 3.8 | 5 (from 0) | 19 → 19 |

\* Other Claude sessions of the owner ran in the same minutes, so
this jump is not the round's alone. "?" = no figure at the start: Claude Code gives the percentages to the status
line only after the first model call of a session, so the start of a fresh session often has none. The token
count per role is therefore the exact measure, and the percentage at the end the guide.

**Minutes per step** (averages over the five days): checks and preparation 0.1, screening 0.4, deep analysis 1.6,
decisions (three manager runs) 1.6, everything after that under 0.2. No step came near its time limit.

## Usage per role
Totals over the five rounds; tokens per round are averages.

| Role | Model, effort | Runs | Used | Seconds per run | Tokens per round (million) | Output per round (thousand) |
|---|---|---|---|---|---|---|
| Portfolio manager, Careful (3 runs a day) | Fable 5.2, high | 15 | 14 | 73 | 1.22 | 21 |
| Leading session (runs the commands) | as opened | – | – | – | 0.93 | 5 |
| Science analyst | Opus 5.5, high | 18 | 18 | 55 | 0.42 | 19 |
| Clinical and regulatory analyst | Opus 5.5, high | 18 | 17 | 51 | 0.40 | 17 |
| Financial analyst | Opus 5.5, high | 18 | 17 | 51 | 0.35 | 18 |
| Market analyst | Opus 5.5, high | 18 | 18 | 48 | 0.35 | 17 |
| Screening | Haiku 5.5, low | 6 | 5 | 15 | 0.07 | 4 |
| Results reader | Opus 5.5, high | 4 | 4 | 32 | 0.05 | 2 |

The managers are the biggest single user: each run reads every report of the day. Most tokens are cache reads.

## The three repeated decisions
Each day the Careful fund's manager ran three times; a new position needs two of three.

| Day | Run 1 | Run 2 | Run 3 | Result |
|---|---|---|---|---|
| 1 | buy Vir 2% | buy Vir 2% | buy Rezolute 2% | Vir bought (2 of 3); Rezolute not (1 of 3) |
| 2 | nothing | nothing | nothing | all three agree |
| 3 | nothing | buy Rezolute 2% | buy Rezolute 1.5% | Rezolute bought at 1.5% (2 of 3, smallest size) |
| 4 | nothing | thrown away (fault 6) | nothing | two readable runs, both nothing |
| 5 | nothing | nothing | nothing | all three agree |

On 3 of 5 days the three runs agreed fully, every time on doing nothing. Each of the two buys had a dissenting
run. Too few days to judge the rule; it worked as designed and cost about a third of the round's tokens.

## The weekly check on the screening
It did not run in the pilot week: the agent file existed, but the check was not part of the round (day 1 was a
"weekly" day and nothing happened). Built on 2026-11-27; its first run, on 2026-11-30, is under "The full setup".

## What the agents missed without web access
The agents list what they lacked in every answer: 555 lines over the five days. Grouped roughly by theme:

| What they missed | Lines | Now |
|---|---|---|
| The trial registry records themselves (design, main goal, patients, dates) | 111 | **Proposal 1** below |
| Company basics: annual and quarterly reports, pipeline, how a drug works | 98 | Partly fixed: recent filings (90 days) are now in the folder |
| Filings behind our earlier reports, citable by today's number | 45 | Fixed |
| Documents of the regulator (FDA letters, labels, meeting minutes) | 42 | Only what a company files; not planned |
| An earlier report of ours (none existed yet for a first analysis) | 41 | Goes away as coverage grows |
| Competitors, papers, medical literature | 26 | Papers are a source in the spec, not built |
| A current market value | 15 | Fixed (worked out from the shares and the last close, private) |
| Press releases and presentations that were not filed | 14 | Not planned |
| The universe list [1] and the linking table [3] | 7 | Fixed (the company's own lines are in its folder) |
| Other (details of insider sales, trading plans, deal terms, ...) | 156 | Mostly specific; see proposal 3 |

## Faults and what was done
| # | Fault | Days | Done |
|---|---|---|---|
| 1 | Universe list [1] and linking table [3] listed as sources, but not in the folder | 4, 5 | Fixed: each company's own lines are in its folder (record 0003, update 2026-11-27) |
| 2 | Filings from earlier sessions not in the day's list, so not citable; an earlier report's [n] pointed at other filings | every day | Fixed: earlier filings of the last 90 days for companies that may be analysed, and a note with today's numbers above a copied report |
| 3 | A whole analyst section thrown away for a forecast without `sources` | 5 | Fixed: a missing list counts as empty |
| 4 | Six forecasts refused as "defined by a price"; all six were company events ("shares sold *under* the agreement") | 2, 4, 5 | Fixed: the check needs a figure after "over/under/at least/at most"; a replay over all pilot forecasts changes exactly these six |
| 5 | 5 to 26 refused searches a day, mostly from the session folder itself | every day | Instructions now say where to search |
| 6 | A manager run thrown away because it had *tried* to read Claude Code's saved copy of a long search result (the read was refused) | 4 | Fixed: a refused read no longer counts against the answer |
| 7 | A screening answer without its block of JSON: 25 companies not judged | 4 (and day 0) | Fixed: one fresh run of such a batch |
| 8 | 22 of 100 forecasts repeated an open one word for word | 2-5 | Fixed: an unchanged repeat is not written again |
| 9 | The weekly check on the screening never ran | 1 | Built; first run 2026-11-30 |
| 10 | 7 of the 202 companies have no linked trials, among them Rezolute, which the Careful fund holds | – | Proposal 2 |
| 11 | An analyst's text after its block of JSON | 1 | Fixed on day 1 (PR #31) |
| 12 | The round of 12-02 broke off after step 1: the session had been opened in **plan mode**, which blocks commands. The leading session tried to write a plan file (refused by the no-edits check) and then waited; the round's 90 minutes ran out, so the day was skipped | 12-02 | Proposal 4 |
| 13 | The day pages seal many amounts that companies report themselves (revenue guidance, cash), for example "guidance of [sealed]": 41, 17 and 30 on the three-fund days against 1 to 5 before. Safe, but it makes the public page harder to read | 11-30 to 12-03 | Proposal 5 |

## Proposals (not built)
1. **The trial records in the company folder.** For each linked trial, the key fields of its newest saved record
   (phase, status, main goal, number of patients, dates), cited by number. The most-missed information of the
   pilot. Recommended before go-live.
2. **The by-hand check of missed sponsor names**, already on the plan, starting with the 7 companies without any
   linked trial (Rezolute first). Recommended before go-live.
3. **Insider filings in full.** The reader of insider trades leaves out the footnotes, where a filing says
   whether a sale was under a pre-arranged trading plan or covered tax; agents asked for this a dozen times. Small.
4. **Refuse to start in plan mode** (added 2026-12-03). `/bobbyhedgefund-day` checks before step 1 that the
   session is not in plan mode, and refuses with one plain sentence ("switch plan mode off with Shift+Tab, then
   type the command again"), so no round and no restart is used up. Small; before go-live.
5. **Fewer sealed company figures** (added 2026-12-03). Find out why amounts a company reported itself are sealed
   on the day page (most likely they are not matched to the text of the filing that is cited), and let them
   through when they are; prices and anything worked out from prices stay sealed. Before the log goes public.
   *Built 2026-12-23. The guess was wrong: the log had matched them; the page's own second check did not know the
   filings, and it also sealed some of the page's own words (record 0004, update 2026-12-23).*

## Go or no-go
**Recommendation (Claude, 2026-12-03): go for the setup as it is** (three AI funds, up to four deep analyses,
three manager runs), with no step down: it fits the owner's caps, every answer was used, and the checks held.
"Go" here means the setup passed its pilot; the funds start once the rest of the plan is done (README, "Next
step"): proposals 1, 2 and 4 above, streams 4 and 5 with record 0010 (the Rules fund's inputs), publishing for real
(the round refuses it outside the pilot today) with proposal 5, and a start date announced in the README at least
a day before. The weekly usage is checked every week from the first
live week, as the spec says.

**Owner's decision (2026-12-03): go, as it is.** No step down; the funds start once the work listed above is done.
