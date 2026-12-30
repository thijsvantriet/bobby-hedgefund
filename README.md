# Bobby Hedgefund

A paper-money biotech fund run by a team of LLM agents, fed by open data (clinical trials, FDA, SEC filings, papers,
company news), run forward for 26 weeks and compared with two funds without AI and with index funds (XBI, IBB and
a world index fund; docs/SPEC.md).

**This is an experiment with paper money. Nothing here is investment advice, and no real money is traded.**

**How far it is (2026-12-29):** the pilot passed, and **the funds started on Monday 28 December 2026** (announced 2026-12-24;
paper money). Every weekday the US market is open a round starts by itself. The decisions are in `track-record/`. The log below
shows each step.

## Status
2026-11-15: project named Bobby Hedgefund (repo and folder `bobby-hedgefund`, renamed from biotech-agents). Idea brainstormed with Claude (see docs/IDEA.md, incl. a prior-art check). Project folder created; no spec, no code yet.

2026-11-15: overnight research done: what to reuse, which data to collect, and a first look at past cases. Start with docs/research/SUMMARY.md; it ends with the open questions for the spec interview. No code, nothing installed.

2026-11-16: owner's answers to the four start questions recorded in docs/research/SUMMARY.md (SEC contact address, public-repository rule, free sign-ups, start the archive now). **Day-1 archive built**: a nightly job that only saves public files their publishers overwrite. See "Day-1 archive" below and docs/decisions/0001. First runs done the same day: the one-time full copy of 170,083 company-linked trial records (444 MB) is stored and the whole archive passes its check. Known issue: the EMA site refuses one of its five files now and then, so an occasional "Bobby archive" phone message about EMA is expected.

2026-11-16: owner created the free accounts; keys are in the local `.env` (never in git). Eight of nine tested and working (Tiingo, Massive, openFDA, FRED, NCBI, FDA Data Dashboard, OpenAlex, AACT); EPO waits for approval. AACT's key turned out to give dated full copies of the registry, monthly back to 2017: the base for the historical study (details in docs/ACCOUNTS.md).

2026-11-16: research and archive merged into `main` after a second review of the archive code (one serious finding, fixed: a run now refuses to write when the list of stored files has lost its newest lines). The nightly job runs the version installed from `main`; 76 tests pass.

2026-11-16: preparing to make the repository public. A private e-mail address was removed from the history, and the GitHub repository was created anew from the clean history (so the first three pull requests no longer exist). Licences chosen: MIT for code, CC BY 4.0 for reports and results (docs/decisions/0002). Still private; left to do before opening: the owner reads the files once for details about the home setup.

2026-11-16: read-through done (all files, the whole history, the research reports). A few details about the home setup and a few statements about named people were reworded; no key, address or source data was found. Added: "Track record" and "Data sources and credit" below. The terms of ClinicalTrials.gov and Nasdaq were read (docs/decisions/0001, "Update"). Merged into `main` (PR #2), nightly job reinstalled from it. **Repository still private: it is made public only after the owner says yes in so many words**; then check from outside that it is public, the licence shows, and no old pull request or private address can be reached.

2026-11-16: **the repository is public** (owner's explicit yes). Checked from outside without a login: it is visible, GitHub shows the MIT licence, description and topics, only the four pull requests of the new repository exist, the commits of the old repository are not found, and every commit carries GitHub's no-reply address.

2026-11-17: EPO approved the account; its key works. All nine free accounts are now set up (docs/ACCOUNTS.md). The owner confirmed the ClinicalTrials.gov terms from the live page (docs/decisions/0001, "Update").

2026-11-17: EMA refused one of its five files on every run so far. Changed: a refused file is left alone and tried again after 10, 20, 40 and 60 minutes, instead of three quick retries (docs/decisions/0001, "Update 2026-11-17"). To check after a week of nightly runs.

2026-11-17: **spec drafted** (docs/SPEC.md, status "proposed" until the owner merges it). Claude drafted it from the research with one recommendation per choice; the owner decided eight points (session length, days a week, share of the usage limits, free data only, where the app lives, the letter, the alerts, when it ends). No code and no decision records yet. Later the same day the owner simplified the daily routine: their only action is typing `/bobbyhedgefund-day`, each day's round starts in a fresh session, and the leak check, usage count and weekly/monthly extras run by themselves.

2026-11-17: **spec approved**: the owner merged PR #8. Next: Claude writes decision records 0003-0008.

2026-11-17: **decision records 0003-0008 written** (docs/decisions/, PR #10, all "proposed" until the owner merges them): how the agents run, the decision log, the paper funds, the universe and linking table, the price source, SEC access. Each rests on a narrow research question and on the source's own terms where a download is involved. Reading the terms changed three things from the spec: (1) Tiingo's free plan cannot be used at all, so Massive is the only price source, and no price, share count or index-fund series may be published (0007); the public log therefore "seals" such content: it shows a fingerprint, not the number (0004); (2) SEC filings are fetched by our own small program and only read with the edgartools library, and the SEC's "latest filings" feed is off limits to scripts (0008); (3) companies that report to the SEC as foreign companies are left out of version 1 (0006). Three open points wait for the owner: ask Massive in writing whether our own fund results may be public (0007), check that the Claude account does not use conversations for training (0007), and choose how to keep published company names from giving away holdings of the XBI fund (0006; nothing that names a company is published before that). Merging the records also confirms the places where they differ from the spec, listed in each record under "Differs from the spec" (among them: no foreign filers in version 1, our own program fetches SEC filings, the world index through the US-listed fund URTH, index comparisons private). A reviewer agent checked the records against the spec and each other; its findings are worked in. No code was written.

2026-11-17: **records 0003-0008 accepted**: the owner went through the main points and merged PR #10. Chosen on the way: two more industry codes (8731, 2835) as a door of our own, so that published company names do not point to the XBI fund (0006); the Claude account's training setting is confirmed off (0007); after the pilot week we review what the agents miss without web access (0003). The differences from the spec are listed in its "Changes" section.

2026-11-17: the owner asked Massive whether our own fund results may be public (weekly, rounded returns and the place among the random funds; no prices). **Answer the same day: no**, public display of anything derived from its data needs a business licence. So nothing computed from prices is published; fund results are kept privately and shown in the app at home, and the public track record shows decisions, reasoning, fill days and forecast scores (docs/decisions/0007, open point 1).

2026-11-17: **AACT download settled** (docs/decisions/0014). AACT shows no terms of use and its robots file forbids nothing; the owner decided that this counts as permission, so no question is sent. The record sets the download rules: only the monthly copies the study needs, each once, never published, CTTI credited. Nothing downloaded yet.

2026-11-18: **stream 0, part 1: SEC access built** (`bobby-archive sec-companies`, docs/decisions/0008, "Update 2026-11-18"). Before the first request the SEC's robots files were read: the data service has none, and the main site does not forbid the ticker file. The command stores the SEC's ticker file and the filing list of every company with a stock-exchange listing (6,051), one request a second, about two and a half hours, once. Tried on 20 companies first; the archive check passes and the contact address is stored nowhere. Stream 0 is built in five parts: (1) these SEC files, (2) the candidate list and the sponsor names, (3) daily prices, (4) the filter, (5) name matching and the owner's check. The universe filter needs prices, so the linking table comes after stream 1.

2026-11-18: **stream 0, part 2: candidate list and sponsor names built** (`bobby-universe`, see "Universe and linking table" below). Reading code only, on files the archive already holds; every file read is checked against its fingerprint. First result: 26,149 distinct company-like sponsor names in 170,192 trial records. A reviewer agent found that a look-alike ticker (AB-C next to ABC) could link a fund holding to the wrong company; fixed and tested before the merge. The candidate list is written once the SEC company files are complete; its counts (among them: how many companies come in through the XBI fund only) then go into docs/decisions/0006 as an update.

2026-11-18: parts 1 and 2 merged into `main` (PRs #12 and #13) and installed for the nightly job. The one-time fetch of the SEC company files was started the same morning as a background service of its own (about 1,000 of 6,051 companies done at the merge). Check it with `bobby-archive status` (the line `sec`) or `systemctl --user status bobby-sec-companies`; if it stopped early, `bobby-archive sec-companies --resume` continues it.

2026-11-18: **the owner wants the pilot at the end of November 2026**, not in January. The order of work stays; see "Next step" for what must exist by then.

2026-11-18: **stream 1: daily prices built** (`bobby-prices`, see "Daily prices" below; docs/decisions/0007, "Update 2026-11-18"). One request gives the whole US market for one day, with prices as they were traded; the file is stored as received, in a folder of its own with its own list of fingerprints, apart from the archive (the price service's terms require that everything can be deleted if the account ends). Also stored: the service's list of share splits. A morning timer fetches the last day, and each new day is compared with the day before. The one-time download of the two years the free plan offers was started the same day. Nothing from this folder is ever published.

2026-11-18: **the price history is complete**: 501 trading days, 18 November 2024 to 17 November 2026, every file checked against its fingerprint. Found on the way: the service marks the newest day "delayed" for some hours; such a copy is stored with that mark and the final one is fetched later (docs/decisions/0007, "Update 2026-11-18").

2026-11-18: **stream 0 finished up to the owner's check** (docs/decisions/0006, "Update 2026-11-18", with the counts of the first run). The SEC company files are complete (6,051 companies). Built and run: the candidate list (704 companies), the reported share counts from the SEC (`bobby-archive sec-shares`), the filter (`bobby-universe build`: **221 companies in the first universe**, the spec expected 150-250), the name matching with its review sheet (`bobby-universe match`: 311 suggested sponsor names for the owner to judge; nothing is accepted automatically), and the commands that take the owner's decisions over and build the linking table from them. **Waiting for the owner: the one-time check of the review sheet.** Six companies of the universe come in through the XBI fund only and are therefore not named publicly.

2026-11-18: **stream 2: SEC filings built** (docs/decisions/0008, "Update 2026-11-18 (2)"). The nightly archive run now also fetches, for every company of the universe, its filing list and each new filing of the followed kinds since 1 September 2026, as received. A weekly cross-check against the SEC's own daily list of filings, and a reading step for the items of an event report and the lines of an insider trade. Our own small reader is used; edgartools was not tried and stays the candidate for the quarterly reports of stream 4.

2026-11-18: **stream 3: trial-record changes built** (`bobby-trials changes`, see "Trial-record changes" below). A nightly job reads every archived copy of every trial record and lists each change in a fixed set of fields (status, dates, phases, number of patients, primary outcomes, sponsor, results), with the two archived files the old and the new value come from. First run: 798 changes in 302 trials since the first copy of the registry of 2026-11-16; three were compared with the raw records by hand. With this, streams 0-3 are built.

2026-11-18: **rules for the historical study drafted** (docs/study/RULES.md, status "proposed"): what it must deliver (base rates and the typical size of a price move), which past results are in it and how the list is made before any outcome is looked at, the measures, the time limit of six sessions. Nothing is downloaded or analysed until the owner says yes; four questions for the owner are at the end of that document.

2026-11-18: streams 0-3 merged into `main` (PRs #15, #16, #17) and installed: prices every morning (07:30, again 12:30), SEC filings inside the nightly archive run, trial-record changes at 01:15. 272 tests pass; three reviewer runs (Opus) before the merge, their findings worked in. Checked after the install: archive and prices pass their fingerprint check.

2026-11-18: **record 0009 drafted** (docs/decisions/0009, "proposed" until the owner merges it): the agent team as files with a fixed model, effort and tool list; model and effort are read by script from each agent run's own record and compared with the file; an agent's answer is taken from that record too, so the session that starts the agents cannot change it; every portfolio-manager round runs three times. Checked against the Claude Code documentation; seven points that documentation could not settle are listed as pilot checks. Three open points for the owner, each with a default.

2026-11-18: **the decision log built** (`bobby-log`, `bobby-publish`; docs/decisions/0004, "Update 2026-11-18"; see "Decision log" below). Lines that are only ever added, each with the fingerprint of the line before it, also across day files; content that may not be public (everything from prices) goes to a private file and the public line shows only its fingerprint; written text is checked for long quotes, prices and untraceable amounts before a line is written; the publish script only adds to `track-record/` and refuses everything else. Tried in a scratch folder: a changed, removed, re-ordered and lost line and changed private content are each caught. Only the pilot mode is switched on: nothing is sent to GitHub, and the real log stays off until the owner's go.

2026-11-18: **the fund books built** (`bobby-funds`; docs/decisions/0005, "Update 2026-11-18"; see "Fund books" below). The books are recomputed from the decision log: a fill is a logged fact and is never worked out again. Booking walks through every trading day since the last one booked and follows the rules of record 0005 to the cent (whole shares, sells before buys, buys cut in proportion, the 0.5% minimum, the five-day wait, the 30% brake). The risk limits are checked in code when a decision is made, and a refused or reduced order is logged. Share splits and takeovers for cash and for shares are booked; the rarer events are refused until built. The Dice fund is complete (a draw anyone can repeat from fingerprints, 1,000 funds in private files); the Rules fund has its selection rule but holds nothing until streams 4 and 5 give it its inputs. Tried on the real saved prices with made-up orders: 75 trading days, 23 fills, one real share split, 1,000 Dice funds, and a full recomputation equal to the cent. No broker, no real order: paper money only.

2026-11-18: **the session preparation built** (`bobby-session prepare`; docs/decisions/0003, "Update 2026-11-18"; see "Session preparation" below). At a data cut-off it builds the folder the agents may read: per company what is new since the last session (SEC filings as plain text, changes in trial records, numbers worked out from saved prices), a screening list in batches, and a numbered list of every source with its fingerprint and the time it was saved. Only files saved before the cut-off are used; a file our own jobs made is admitted only when all of its inputs were saved before it. The companies that may not be named in public get no folder at all. Trial changes are linked to a company once the linking table exists; until the owner's check they are counted and left out. Tried on today's real data: 215 companies, 637 new filings, about a minute.

2026-11-18: **the agent files and the reading fence built** (`.claude/agents/`, `.claude/hooks/`; docs/decisions/0009, "Update 2026-11-18"; see "Agents" below). Twelve agent files with a fixed model, effort and tool list (reading files only), all made from one role table in the code, so a role's instructions exist in one place. Six checks that Claude Code runs by itself: an agent reads only inside the session folder, and not what belongs to another fund; an agent is started only with a prepared task text, once; during a round the leading session changes no files, messages or stops no agent, and uses the command line only for the round's own commands; and how a session began is noted. Outside a round they do nothing. All were tested on recorded inputs before being switched on; whether they fire in a real session is a pilot check.

2026-11-18: **the daily round built** (`/bobbyhedgefund-day`, `bobby-session`; see "The daily round" below). The owner types one command in a fresh session; a script then runs step 1 before any model has read anything, and the session only runs the round's commands and starts the agents they name. Each agent's answer is taken by script from the agent's own record, with its exact model, effort and the tools it used; the step clock is kept by the script; every portfolio-manager round runs three times and a new position needs two of three. At the end the conversation is copied to the data folder and the usage is counted per role. A whole day runs as a test with recorded answers. Only the pilot runs: nothing is sent anywhere.

2026-11-18: **a try-out of one whole day** (docs/pilot/DRY-RUN-2026-11.md). One round on the evening's saved data, Careful fund only, in a data folder of its own, with stand-in agents (the agent files are only loaded when a session starts); nothing of it counts. The round took 7.5 minutes of its 45: 21 agent runs, 10 forecasts, one decision on which all three runs agreed, a log of 13 records in one unbroken chain. The script threw away 11 of the 21 answers, 8 of them because a stand-in used a tool a real agent does not have. Afterwards one real agent file was tried: it ran on the model and effort of its file, and the reading check refused a read from inside the agent. Not measured: the share of the usage limits. Next: day 0 in a fresh session after the merge.

2026-11-19: **all of it merged into main** (PRs #19-#26) and record 0009 accepted with its three recommendations (always three manager runs; the six XBI-only companies are never analysed; a 40-word quote limit). The try-out's data folder is deleted; its report stays in docs/pilot/. From now on every Claude Code session in this repository runs the round's small checks (`.claude/settings.json`); outside a round they let everything through.

2026-11-20: **day 0 run** (`/bobbyhedgefund-day`, pilot, the real agent files). The round took 4 minutes of its 45: 18 agent runs (8 screening, 10 analyst), 156 companies judged and 35 marked for a deep look, 2 analysed in depth, 26 forecasts, 4.27 million tokens by the script's count (most of them read from the cache). One screening answer was refused because it held no block of JSON, so 25 companies were not judged. No fund had been started, so no portfolio manager ran and nothing was decided; the script could not read the usage percentages. **Owner: day 0 does not count as a pilot day.** The Careful fund was started in the pilot afterwards; the five pilot sessions start on Monday 2026-11-23.

2026-11-20: **the linking table exists** (docs/decisions/0006, "Update 2026-11-20"). The owner changed how the review sheet is judged: Claude gathers the evidence and decides the lines it is sure about, the owner decides only the doubtful ones. 281 of the 311 suggestions are decided (205 yes, 35 parent or subsidiary, 41 no); the table links 204 companies to 4,537 trials. The same day the owner agreed with Claude's recommendations on the 30 doubtful lines (26 former names of merged shells: not linked; 4 linked), so all 311 are decided: the table now links 204 companies to 4,703 trials. The owner also marked 18 companies "not biotech" (no medicines of their own in trials); the universe, built again, has 204 companies.

2026-11-21: **ready for the pilot.** `main` now has a GitHub ruleset that refuses rewriting and deleting it, with nobody exempt, the owner included (docs/decisions/0004, "Update 2026-11-21"); tested on a throwaway branch. The usage percentages are saved by the project's own status line, so the round records them at its start and end without any step for the owner (see "The daily round").

2026-11-23: **pilot day 1 run** (Careful fund; 5 minutes, 1 order, 9 forecasts). Two faults found and fixed the same day (docs/decisions/0009, "Update 2026-11-23"): the reading check crashed when an agent searched the session folder itself (refused safely, but without saying why; now refused with a message that says where to search), and an analyst answer was thrown away for plain words after its block of JSON (now ignored). A reviewer agent (Opus) found three ways around a first version of the search fix; the final version is simpler and covers them. Covered by tests; in effect from the next round.

2026-11-24: **pilot day 2 run** (Careful fund; 4 minutes, 23 agent runs, 4 companies analysed, 33 forecasts, no
order: all three manager runs chose to do nothing). Usage at the end: 7% of the five-hour limit, 34% of the week
(account-wide; the figure at the start was not yet available). Faults: two forecasts refused as "defined by a
price" although they were about a company event (wrongly, see 2026-11-27).

2026-11-25: **pilot day 3 run** (5 minutes, 20 agent runs, 25 forecasts; 1 order: buy Rezolute, 2 of 3 runs
agreed, at the smaller size). Usage: 7% of the five-hour limit; the weekly figure went from 34% to 51% during the
round, but other Claude sessions of the owner ran in the same minutes, so that jump is not the round's alone.
No faults.

2026-11-26: **pilot day 4 run** (4 minutes, 22 agent runs, 15 forecasts, no order). Usage: 6% of the five-hour
limit, 1% of the week (the weekly window had just started again). Faults: the first screening batch was thrown
away (no block of JSON), so 25 companies were not judged; one of the three manager runs was thrown away because
it had *tried* to read a file outside the session folder (Claude Code's saved copy of a long search result; the
reading check had refused it); two forecasts wrongly refused as "defined by a price".

2026-11-27: **pilot day 5 run** (3 minutes, 20 agent runs, 18 forecasts, no order: all three runs agreed). Usage:
5% of the five-hour limit (from 0%), the week unchanged at 19%: one Careful-only round is below 1% of the week.
Faults: an analyst's whole section was thrown away for a forecast without its `sources` field; two forecasts
wrongly refused as "defined by a price"; on several days the agents could not open the universe list [1] and the
linking table [3] and could not cite the filings behind our earlier reports. Over the five days: 97 agent runs,
93 answers used, 100 forecasts, 2 orders, 3 to 5 minutes a round (of 45), about 4 million tokens a round, mostly
read from the cache.

2026-11-27: **pilot faults fixed** (branch `pilot-fixes`; docs/decisions/0009 and 0003, "Update 2026-11-27"):
each company's folder now holds its own lines of the universe list and the linking table, and for the companies
that may be analysed their filings of the last 90 days, marked as earlier (not news), with today's numbers for
the filings an earlier report cites; a forecast without `sources` counts as one with none; the "price" check no
longer refuses "shares sold under an agreement"; a read the reading check refused no longer throws an answer
away; agents are told where to search; an unchanged repeat of an open forecast is not written again; a screening
batch lost for its form gets one fresh run. Found on the way: 7 of the 202 companies have no linked trials, among
them Rezolute, which the Careful fund holds (no sponsor name was suggested for it). **Owner said yes (2026-11-27)
to starting the Bold and Debate funds in the pilot** for two extra days, Monday 2026-11-30 and Tuesday 2026-12-01,
so that the full setup is measured. Draft report: docs/pilot/PILOT-REPORT-2026-11.md.

2026-11-27: **merged** (PR #32: the fixes, the weekly check on the screening, the draft report; reviewed by an Opus
reviewer agent, 595 tests pass) and **the Bold and Debate funds started in the pilot** ($1,000,000 of paper money
each; `bobby-funds check` recomputes all books from the log to the cent). Monday's and Tuesday's rounds run all
three AI funds.

2026-12-03: **pilot report complete** (docs/pilot/PILOT-REPORT-2026-11.md). Three rounds ran with all three AI
funds (11-30, 12-01, 12-03); the round of 12-02 broke off after its first step because the session was opened in
plan mode. A full round: 9 to 13 minutes of 45, 13 to 22 million tokens, about a quarter of a five-hour limit and
an estimated 4% of the week (about 18 to 20% for five rounds, under the 25% cap). All 99 agent answers were used;
the log chain and the fund books check out. The first weekly check on the screening: Opus would have looked
deeper at 5 of the 20 companies the screening passed over (rule: more than 2, two weeks in a row, means a stronger
screening model). Two new proposals: refuse to start in plan mode, and seal fewer company-reported figures on the
day page. **Owner: go, for the setup as it is** (three AI funds, up to four deep analyses, three manager runs, no
step down). The funds start once the work before go-live is done (see "Next step"). The daily pilot rounds are
paused until then (owner, 2026-12-04): no `/bobbyhedgefund-day` needed.

2026-12-12: **the work before go-live, items (a) to (d)** (branch `before-go-live`). (a) The key facts of each
company's running trials are in its `trials.md`, each with its own number (proposal 1). (b) `/bobbyhedgefund-day`
is refused in plan mode before anything runs; tested live in a separate copy (proposal 4). (c) The check for
missed sponsor names, done for all 204 companies instead of 20 drawn at random: 20 linking decisions by Claude,
and the nightly archive now also saves the trials of a short private list of sponsor names the registry does not
class as industry. Rezolute's own trials were never saved because of that (records 0001 and 0006, updates). The
one doubtful case the owner decided: link it (22 decisions in all; 5,347 trials linked). (d) Streams 4 and 5 (cash figures and our own catalyst calendar, made each night
by script; record 0011), the Rules fund drawing from them, and record 0010 (scoring formulas, the exact rules of
Rules and Dice, the side-hypothesis measure). The historical study's rules were accepted as drafted. Not yet: (e)
publishing for real with fewer sealed company figures, and the study itself.

2026-12-23: **the day page seals only what is not public** (pilot proposal 5; branch `fewer-sealed-figures`). The
log had matched the companies' own figures to their filings all along; the page's second check did not know the
filings and sealed them again, together with some of the page's own words: every booked order, and in a real round
the fill rule under every decision. The rules did not change. The pilot's three-fund pages, made again: 41, 17 and
30 sealed pieces become 5, 1 and 0 (record 0004, update 2026-12-23). For publishing for real there is a **plan,
and the owner followed all four of its recommendations the same day**: docs/plans/PUBLISHING-FOR-REAL.md; nothing
of it is built.

2026-12-23: **publishing for real is built, not switched on** (PR #38; records 0003 and 0004,
updates 2026-12-23). A real round now checks that it runs the published code, sends its one commit to GitHub, reads
back when GitHub received it, and asks for an independent proof of time. An amount of money stays public only when
a filing of that same company states it. The rehearsal (several days in a row, no internet, crashes, code on `main`
that is no publication) runs with every test, against stand-ins on this machine. Nothing was sent.

2026-12-24: **the owner may start a round through their master session** (record 0003, update 2026-12-24; "The daily
round" below has the command). Tried in a copy of the project with a data folder of its own: a background session,
started with the owner's words behind the command, passed every check and ran a whole round in 7 minutes without a
person. A new check refuses a background start without those words,
a start by a program without a person, and a model that starts it by itself. The steps of the start day are written out in
docs/plans/PUBLISHING-FOR-REAL.md, section 3. No real round ran.

2026-12-24: **the start date: Monday 28 December 2026** (owner). On that day the five paper funds start with $1,000,000 of
paper money each and the first real round runs; the 26 weeks count from then.

2026-12-28 and 29: **the funds started, and the first two real rounds ran** (11 minutes each, both published; started through
the master session).

2026-12-29: **the round starts by itself on weekdays, at 08:30** (owner: "can you automatically start a hedgefund session at
the start of each weekday?"; record 0003, update 2026-12-29; "The daily round" below). Merged and
switched on 2026-12-30 (PR #40); the first scheduled round is that of 2026-12-31.

2026-12-30: third real round, started by hand once more. Its first start was refused: the nightly archive had not run. After a run
of the archive by hand it went through and was published.

2026-12-30: **the forecasts file may grow past 1 MB** (owner; record 0004, update 2026-12-30). It only grows, and would have
reached the 1 MB limit of the check on every commit around the end of the 26 weeks; that check now gives this one file a limit of 10 MB.

## Next step
The plan is docs/SPEC.md ("Order of work"). In short:
1. ~~Owner reads and merges the spec~~ (done 2026-11-17). ~~Decision records 0003-0008~~ (accepted 2026-11-17).
   Records 0009-0014 follow when their step comes (spec, section 10).
2. **Now:** build data streams 0-3 on top of the archive: the linking table (with the owner's one-time check of about 200
   matches), daily prices, SEC filings, trial-record changes. The terms for prices and SEC filings are read
   (0007, 0008). Stream 0, parts 1 and 2 (the SEC company files, the candidate list and the sponsor
   names), stream 1 (daily prices), the filter, the name matching and stream 2 (SEC filings) are built.
   Stream 3 (trial-record changes) is built too; all four streams run (merged 2026-11-18).
   The linking table is made (2026-11-20: all 311 suggestions decided, 204 companies linked to 4,703 trials).
   Next: the by-hand check of 20 companies for missed names, which Claude prepares, and a match run for the
   one company that newly came into the universe.
   Alongside: the historical study, limited to two weeks of work. Its rules are drafted (docs/study/RULES.md)
   and wait for the owner's yes; its AACT download is settled (0014).
3. ~~Record 0009, agent files, decision log, fund books, session preparation, the daily round and a try-out of
   one day~~ (built 2026-11-18; merged 2026-11-19, PRs #19-#26; record 0009 accepted). ~~Day 0~~ (run 2026-11-20, without a fund; it does not
   count as a pilot day). **Now (owner):** the pilot week (spec, section 7), from Monday 2026-11-23: a fresh session
   and `/bobbyhedgefund-day` on five working days. ~~Days 1-5~~ (run 2026-11-23 to 27, Careful fund only; the
   other two funds were not started in time). ~~The fixes merged, the Bold and Debate funds started~~ (2026-11-27,
   PR #32). ~~Extra pilot rounds with all three AI funds, the pilot report and the
   owner's go~~ (2026-11-30 to 12-03; go on 2026-12-03, docs/pilot/PILOT-REPORT-2026-11.md).
   **Now: the work before go-live** (from the pilot report and point 4): (a) the trial records in the company
   folders (proposal 1, the information the agents missed most); (b) refuse to start a round in plan mode
   (proposal 4); (c) the by-hand check of missed sponsor names, starting with the 7 companies that have no linked
   trials (Rezolute first: a fund holds it); (d) streams 4 and 5 and record 0010 (point 4); ~~(a) to (d)~~
   (built 2026-12-12; merged in PR #36, records 0010 and 0011 accepted); (e) publishing for real (the round now
   refuses it outside the pilot): ~~the agreed plan, section 2~~ (built 2026-12-23); **now: the start on Monday
   2026-12-28 (owner, 2026-12-24), docs/plans/PUBLISHING-FOR-REAL.md, section 3**; ~~fewer sealed company figures on the day page (proposal 5)~~ (built 2026-12-23).
   ~~Open before the pilot: the rule on `main` that refuses rewriting (record 0004), and a way to read the usage
   percentages~~ (done 2026-11-21: the ruleset is on and tested; the usage figures come from the project's own
   status line, see "The daily round", "Usage").
4. Streams 4-5, the scoring rules, the owner's go; the funds start for 26 weeks. No waiting for a date (owner, 2026-11-17): the pilot starts as soon as the setup is done, and the funds start right after the pilot and the owner's go. Target (owner, 2026-11-18): the pilot starts at the end of November 2026. Needed before it: streams 0-3, record 0009, the agent files, the decision log with its leak check, and the fund books.
5. In the first live weeks: the app, the alerts and the first monthly letter. A review with the owner every month.

## Day-1 archive
A job that runs every night at 23:30 and saves a few public files exactly as published, because their publishers
overwrite them. It does no analysis. What, where and why: docs/decisions/0001-day-1-archive-storage-and-backup.md.

- **Saved:** trial records with a company involved (ClinicalTrials.gov; since 2026-12-12 also the trials of a short
  private list of sponsor names that the registry does not class as industry, see docs/decisions/0001, update
  2026-12-12), five European Medicines Agency files, the
  Nasdaq symbol lists, and the daily holdings of the XBI fund.
- **Where:** `~/bobby-hedgefund-data/archive/` (never in git). The machine's nightly encrypted backup covers it.
- **If something fails:** a phone message "Bobby archive". Then:

```
bobby-archive status               # last run per source, stored size
bobby-archive verify               # re-reads every file and checks it against its fingerprint; writes nothing
                                   # (answers "busy" while a nightly run is still waiting to retry a file)
bobby-archive run                  # run the daily download by hand
bobby-archive baseline             # one-time full copy of the trial records (--resume if interrupted)
bobby-archive sec-companies        # monthly, by hand, during the day: SEC ticker file and filing lists (hours;
                                   # --limit N for a first try, --resume to continue; no new request after
                                   # 22:30, so the nightly run is never kept waiting)
```

The nightly job runs an installed snapshot of the program, not this folder. After changing the archive code (merged
and tested), install the new version:

```
cd ~/projects/bobby-hedgefund
uv run ruff check && uv run ruff format --check && uv run pyright && uv run pytest
systemd/install.sh                 # installs the snapshot and the timer; refuses uncommitted or failing code
```

## Daily prices (stream 1)
Design: docs/decisions/0007. Stored in `~/bobby-hedgefund-data/prices/` (never in git, **never published**: the
price service's terms forbid it), with its own list of fingerprints. A timer runs `bobby-prices daily` at 07:30 and
12:30; a failure sends a phone message "Bobby prices".

```
bobby-prices status                # last run, and which days are stored
bobby-prices verify                # re-reads every file and checks it against its fingerprint; writes nothing
bobby-prices daily                 # the morning download by hand: missing days of the last two weeks, the splits
bobby-prices backfill              # one-time: two years of history (about 2 hours; run it again to continue)
bobby-prices check --days 5        # list closing prices that moved by more than half without a share split
bobby-prices purge                 # deletes every saved price; only for the day the account with the service ends
```

- One file per trading day: opening, highest, lowest and closing price and the volume of every US share, as they
  were traded on that day (not recalculated afterwards for share splits). Plus the service's list of share splits.
- There is no second price source. Instead `check` compares each day with the day before and writes
  `prices/checks/<date>_jumps.csv`: a list to look at, not a list of errors (a trial result can halve a share).
- A working day without prices counts as "market closed" only when it is more than four days old and is a regular
  US market holiday, or when the service said so twice. A recent day that looks half-filled is asked again.

## Universe and linking table (stream 0)
Design: docs/decisions/0006. The commands read the archive and the prices and write dated files next to them; they
never replace a file (a second run on one day gets `-2` in its name). The results are private: they hold the XBI
flag and numbers computed from prices, and are never committed.

```
bobby-universe candidates          # companies that can enter the universe, before the filter on size and trading
bobby-archive sec-shares           # monthly, by hand, after sec-companies: the candidates' reported share counts
                                   # (about 45 minutes; run it again to continue; --limit N for a first try)
bobby-universe build               # the universe: every candidate through the filter, with the numbers used
bobby-universe sponsor-names       # every company-like sponsor name in the archived trial records (2 minutes)
bobby-universe match               # suggested sponsor names per universe company: the review sheet for the owner
bobby-universe decisions <sheet>   # take over the owner's decisions from the filled-in review sheet
bobby-universe linking             # the linking table (company, sponsor names, trials) from the decisions so far
bobby-universe missed-check        # draw 20 companies at random for a by-hand search for missed names
```

- `universe/<date>_candidates.csv`: one line per company with one of our four industry codes or a place in the
  XBI fund: SEC company number, name, tickers, industry code, the door it came through, whether it reports as a
  foreign company (left out of version 1), former names, a check of its ticker against the Nasdaq lists, and the
  name the fund's file gives it. A fund holding that cannot be linked to exactly one company goes to
  `<date>_xbi-unmatched.csv` instead of being guessed. `<date>_inputs.txt` lists the archived files that were
  read, with their fingerprints.
- `universe/<date>_universe.csv`: every candidate with "in" or "out", **every** rule it fails, and the numbers
  used with their dates: the share count and where it comes from, the last closing price, the market value, the
  average traded per day over 60 trading days. The rules are those of record 0006: market value $300 million to
  $10 billion, at least $2 million traded a day, share price at least $2, listed on Nasdaq or the New York Stock
  Exchange, not a shell company, not a foreign filer, not marked "not biotech" by the owner. It refuses to run on
  incomplete share counts or on prices older than a week.
- `linking/<date>_review.xlsx`: the sheet the owner fills in. One grey line per company, under it the sponsor
  names from the trial registry that may be the same company, with a column "decision" (yes / no / parent or
  subsidiary; on the company line: not biotech). **Nothing is accepted automatically.** A read-only machine copy
  (`<date>_review.csv`) is kept next to it, and a filled-in line is only taken over when it still agrees with that
  copy, so a slip of the keyboard in another column cannot link a wrong name.
- `linking/decisions.jsonl`: the owner's decisions, one per line; the file only ever grows. A changed mind is a
  new line that points to the old one; every line carries the fingerprint of the line before it.
- `linking/<date>_linking.csv`: the linking table as it follows from the decisions on that date: company, sponsor
  name, relation, its trial numbers. Trials run by a partner under another sponsor name are missing until the
  drug-name step is built.
- `linking/<date>_sponsor-names.csv`: sponsor name as written in the registry, its classes, number of trials,
  one example trial.
- In these files a text that a spreadsheet would run as a formula (starting with `=`, `+`, `-` or `@`) has an
  apostrophe in front.

## SEC filings (stream 2)
Design: docs/decisions/0008. The nightly archive run fetches, for every company in the newest universe file, its
filing list and each new filing of the kinds we follow, as the one complete text file, stored as received in the
archive (`raw/sec-filings/`). Followed: event reports (8-K), share sales (S-3, 424B5), insider trades (Form 4),
holders of more than 5% (Schedule 13D and 13G), quarterly and yearly reports (10-Q, 10-K), and their amendments;
from 1 September 2026 on. One request a second; a refusal stops the job for that night.

```
bobby-archive sec-filings          # the same job by hand, for the first fetch (--limit N for a first try)
bobby-archive sec-crosscheck       # weekly, by hand: compare with the SEC's own list of each day's filings
bobby-filings recent --days 7      # what was stored: the items of each event report, the lines of insider trades
```

Reading (`src/bobby_hedgefund/filings/`) never touches the network: it takes the kind of filing, its dates, the
items of an event report and the transactions of an insider trade from the stored file. The filings' own text
belongs to the companies: it is only summarised and linked, never republished at length.

## Trial-record changes (stream 3)
A timer runs `bobby-trials changes` every night at 01:15, after the archive run. It downloads nothing: it reads
every archived copy of every trial record, oldest first, and lists each change in a fixed set of fields, with the
old and the new value and the two archived files they were read from.

```
bobby-trials changes               # by hand; a few minutes; writes only changes no earlier run wrote
```

- Followed fields: overall status, why stopped, start date, primary completion date, completion date, phases,
  number of patients, primary outcomes (measure and time frame), lead sponsor, has results, results first posted.
  For a date the line also says how many days it moved. The list is fixed in
  `src/bobby_hedgefund/trials/changes.py`: the spec's one side-hypothesis (registry edits against later price
  moves, docs/SPEC.md section 4) is measured on it, so changing it later is a change of that measure.
- `~/bobby-hedgefund-data/trial-changes/<date>_changes.jsonl`: one line per change. Each run writes only what
  is new; all the dated files together are the full list since the first copy of the registry (2026-11-16). A
  night without news writes nothing. `<date>_changes-inputs.txt` lists the archived files that were read.
- Shown this way is what the registry *posted*; a change is seen on the night its record was archived.
- An archived page or record that cannot be read is counted and reported once (phone message "Bobby trials"),
  not every night.
- **Key facts of the linked trials** (since 2026-12-12; pilot report, proposal 1): in the same reading of the
  archive the nightly run keeps the newest copy of every trial that a linking table names, and writes its key facts
  (title, phase, status, design, number of patients, conditions, interventions, dates, main and secondary goals,
  whether results were posted, the registry's short summary cut to 800 characters) to
  `~/bobby-hedgefund-data/trial-records/<date>_records.jsonl`, with a list of inputs. No names of people, contacts
  or places are kept. A night on which nothing changed writes nothing. `bobby-trials records` does only this, by hand.

## Cash figures and catalyst calendar (streams 4 and 5)
Design: docs/decisions/0011. Straight after the trial job, the same nightly service runs `bobby-filings derive`. It
downloads nothing and uses no model.

```
bobby-filings derive               # by hand; ~3 minutes the first time, under a second when nothing is new
```

- **Cash (stream 4):** from the tagged figures of every stored 10-Q and 10-K it takes cash, short- and long-term
  investments and cash used in operations over the longest period that ends at the report's end. From these it
  works out the burn per month and the months of cash. It also keeps the company's own sentences on how long its
  cash lasts and on "substantial doubt". Written to `~/bobby-hedgefund-data/money/<date>_reports.jsonl`.
- **Calendar (stream 5):** FDA decision dates and expected-data periods taken from the company's 8-K, 10-Q and
  10-K filings and their press releases, each with its sentence. It also holds the main completion dates of the
  linked final-phase trials that have not posted results. A newer filing replaces an older one's dates of the same
  kind. Written to `~/bobby-hedgefund-data/calendar/<date>_calendar.jsonl`.
- Both files have a list of inputs (when made, every stored file read). A new file is written only when
  something changed, so every change is dated. A filing already read is not read again.
- **Used by:** the session preparation (`cash.md` and `calendar.md` in the company folder, a date within 60 days
  for the order of deep analysis) and the Rules fund (record 0010). Each uses the newest file made before its cut-off.
- **Measured** (2026-12-12): 228 of 229 reports read; 542 current calendar entries for 186 companies; of 20
  random entries from filings, 17 right, 2 partly right, 1 vague (before the review's fixes, which took out more
  noise).

## Session preparation
Design: docs/decisions/0003 (point 1) and 0009. The first thing a daily round does, before any model has read
anything.

```
bobby-session prepare              # build today's session folder at the data cut-off (now)
```

- **Where:** `~/bobby-hedgefund-data/pilot/sessions/<date>/` (never in git; it holds numbers from prices and text
  from filings). Made once per day and never changed; its files are read-only.
- **Only what was saved before the data cut-off.** A saved file counts by the time in its line of the saved-files
  list, never by a date of the file system. A file our own jobs made (the universe, the linking table) is used
  only when every file in its own list of inputs was saved before the cut-off.
- **Per company** (`companies/<SEC number>/`): `company.md` (who it is, its line of the universe list without
  prices or anything about the XBI fund, what is new since the last session), `numbers.md` (worked out by script
  from saved prices; private), `trials.md` (its linked trials from the linking table and their changes; for a
  company that may be analysed today, is held or has a report also the key facts of up to 25 of its trials that
  can still give news, each with its own number, from the newest facts file made before the cut-off), for the
  same companies `cash.md` and `calendar.md` (streams 4 and 5, each figure and date with the number of its
  filing or trial), the new
  filings as plain text (the form itself and its press releases), and our own newest report on it, with a note
  that gives today's numbers for the filings it cites.
- **Earlier filings** (since 2026-11-27): a company the order of deep analysis can reach today (news, a holding,
  a catalyst, the next in the rotation) also gets its filings of the 90 days before the cut-off, at most 30,
  marked `earlier` in the list of inputs and under their own heading in `company.md`. They are never news, so
  analysts can cite the filings behind an earlier report and read the last quarterly report.
- **`inputs.jsonl`**: one numbered line per source with its fingerprint, the time it was saved and its link. The
  agents name their sources by these numbers; the session's first log record carries the fingerprint of this list.
- **Screening:** `screening/batch-NN.md` with a short digest per company that has news, 25 a file. Companies
  without any new item are listed in `no-news.txt` by the script and are sent to no model.
- **What counts as new:** what no earlier session was shown (their lists of inputs are read), saved before the
  cut-off. A filing or a change older than three days before the last session that was only fetched now is left
  out (and counted). A move of the share of 15% or more since the prices the last session saw counts as an item
  by itself. A filing a company made as a holder of another company's shares is marked as such and is no news
  about the company itself.
- **Not in the folder at all:** the companies that are in the universe through the XBI fund only (record 0009,
  open point 2). Their names go to a private list that only grows; they are taken out of every text copied into
  the folder, and the log and the publish script use the list as a last check.
- **Trials** are linked through the linking table once the owner's check has made one; until then each company's
  trial file says "not linked yet" and the changes are only counted.
- **Who gets a deep analysis** (`session/select.py`, the order of the spec): holdings with news, then what the
  screening flagged, then a catalyst within 60 days (a date on our calendar or of an open forecast), then the
  rest in a fixed rotation.

## The daily round
Design: docs/SPEC.md section 1; docs/decisions/0003 and 0009. **Until the file `LIVE` is in the data folder every round
is a pilot round: its trades do not count and nothing is sent to GitHub.**

**On weekdays it starts by itself** (docs/decisions/0003, update 2026-12-29). A timer runs `bobby-round` at 08:30, and
another one five minutes after the machine starts, for a machine that was off or went down that morning. It opens a fresh background session when the US market is open today and
there is no round yet, waits until 13:00 for a late nightly job, the internet or the GitHub login, and watches the round to its end. When something goes wrong
the owner gets a phone message "Bobby round" with the reason; a round that went well sends none.

```
bobby-round check                             # what it would do right now, and why; starts nothing
systemctl --user list-timers bobby-round.timer        # when it comes next
journalctl --user -u bobby-round --since today        # what it did today
systemctl --user disable --now bobby-round.timer bobby-round-boot.timer      # stop starting rounds
systemd/install.sh                            # start again (or: enable --now bobby-round.timer, enable bobby-round-boot.timer)
systemctl --user start --no-block bobby-round         # what the timer does, now: it can start a real round
```

**Moving to another machine.** Rounds may start on one machine only. In this order: on the old machine
`systemctl --user disable --now bobby-round.timer bobby-round-boot.timer` (with the other timers, and not while a round runs); copy the data folder;
on the new one log in to Claude Code and `gh`, open Claude Code once in the project folder and accept that the folder is trusted,
run `systemd/install.sh` there, and then `bobby-round here --moved`. Until that last step a copy of the data folder starts
nothing on the new machine and says so by phone. The program cannot see whether the old machine's timer is really off: that is the
step that keeps two machines from running the same day. To go back: the same steps the other way round. `bobby-round check` shows on either machine where it stands.

**By hand:** open a fresh session in this folder (a new one, or `/clear`) and type
`/bobbyhedgefund-day`. Everything after that runs by itself. The command refuses in plan mode (before anything
runs, so nothing is used up: switch it off with Shift+Tab and type the command again), in a session that is not fresh,
in one that has done a round before, when the day already has a round, when last night's jobs did not run, when
the project folder has changes that are not committed, and while a file named `STOP` is in the data folder. A real
round also refuses without internet, or when the folder is not equal to `main` on GitHub. When GitHub could not be
reached at the end of a round, the summary says NOT PUBLISHED YET; the next `/bobbyhedgefund-day` sends that commit first.

**Started through the master session** (docs/decisions/0003, update 2026-12-24), for example when the scheduled round did
not run. The owner may also ask for the round in
their master session, on that day and in their own words. That session then runs this in the project folder (not in a
worktree), with the date and the words filled in and the rest as it stands (written this way, an apostrophe in the
words does no harm):

```
prompt=$(cat <<'EOF'
/bobbyhedgefund-day The owner asked through the master session on YYYY-MM-DD: "<their words>"
EOF
)
claude --bg --name "bobby-hedgefund: round" --model claude-opus-5-6 --effort high --permission-mode auto "$prompt"
```

- One line, at most 500 characters, no backticks and no `<` or `>`. A background session refuses the command without the
  words, or with another day's date, before anything runs. That also holds when the owner attaches to a
  background session and types the bare command there; in a session they started in a terminal it is enough.
- **The session list's `state` says nothing here:** a session of a round shows the state "working" before, during and after
  it, also when the start was refused (seen 2026-12-24). In `claude agents --json`, `status` tells more: "busy" while it
  prepares (one to five minutes) or runs, "idle" when it is done or was refused. Then `claude logs <id>`, or the last
  message in its record, shows which: the summary, or `NOT DONE` / `Not started` with the reason.
  `uv run bobby-session clock` shows the minute of a running round.
- The round needs nothing from the owner. Its last message is the summary; the master session passes that on. Send the
  round's session no messages. After a refusal, solve the reason and start a new session with the same request; a
  round that broke off may be started once more that day, also on the same request.

```
bobby-session start --session-id <id>   # step 1 (the command runs this itself, before any model reads anything)
bobby-session book                 # step 2: fills, company events and values since the last session
bobby-session screening            # step 3: prints the agents to start; then: bobby-session collect screening
bobby-session analysts             # step 4: who gets a deep analysis; then: collect analysts (joins the report)
bobby-session debate               # step 5, Debate fund only: bull and bear, two rounds; then: collect debate
bobby-session managers             # step 5: three runs per AI fund; then: collect managers
bobby-session decide               # step 6: two of three, the limits, the day's records (final from here)
bobby-session publish              # steps 7 and 8: the day page and the commit (pilot: on this machine only; real: sent)
bobby-session end                  # step 9: copy of the conversation, usage per role, the summary
bobby-session clock                # the minute of the round and what is still allowed
bobby-session end --abort          # after a round that broke off: switch its checks off (one restart is allowed)
bobby-session fill-live            # once, before the first real round: the pilot's list of names and its reports
bobby-session canary               # first pilot days: one agent tries to read outside the folder; must be refused
```

- **The session decides nothing.** It runs these commands and starts the agents they print, each with one fixed
  sentence. A script takes every answer from the agent's own record and checks: the starting sentence, that
  nothing else was said to it, the tools it used and where, its model and effort against its agent file, and
  the form of the answer. An answer that fails any of these is thrown away; nothing is repaired or retyped.
- **The step clock is the script's:** no new deep analysis after minute 20; an analyst's answer after minute 28
  waits for the next session; a portfolio manager's answer after minute 38 is "no decision today: out of time";
  hard stop at 45. At most four deep analyses, or two on a day with weekly or monthly extras.
- **Weekly check on the screening** (first round of a week): Opus judges again up to 20 companies the
  screening passed over in the week before, from the same lines of news, without seeing the screening's verdict;
  how many it would have looked at deeper goes into `usage.json` (spec, section 3; the rule is applied at the
  monthly review).
- **Three runs per fund.** A new position needs at least two of three, at the smallest size among them, with
  that run's thesis. Everything else follows run number 1. One readable answer is enough for selling, not for
  buying. The log records what each run said.
- **Where things go** (all in `~/bobby-hedgefund-data/pilot/`, never in git): `sessions/<date>/` (what the agents
  may read, plus `round/` with the day's reports and each fund's own file), `rounds/<date>/` (the round's state,
  the collected answers, the minutes per step, `usage.json`), `reports/<SEC number>/<date>.md` (our reports: a
  company with a report is on the covered list), `conversations/<date>_<session>/` (the copy of the session's
  records, with fingerprints; completed at the start of the next round), `staging/` and `track-record-repo/`
  (the log, the day pages and the pilot's local commits).
- **One restart** after a round broke off, in a new fresh session; it keeps the first start time and data
  cut-off. A second break makes the day a skipped day.
- **Usage** is counted from the session's own records: runs, model, effort, tokens and seconds per role, minutes
  per step, how often the three runs agreed. The share of the five-hour and weekly limits is only given by Claude
  Code to the status line, so this project has its own status line (`.claude/statusline.py`, switched on in
  `.claude/settings.json`). It shows the two percentages and saves them to `usage/rate-limits.json` in the data
  folder (with their reset times, the time saved and the session's id; nothing else from Claude Code's description);
  `start` keeps a copy with the round and `end` writes both into `usage.json`. Only recent figures count (at the
  start: saved in the last ten minutes; at the end: saved after the round began), and a window whose reset time has
  passed is left out, so old figures never pass for today's. To remove it: delete the `statusLine` key and the script; the round then simply
  records no percentages.

## Agents
Design: docs/decisions/0009 and 0003 (point 3).

- **`.claude/agents/bobby-*.md`**: screening (Haiku), the weekly check on the screening, four analysts, the results
  reader, bull and bear (Opus, high effort), one portfolio manager per AI fund (Fable, high effort). Every file
  has `tools: Read, Grep, Glob` (no web, no command line, no way to start another agent), no project briefing, a
  full model name and a fixed effort. Each ends in a fixed form of answer that a script reads and checks.
- **One source.** The files are checked copies of `src/bobby_hedgefund/session/roles.py`; a test fails when they
  differ. To change a role, change it there, run `roles.write_files`, and review the difference: the fingerprint
  of the file goes into every log record that agent contributes to.
- **`.claude/hooks/bobby_hooks.py`**, run by Claude Code itself:
  - *fence* (named in every agent file): an agent may read only inside the session folder; links are followed
    first, a search must name a folder, and anything it cannot judge is refused;
  - *agent-start*: during a round an agent is started only with the exact sentence the script printed for a
    task, with that task's agent, once, without a model or effort chosen by hand;
  - *no-edits*: during a round the leading session changes no files and does not move to a worktree;
  - *hands-off*: during a round no agent is sent a message, and none is stopped before the script says so;
  - *round-commands*: during a round the command line is only for `bobby-session <step>`, one at a time;
  - *session-start*: notes whether a session is new, cleared or resumed, for the fresh-session check;
  - *not-in-plan*: refuses `/bobbyhedgefund-day` typed in plan mode, before its first step runs (pilot report,
    proposal 4; tested 2026-12-12 in a copy of the project);
  - *asked-by-owner*: only the owner starts a round. In a background session it refuses the command unless today's date
    and the owner's own words stand behind it, or it is the timer's fixed sentence right after `bobby-round` announced it
    (record 0003, update 2026-12-29); a program without a person (`claude -p`) and a model that starts the
    skill by itself are always refused (record 0003, update 2026-12-24).
- **Outside a round all but the fence, not-in-plan and asked-by-owner do nothing** (and the fence exists only inside an agent). A round is active while `round-active.json` in the data folder
  names the running session and is younger than 90 minutes.
- Refusals are noted in the round's folder, and later in the log.

## Decision log
Design: docs/decisions/0004 and 0009. Until the funds start only the **pilot** log exists, in
`~/bobby-hedgefund-data/pilot/` (never in git, never sent anywhere); the real one starts with the owner's go.

```
bobby-log verify                   # re-check the whole chain of fingerprints and the private files; writes nothing
bobby-log verify --dir <folder>    # the same for a copy of track-record/ (anyone can run this; public half only)
bobby-log show --day 2026-11-30    # print records (--open also shows sealed content: private)
bobby-log head                     # the newest fingerprint and the number of records
bobby-publish plan                 # what publishing would do; writes nothing
bobby-publish day 2026-11-30       # the day's one commit (pilot: in a repository inside the pilot folder)
```

- `staging/`: the public files as they are prepared, exactly the tree that is placed in `track-record/`:
  `log/<year>/<month>/<date>.jsonl` (one record per line), `HEAD` (newest fingerprint and number of records),
  `forecasts.csv` (only grows; an outcome is a new line).
- `timestamps/`: per day a copy of `HEAD` and its [OpenTimestamps](https://opentimestamps.org) proof. To check one:
  `ots verify -f <date>.head <date>.complete.ots` (free program; needs a Bitcoin node).
- `log-private/`: per record with sealed content one file with that content and the random values. Falls under
  the deletion rule for prices (`bobby-prices purge`); after it `verify` reports "content deleted under record
  0007" instead of damage.
- **The fingerprint of a record** is the SHA-256 of: the fingerprint of the record before it, a line-feed, and the
  bytes of the line. The first record starts from a fixed value: the SHA-256 of the text
  `bobby-hedgefund decision log, format 1, live` (for the pilot the last word is `pilot`, so a pilot record can
  never be placed in the real log).
- **A sealed field** shows the SHA-256 of: a random value (64 characters), a line-feed, and the content written in
  the log's fixed form. Example to check a program against: random value sixty-four zeros and the content
  `"12.34"` give this fingerprint (sha256): `2c8629da9624bda7b55097b55a1f701433a8d067599434728e2f7fd1b28d4f21`.
- The fixed form of a line: field names in alphabetical order, no spaces, letters outside the basic English set as
  codes, and no number with a decimal point (money is whole cents, a percentage is text such as `2.5%`).
- Live mode refuses to run until a file named `LIVE` exists in the data folder: the owner's go.

## Fund books
Design: docs/decisions/0005. **Paper money only: there is no broker and no real order; a trade is a line in our own
log.** Everything these commands compute comes from prices and stays in the data folder.

```
bobby-funds start --funds careful,rules,dice   # start funds with $1,000,000 of paper money each
bobby-funds book                   # book fills, share splits, takeovers and the values since the last booked day
bobby-funds draw                   # first session of a month: the Rules and Dice funds are drawn anew
bobby-funds check                  # recompute every stored value from the log and the saved prices
bobby-funds status                 # positions, cash and waiting orders (private: for your own screen only)
bobby-funds event --kind "cash takeover" --cik ... --effective ... --filing <SEC link> --cash-per-share 12.50
```

- **The log is the only truth.** Positions, cash and values are added up from its records; `check` does that
  again from scratch and compares with what was stored, to the cent.
- **Booking** goes trading day by trading day, also over days without a session. It stops at a trading day whose
  price file is not stored yet, at a day newer than the saved list of share splits, and before the day of a
  session whose time of publication the log does not hold yet (its orders have no fill day until then).
- **The fill day** follows from when the day's publication was received (docs/decisions/0003): the first trading
  day whose opening is at least 30 minutes later, and never the session's own day when it started at or after
  14:00 Amsterdam time. The days the exchange is closed are a hand-made list in `funds/calendar.py`, copied from
  the exchange's page; it covers 2026 and 2027 and must be extended for later years.
- **Limits in code**, checked when a decision is made, with waiting orders counted as filled: at most 5% per stock
  (8% for Bold), 25 positions, 3 positions with a make-or-break result within 30 days (8 for Bold), only covered
  companies of the universe, nothing bought at 30% or more below the fund's own highest value, no trade below
  0.5%, one order per company in a round. The public log does not name that 30% rule when it stops a buy, and
  seals a size that follows from what a position is worth: both would give a return away.
- **Company events.** Share splits come from the saved list of splits and are marked "not checked against the
  filing". A takeover is entered by hand from its SEC filing with `bobby-funds event` and booked in the next round.
- **Dice.** For fund number n, every covered company gets the SHA-256 of the text made of the starting number,
  the month (`2027-02`), n and the company's SEC number, each on its own line; the fund holds the 20 with the
  lowest fingerprints. The public log holds the starting number and each month's covered list; the funds' orders,
  fills and values are in private files whose fingerprints are logged (sealed).
- **Rules** draws on the first session of a month from the newest cash and calendar files made before the
  cut-off (streams 4 and 5). It holds, at 5% each, at most 20 covered companies with at least 18 months of cash and
  an FDA decision or a large final-phase trial within six months, nearest first. Its exact rules, like those of
  Dice, are in record 0010. Without those files it holds nothing and the log says why.
- The index funds XBI, IBB and URTH are bought on day one and held; their values are stored privately only.

## Track record
In `track-record/` since 2026-12-28: every decision of every fund with
its reasoning and time, the day it was filled, the score of every forecast, and a regular plain-language report.
Fund values, returns and comparisons with index funds are not published: the price service's terms do not allow
public display of anything computed from its prices (docs/decisions/0007). They are kept privately.
Published decisions are never edited afterwards. That nothing is added with hindsight follows from fixed rules
(docs/SPEC.md, section 2): a decision is public before the price it gets exists, and published history cannot be rewritten.
The record is built from real market and trial data; the data files themselves are not published (see below),
only our own numbers and conclusions, with the sources named. The form is set in docs/SPEC.md, section 5: a folder
`track-record/` with the decision log, a readable page per day, the forecasts and a monthly letter.

## Data sources and credit
The project follows each source's terms of use. No file from any source is in this repository, and none will be:
published results show only our own analysis, with the source named. This project is not affiliated with or endorsed
by any of them. Downloaded so far (details and terms per source: docs/decisions/0001):

| Source | What we save | Condition we follow |
|---|---|---|
| [ClinicalTrials.gov](https://clinicaltrials.gov/) (U.S. National Library of Medicine) | Trial records with a company involved | Free for everyone. In anything published from it: credit ClinicalTrials.gov as the source, keep it current, show the date the data were processed, and describe any change made to the data ([terms](https://clinicaltrials.gov/about-site/terms-conditions)). We send at most one request per two seconds |
| [European Medicines Agency](https://www.ema.europa.eu/en/about-us/about-website/download-website-data-json-data-format) | Five data files on medicines | Reuse allowed with the source credited ([legal notice](https://www.ema.europa.eu/en/about-us/about-website/legal-notice)) |
| [Nasdaq Trader symbol directory](https://www.nasdaqtrader.com/Trader.aspx?id=SymbolDirDefs) | Lists of US-listed symbols | Copyright Nasdaq, Inc. One copy for personal, non-commercial use; the files are never passed on or published ([terms](https://www.nasdaqtrader.com/Trader.aspx?id=CopyDisclaimMain)) |
| [State Street, SPDR S&P Biotech ETF (XBI)](https://www.ssga.com/) | The fund's daily holdings file | Personal use only; the file is never passed on or published ([terms](https://www.ssga.com/us/en/intermediary/footer/terms-and-conditions)) |
| [U.S. Securities and Exchange Commission, EDGAR](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) | The ticker file and each listed company's filing list; reported share counts of candidate companies; filings of the universe's companies; the daily index of filings (from 2026-11-18) | Free for everyone; at most one request a second with a declared contact, as the SEC asks; the filings' own text belongs to the companies and is only summarised and linked, never republished at length (docs/decisions/0008) |
| [Massive](https://massive.com/) (closed, commercial service; free plan) | Daily prices of all US shares, and the list of share splits (from 2026-11-18) | Personal use only. **Nothing from it is published, and nothing computed from it**: no price, no fund value, no return ([terms](https://massive.com/legal/market-data-terms-of-service); docs/decisions/0007). Everything saved is deleted within 30 days if the account ends. At most five requests a minute |

Services used by the publication itself (from the first real round): GitHub's public activity list of this repository
(when a publication was received) and the volunteers' servers of [OpenTimestamps](https://opentimestamps.org) (a
scrambled fingerprint goes out, a proof of time comes back).

Sources that were only read for the research are linked where they are used in `docs/research/`. Candidates for later
streams, with their terms: docs/research/DATA-SOURCES.md.

## Licence
Code: MIT (`LICENSE`). Reports, decision records and results (`docs/`, this README): Creative Commons Attribution 4.0
(`LICENSE-CC-BY-4.0`). Why: docs/decisions/0002-licences-mit-and-cc-by.md. Files from the data sources are not part
of this repository and keep their own terms.
