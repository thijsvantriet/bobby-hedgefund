# 0003. How the agents run: sessions opened by hand, skipped days, and the moment a decision counts
Date: 2026-11-17
Status: accepted (owner, 2026-11-17: read the main points and said "merge")

## Context
The agents are Claude models. Something has to start them every day, and the way they are started decides three
things that are costly to change once the funds run:
- whether the use of the owner's Claude subscription is allowed at all;
- whether the owner, or the program, could pick results with hindsight (by choosing when to run, or by running again);
- at which price a decision is booked.

The spec made these choices (`docs/SPEC.md`, sections 1 and 2; owner, 2026-11-16 and 2026-11-17). This record
writes them down with their reasons, checks them against the documentation as it is today, and fixes the few details
the spec left open: how a session is recognised as fresh, which tools the agents get, and where the trading
calendar comes from.

Requirements: paper money only; no look-ahead; no money spent on models (the subscription, no API); the owner's
only action is typing one command; a decision is public before the price it gets exists.

## Options considered

**What starts the agents** (from `docs/research/notes/H-how-agents-run.md`, checked again 2026-11-17)

| Option | Runs without the owner | Allowed on a subscription? | Verdict |
|---|---|---|---|
| A. Claude API key, started by a timer | Yes | Yes, but paid per use | Ruled out: the owner spends no money on models |
| B. Subscription login, started by a timer | Yes | **Unclear.** The consumer terms bar automated access "except … via an Anthropic API Key or where we otherwise explicitly permit it" | Not without Anthropic's explicit yes |
| C. Scheduled task in the cloud, or in the desktop app | Yes | Yes, documented | Cloud: starts from a copy of the repository, so it cannot read the data folder, and the data may not be in a public repository. Desktop app: runs only while the app is open, is in beta on Linux, and runs a missed task once afterwards, which breaks the "nothing is caught up" rule |
| **E. The owner opens a session and types one command** | No | Yes: ordinary use | **Chosen** |

The letters are those of the research note. Its option D (a schedule inside a session that stays open) is left out:
such schedules end after seven days.

**The price a decision gets**

| Option | For | Against |
|---|---|---|
| The closing price of the day of the decision | Simple | On a late session that price already exists: the decision could have seen it |
| **The next opening price after publication** | The first price nobody could have known. It is what the free price data offers (one opening and one closing price a day), and it is the default in the common back-testing programs, which call filling at an already known price "cheating" | A decision made in the morning is booked a few hours later; a decision made in the evening, a day later |
| A price during the day (for example one hour after publication) | Closest to the decision | Needs paid minute-by-minute data |

**Where the list of US trading days comes from**

| Option | For | Against |
|---|---|---|
| **A hand-made list for the months the experiment runs**, copied from the exchange's own page with the link and the date | No dependency; ten lines a year; anyone can check it | Must be extended by hand; an unplanned closure (a day of mourning, a storm) is not in it |
| The open-source library `exchange_calendars` (Apache 2.0, active) | Kept up by others, many years | Brings the large pandas package into the daily run; unplanned closures depend on volunteers updating it |
| No list: the first day that has a price is the fill day | Always right afterwards | The session cannot say beforehand which day it is deciding for |

## Decision

### 1. Sessions opened by hand (option E)
- One Claude Code session per day, in the project folder, started by the owner typing `/bobbyhedgefund-day` (since
  2026-12-24 also by the owner asking their master session, since 2026-12-29 by a timer on weekdays, see the updates of
  those days). No API. (Until 2026-12-29: no timer, no scheduled task.)
- The command is a file in this repository (`.claude/skills/bobbyhedgefund-day/`), set so that only typing it
  starts it (since 2026-12-24: typing it or passing it on, see the update of that day): a model cannot start it by
  itself.
- **The first thing the command does is run a script, before any model has read anything.** That script does the
  checks of step 1 of the spec and writes down the start time and the data cut-off. If it refuses, nothing else
  happens.
- **The data cut-off is that start time.** The script then fills a folder for this session with copies of the files
  the agents may read, and takes only files that the saved-files lists show as saved before the cut-off.
- **Which code runs.** The session runs the code of the main branch as it is on GitHub. The script first tidies up
  what an earlier session may have left behind, in this order:
  1. files in `track-record/` that were written but never committed (a crash in the middle of step 6) are removed;
     they are copies, the day's records are prepared in the data folder and only placed in `track-record/` at the
     moment of the commit;
  2. commits that the publishing script made earlier and that GitHub has not received yet (publishing failed) are
     sent now. Only commits made by that script, touching only `track-record/`, are sent this way.

  Then it refuses when another branch is checked out, when files have been changed and not committed, or when the
  local main branch still differs from the published one (for example because there is no internet: a session that
  cannot publish does not run). Work in progress can therefore never write the real log (the same idea as the
  installed copy that the nightly archive runs, `docs/decisions/0001`).
- Step 1 checks the morning price download (record 0007) as well as the nightly jobs.

### 2. A fresh session, and one round a day
The script refuses to start a round unless all of these hold:
- the session was just opened, or just emptied with `/clear`. Claude Code tells a small helper (a "hook") how each
  session began. A session that was resumed, shortened or copied from an earlier one still carries old reading, and
  is refused;
- this session has not started a round before, finished or not;
- no round was committed yet for this calendar day (Amsterdam time);
- no `STOP` file is present in the data folder.

**The one restart after a crash** (spec, section 2, point 5) happens in a new fresh session, because the crashed
one counts as used. It keeps the **first** start time and data cut-off of that day, so the fill day cannot move and
no newer data comes in; it re-uses the reports already saved and reads the same session folder. A second crash makes
the day a skipped day.

Refusals, restarts, and the creation and removal of the `STOP` file are noted in the data folder at once, and
written to the log as records in the next round that is committed. Nothing is written to `track-record/` outside
a round.

### 3. What the agents can touch
The spec says the agents get no web search and no web access. This record makes that precise, in two layers:
- **Every agent file lists exactly the tools it may use: only tools that read files.** No command line (a command
  line can fetch web pages too), no web tools, no connectors to outside services. An agent file without such a list
  would get every tool, so a test checks every agent file for it.
- **A file-reading tool can read any file on the machine, so the tool list alone is not enough.** A small check
  that Claude Code runs before every use of a tool (a "hook") allows an agent to read only inside the folder
  prepared for this session, and refuses everything else: the settings file with the keys, the rest of the data
  folder, other funds' private files, the repository's history, and any file that a download job writes while the
  session runs. A refused read is logged.

A test tries to read a file outside the session folder and a file saved after the cut-off, and must be refused both
times; the pilot repeats that test in a real session. Everything that computes, downloads, writes the log or
publishes is done by scripts.

### 4. Skipped days and the fill day
As in the spec, section 2, unchanged:
- a day without a session is a day without trades for all five funds; nothing is caught up;
- **the fill day, in one sentence used by every record: the first US trading day whose opening is at least 30 minutes after GitHub received the publication;
  and for a session started at or after 14:00 Amsterdam time, never the day of the session itself.** In the normal
  case this is exactly the spec's rule: started before 14:00 on a US trading day and published at least 30 minutes
  before the opening gives that day's opening price, anything else the next trading day's;
- a decision is final when it is committed, and public when GitHub has received it (record 0004);
- if publishing fails, the same commit is sent again; the agents never run twice for one day;
- skipped days are counted and shown;
- a weekend session is allowed only to make up for a working day skipped in that same week, counts as that working
  day, and is filled at the next trading day's opening price; US market holidays are not skipped days.

Because the fill day depends on when GitHub receives the publication, **a decision record states the rule, not the
day**. The day itself is stated in the fill record, written by the next session (records 0004 and 0005).

### 5. The trading calendar
- A **hand-made list** of the days the New York Stock Exchange is closed, for the whole period of the experiment,
  copied from the exchange's page, with link and date, in the repository. The opening time is 09:30 New York time.
- Amsterdam and New York times are converted with the time-zone data that comes with Python, not by hand.
- A test compares the list with `exchange_calendars`. That library is used for the test only, not in the daily run.
- **Safety net:** when a fill is booked, the script checks that the day really has an opening price for the index
  funds. If the list said "trading day" and there is no price, the fill moves to the next day that has one, and the
  log says so. This covers unplanned closures.

## Differs from the spec
Nothing in the rules changes. Three additions make them more exact.
1. **A second period with a different opening time.** The spec mentions the weeks in March 2027 in which the US
   market opens at 14:30 Amsterdam time; these are 14 to 27 March. The same happens from 31 October to 6 November
   2027. That only matters if the experiment runs on after its 26 weeks.
2. **What the rule means in those weeks.** Published "at least 30 minutes before the open" then means published by
   14:00. A session takes 20 to 45 minutes, so in those weeks only a session started before about 13:15 gets the
   same day's opening price; a later one gets the next day's. The rule already gives the right answer; the owner
   should just know it.
3. **Reading is limited by a check before every tool use**, not only by the agent files (point 3 above). The spec
   speaks of the agent files only.
4. **A gap closed in the fill rule.** The spec says "every other case: the next US trading day". If publishing
   fails and GitHub receives the commit only after that next opening, the spec's words would give a price that
   already existed. The sentence in point 4 ties the fill day to the moment GitHub received the publication, so
   that can never happen.
5. Refusals and stop-file changes reach the log in the next committed round, not at the moment they happen.

## Consequences
- The use of the subscription is ordinary use by its owner: one person, one session, started by hand.
- Nothing runs when the owner does not start it. Skipped days cost nothing but are visible; fewer than half of the
  working days for two months stops the experiment (spec, section 9).
- Hindsight is closed off in three places: the start time is recorded before anything is read, a session cannot do
  a second round, and the price is one that did not exist yet.
- The agents depend completely on what the nightly jobs saved. Something that was not downloaded cannot be looked
  up during a session.
- Agents without a command line cannot run a calculation themselves; every number must be prepared by a script.
  That is rule 7 of the research anyway.
- The fresh-session check and the reading check rest on features of Claude Code that can change with a new
  version. If a check cannot tell how the session began or where a file is, it refuses; it never guesses.
- The owner must have the main branch checked out and clean when starting the day's session; otherwise the command
  refuses and says why.
- To check in the pilot, besides the spec's own list: that `/clear` is reported as a fresh start; that the effort
  level set in an agent file is really used.
- **Owner, 2026-11-17: after the pilot week, review how much the agents miss by having no web access** (for
  example a news article they would have wanted to look up). The session notes every time an agent says it lacked
  something. If it is a real problem, the way out that keeps the data cut-off is to save more beforehand (the
  company news feeds of stream 6, earlier than planned), not to let agents browse during a session.
- Found on the way, for record 0009: Claude Code removes its own session records after 30 days by default and writes
  them with a small delay, so the copy for our data folder is best made (or completed) at the start of the next
  session. The usage percentages are only given to the status-line script, which must write them to a file for the
  session to read.

## Revisit
Revisit: by 2027-03, or when Anthropic changes its consumer terms or the usage rules of Claude Code, when a new
Claude Code version changes how sessions or agent files work, or when the pilot shows that a fresh session cannot be
told apart reliably.

## Update 2026-11-18: how the session folder is built
Command: `bobby-session prepare` (README, "Session preparation").
- **The cut-off in practice.** A saved file is taken when the time in its line of the saved-files list lies
  before the cut-off; every file is re-checked against its fingerprint when it is read. A file our own jobs made
  has no such line: it is taken only when its own list of inputs says it was made before the cut-off and every
  file in that list was saved before it. The newest usable file is chosen by the date in its name, never by a
  date of the file system.
- **The list of inputs** (`inputs.jsonl`) numbers every source: the universe file, each new filing, each trial
  record behind a change, the price file the numbers come from. The session's first log record carries the
  fingerprint of this list (record 0004), so it can be shown later what a session could read.
- **What an agent can read about a company:** who it is, what is new, the new filings as plain text, the changes
  in its trial records, numbers from saved prices marked private, and our own last report. Nothing else: the
  saved-files lists, the price files and the universe file themselves are not in the folder.
- **What counts as new** is what no earlier session was shown: every earlier session's list of inputs is read,
  and a filing or a change in a trial record that is in one of them is not shown again. So an item that a job
  found late (a download or a comparison that ran after the session it belonged to) is still shown once. It must
  be saved before the cut-off and be no older than three days before the last session; older ones are counted
  and left out.
- **A change in a trial record is not taken on trust.** The page it names must be in the saved-files list, saved
  at the time the line says, before the cut-off; otherwise the line is left out and counted.
- **Filings a company makes as a holder.** A company's list of filings also holds what it files as an owner of
  another company's shares. Such a filing is marked "filed as a holder of another company", shows its parties,
  and does not by itself send the company to the screening.
- **Left out in one place:** companies in the universe through the XBI fund only (record 0009, open point 2).
  Their names are also taken out of every text that is copied into the folder (a filing of another company can
  name them) and replaced by "[a company that is not named]". The private list of those names only grows: a
  company once on it stays, and names added by hand are kept. A universe file that marks no such company at all
  gets a warning.
- **The folder is built under another name** and gets its own name in one step when it is complete, so a
  preparation that stops half-way leaves nothing that could be taken for a session folder.
- **Our own earlier report** on a company is copied in only when it is of an earlier session day; a link is not
  followed.
- **A move of the share "since the last session"** is measured against the newest price day that session could
  see, not against the calendar: the final copy of a day's prices arrives a day or two later.
- **Found on the way.** (1) The first big download of filings was saved in one go, so everything in it looked
  new; a filing counts as news only when it was also filed around the last session (three days of margin). (2)
  The price service marks the newest day "delayed" until the next morning's download, and the books use final
  copies only: on a morning session the numbers are from two trading days before, and a fill is booked one
  session later than the calendar alone would allow. No rule is broken by that; the pilot shows whether it
  matters. (3) The first run on real data: 215 companies, 637 new filings, 37 MB, about a minute (a quarterly
  report is several megabytes; turning them into plain text with a parser took most of the time, so that is
  done with patterns now). A normal day will have a few dozen filings. (4) Known and not solved here: a filing
  that two companies file together is saved once, under the first, so the second does not get it (stream 2).

**Review.** A reviewer agent (Opus) read the code and found no way for anything saved after the cut-off to get
into the folder, but said "fix first" for other things, all worked in above: the rule for a move of the share
compared against the wrong day, so it would never have fired in a morning session; trial changes found late
were dropped for good; filings made as a holder were shown as the company's own; the private list was rebuilt
from scratch each day; a half-built folder blocked the day for good; reports were copied without a check on
their day; a time without a zone crashed; a trial-change line was trusted as it stood; the list of tasks could
be changed unnoticed.

## Update 2026-11-18 (2): how the round is built
Commands: `/bobbyhedgefund-day` and `bobby-session` (README, "The daily round").
- **The command** is a skill that only typing starts (wider since 2026-12-24, see that update). Its first line runs `bobby-session start` and puts the
  output in front of the model; when that script refuses, Claude Code drops the whole command and the model
  sees nothing of it.
- **A fresh session** is one whose last noted beginning is "new" or "cleared" (noted by a check at the start of
  every session). A session that was resumed, shortened or copied, or of which nothing is noted, is refused.
- **Refusals and stop-file changes** are noted in the data folder at once and written to the log as the first
  records of the next round that starts.
- **The fill day in the pilot.** The time of the pilot's local commit stands in for the time GitHub received the
  publication; the next round reads it and writes it into its first record. A fill can never lie before its
  decision: should a clock ever put the receipt before the session's own start, the start counts.
- **The copy of the conversation** is made at the end of the round and once more, complete, at the start of the
  next one; the fingerprint of the complete copy goes into that round's first record.
- **Not built in this step:** the real round (it refuses: only the pilot runs), reading GitHub's receipt time,
  the weekly summary, the monthly letter and the monthly re-run of the universe. The weekly check on the
  screening has its agent file but no step yet. The model fallback of record 0009 (one new start on the next
  model down) has its check but no command that allows it yet: when a model cannot be used, that task has no
  answer, which for a portfolio manager means "no decision today".

**Review.** A reviewer agent (Opus) tried the code with made-up cases and said "fix first". Worked in, each
with a test:
- a round that was published but whose last step never ran (terminal closed, the marker run out) no longer
  stops the books of the next day: the next round reads the publication itself, and `bobby-session end` ends
  such a round also without its marker;
- the day's records are written once: a second `decide` after a failure halfway is refused, because a record
  in the log is final; and nothing is decided while a manager's answer may still come;
- a message sent to a running agent is now counted in the two forms Claude Code really stores it in (the test
  used a third form that does not occur);
- after the one restart no task is handed out twice: tasks of the session that broke off get the result "broke
  off", and a step that is asked again names the same tasks;
- a debate ends when one side gave no readable case;
- a start that stopped before the session folder was made is carried on with its first times and does not use
  up the restart; every refusal is noted, whatever caused it; the day's first record is written on a restart
  when the first start never wrote it;
- a second session cannot take a round over while the first one's records changed in the last two minutes;
- a finished copy of a conversation is never made again, and the session that broke off is copied too;
- the usage per role counts every agent run of the session, also late ones;
- the leading session no longer waits by itself: the collecting command waits, and stops at the step's time;
- the log now also holds what each of the three runs said about a company that got no order.

A second review (Opus) of these fixes found two of them incomplete; worked in, with tests:
- the deciding step no longer refuses after a failure halfway (that would have left the day without records for
  good): it carries on and writes only what is still missing, and a record refused for one fund does not stop
  the others;
- a start that stopped before its folder was made counts as a new start of the session that carries on; it keeps
  the first times only when it is retried within five minutes, so a day is not lost to a clock that ran on;
- a task whose agent is already running is not named again, an empty copy of a conversation is not kept as
  final, and the usage counts real agent starts only.
Left as it is (low): a leading session that has been silent for more than two minutes can be taken over by a new
start; the collecting command waits at most 90 seconds, so a working session is never that quiet.

## Update 2026-11-27: what the session folder holds, after the pilot week
Two gaps the agents named every day of the pilot ("lacked" in their answers, `rounds/<day>/usage.json`):

- **The universe list [1] and the linking table [3] were in the list of inputs but not in the folder.** The
  whole files may not go in: the universe list names the companies that may not be named and holds prices, and
  the XBI columns come from fund holdings. So each company's folder now holds its own lines: in `company.md` its
  line of the universe list without prices and without anything about the XBI fund (exchange, industry code,
  kind of filer, former names, shares outstanding with their date), in `trials.md` its sponsor names and trial
  numbers from the linking table, with links. The two lines of the list of inputs now give the file's `name` and
  say where the slices are (`in_folder`) instead of a `file` that was not there. `numbers.md` (private) adds a
  market value of today: the last close times the shares on the universe list.
- **Filings from earlier sessions could not be cited.** A source number holds for one session only; a report
  of an earlier day cited numbers that today belonged to other filings, and the filings behind it were in no
  list of today. Also, the quarterly reports of the first big download (fetched late) were never shown. Now a
  company that may be analysed today (news, a holding, or within reach of the order of deep analysis: a
  catalyst or the next ones in the rotation) gets its filings of the 90 days before the cut-off, and those of
  the day its last report was written, at most 30 (event and periodic reports before insider trades, newest
  first). They are in the list of inputs marked `earlier` and listed under their own heading in `company.md`;
  they are never news and never in the screening. The copy of the report gets a note above it: which day's
  numbers it uses, and today's number for each of its filings. Turned down: one number per filing for all
  sessions (a bigger change to the log and its checks) and earlier filings for every company with a report
  (in time that is every company, some 6,000 filings a day). Measured on the real data of 2026-11-27: 120
  earlier filings for 10 companies; the folder is built in about 20 seconds.

## Update 2026-12-23: the real round is built (not switched on)
Plan: docs/plans/PUBLISHING-FOR-REAL.md. The rules above did not change; this is how the code keeps them.
- **Start checks (point 1).** After the checks on the session itself, and only on `main` (checked first, unlike the
  order of point 1, so that nothing is touched on another branch): leftovers in `track-record/` are removed (a new
  or changed file there that is no copy of a prepared one is never undone: the start refuses and says so); publications GitHub has
  not received are sent; then the start refuses unless the folder is on `main`, without changes, and equal to `main`
  on GitHub. It never updates the code by itself: when GitHub is ahead it asks for `git pull`.
- **One case needs a person:** a publication that was never sent while `main` on GitHub got newer code. Sending
  would need a merge, which is no publication, so the start refuses and names the command (`git pull --rebase`).
- **Typing the command again on a day that is done** starts no second round, but does send a commit that was not
  received.
- **A crash between the commit and the last step** counts as a published round: no restart, no second round.
- **Which code decides the mode.** With the file `LIVE` in the data folder the command runs the real round, without it
  the pilot. A running round keeps the mode it began in. A try-out is always the pilot's.
- **The list of companies that may not be named** takes over every company of the pilot's list at each start. When
  the live list is gone the start refuses.
- **A real day that has decided is closed** for the `bobby-funds` commands: a line added later would be published
  later, and that would move the fill day of that day's orders.
- **The first real round prepares much more** than a pilot day (measured 2026-12-23: 299 new and 1,493 earlier
  filings, one to one and a half minutes). Claude Code's usual limit for a command is two minutes, so the project's
  settings allow five; the search for names and the unpacking of filings were made faster, with the same result.

## Update 2026-12-24: the owner may start a round through their master session
Why: the owner now starts and follows their sessions through one "master" session, and asked whether the daily round can
be started from there.

| Option | For | Against |
|---|---|---|
| Keep it as it was: only typing the command in the round's own session | Nothing changes | Not possible when the owner only reaches the master session; days are skipped for that alone |
| The master session runs the round itself | One session | Not a fresh session: it has read things of other days, which section 2 exists to prevent |
| **The master session opens a fresh background session with the command, because the owner asked** | The round's session is as fresh as any; every check of `start` holds unchanged | Whether the owner really asked rests on the master session |
| A timer | Runs without the owner | Option B of this record: still not |

**Decision.** The owner asking their master session for the round, that day and in their own words, counts as the owner
starting it. Nothing else does: not the master session's own idea, not another session or an agent, not a file or a to-do
item, not a timer. One request is that day's round, with a new try after a refused start and the one restart.
- **How:** `claude --bg` in the project folder, with
  `/bobbyhedgefund-day The owner asked through the master session on <date>: "<their words>"` (README, "Started through the master
  session").
- **A check, not only a sentence** (*asked-by-owner* in `bobby_hooks.py`). In a background session the command alone is
  refused before anything runs; it needs today's date and the owner's words behind it. A program without a person
  (`claude -p`, what a timer would use) is refused always, and so is a model that starts the skill by itself, for
  example because a text names the command. The skill's own text could not do this: its first line runs `start` before the model has
  read a word. The check cannot tell whether the words are true, and a program made to look like a person's session, or a
  prompt that repeats by itself in a session the owner opened, may pass: those rest on the rule alone. It stops slips, and what was
  passed on stays in the kept copy of the conversation. In a session the owner opened nothing
  changes.
- **The round's session stays where it is.** Claude Code tells a background session to work in a worktree of its own. A
  round may not: the real one needs the project folder on `main`. The skill says so and the check *no-edits* refuses it.
- **Hindsight:** no change. The start time, the data cut-off, one round a day and the fill day are the script's.

**Tried on 2026-12-24** (Claude Code 2.1.358), in a copy of the project with a data folder of its own; nothing of it is in
the pilot's log. Agents were the real ones; the funds were the Careful fund only.
- The command alone, in a background session: refused, nothing ran. With a `STOP` file: refused by the script, noted.
- With (made-up) words behind it: the session counted as fresh, all checks of `start` passed, and the whole round ran to
  its summary without a question or a person: 7 minutes, 17 agent runs, 8.9 million tokens (most read from the cache),
  at most 4% of a five-hour limit. One of nine analyst answers was not in its form, as on some pilot days.
- `claude -p` with the bare command got past the first version of the check; it is refused now.
- Not tried: a real round (publishing) from a background session. Its code is the same as in the rehearsal of
  2026-12-23, and the start checks refuse it outside `main`.

**What the documentation says and does not say** (read 2026-12-24). Background sessions use the subscription's limits "the
same as interactive sessions". No page says whether a session that another session opened, at a person's request, is
ordinary use or "automated access" in the sense of the consumer terms. We read it as ordinary use: a person asks each
time, for one session, and nothing repeats by itself. That is our reading, not Anthropic's word; if they say otherwise,
this update is undone and typing the command is again the only way.

## Update 2026-12-29: the round starts by itself on weekdays
Why: the owner, one day after the start: "can you automatically start a hedgefund session at the start of each weekday?
i think its weekday right so not saturday and sunday?" That is a standing request. It replaces the rule of 2026-12-24
that the owner asks each day, for the scheduled start only, and the words "no timer" and "no scheduled task" in this record.

**What starts it**

| Option | For | Against |
|---|---|---|
| **A systemd timer on the machine that has the data, which opens a background session with the command** | Runs without a login or a window; the same kind of session as on 28 and 29 December, with the same checks; the project's other jobs work this way | The machine must be on. No page of Anthropic names this exact set-up (below) |
| A scheduled task of the desktop app | Documented by name | Runs only while the app is open; needs a desktop |
| A scheduled task in the cloud | Documented by name; needs no machine | Starts from a copy of the repository: it cannot read the data folder, which may not be public (unchanged since 2026-11-17) |
| `claude -p` from a timer | The documented form for scripts | Ends with its answer; the round's session starts agents in the background and was never tried this way |
| The master session starts it each day | Nothing to build | Depends on one session being open and awake |

**May a subscription be used for this?** Option B of this record was turned down in November because the consumer terms bar
automated access "except … via an Anthropic API Key or where we otherwise explicitly permit it". Read again on 2026-12-29:
- the terms still say that;
- Anthropic now documents automatic use with a subscription in several places: scheduled tasks on one's own machine start a session by themselves;
  a one-year login "for CI pipelines, scripts" exists for subscribers; `claude agents --json` is meant, among other things, for "a scheduler"; the help
  centre says that `claude -p` keeps drawing on the subscription's limits.

We read that as permission for one person's own scheduled use with the unchanged program. **No page says it in so many words for a systemd
timer: that is our reading, not Anthropic's word.** If they say otherwise, the timer is switched off and the owner starts the round again.

**Which days.** The owner's guess is right, with one addition: Monday to Friday, **without the days the US market is closed**
(ten a year; the first is Friday 1 January 2027). Orders are filled at a US opening price and such a day has none; the
spec does not count it as a skipped day; the next round sees all the news of the days between.

**What time: 08:30 Amsterdam time.** The prices of the day before are downloaded at 07:30. A round takes about 12
minutes and at most 45, so its decisions are public hours before the opening they are filled at. Starting earlier would gain nothing; starting later
leaves less time to wait for a late nightly job.

**Decision.** `bobby-round run` (`session/scheduled.py`), started by `systemd/bobby-round.timer`.
- **It asks first whether today needs a round.** Not on a closed day, not when the day has one, not while one is running,
  not with a `STOP` file, not after the 26 weeks (last day 2027-06-27: then the owner decides).
- **It waits, until 13:00, for what mends itself:** a nightly job that is late, GitHub that does not answer, a
  GitHub login that is locked after a restart. After half an hour the owner hears what it waits for (on 2026-12-30
  a round started by hand was refused because the nightly archive had not run: such a job does not mend itself). It asks before the start, because a refused start is written to the public log. After 13:00 nothing starts: a round begun by then is public
  before 14:00, which gives that day's opening price also in the weeks in which the market opens at 14:30 here.
- **The machine was off at 08:30:** a second timer runs the program five minutes after every start of the machine. Before
  13:00 the round still runs; later, or when a round broke off, the owner is told and can ask for one. A day lost without anybody hearing it (off all day, a power cut during the round) is told on
  the next round day. It is never caught up.
- **It watches the round**, for at most 75 minutes. A refused start is tried once more after half an hour, as this record
  allows. A round that broke off is not started again by itself: the clock of the round runs on from its first start, so
  a restart soon has no time left to decide anything.
- **The owner hears what went wrong**, by a phone message "Bobby round" with the reason: no round before 13:00, refused twice,
  stopped halfway, hanging, or not received by GitHub. When the program itself fails, systemd sends a message. A round that
  went well sends none.
- **Only the timer's program can use this way in.** The check *asked-by-owner* accepts one fixed sentence, with today's date,
  on a weekday, in a background session, and only within ten minutes after `bobby-round` has put down a ticket in the data folder;
  the ticket lets one session in. And `bobby-round` starts a real round only when it runs as the timer's service, not from a command line.
  Everything else it refused, it still refuses. As before it stops slips, not a session that sets out to cheat.
- **Two starts at once.** `start` now holds a lock until the "round active" marker is written; until then (one to five
  minutes) a second start could not see the first. The timer's program leaves a round that somebody else started alone.
- **One machine.** The data folder names the machine that starts the rounds; a copy of it on another machine starts nothing there
  and says so, until somebody runs `bobby-round here --moved`. No machine can see whether the other one's timer is off: at a move
  that is a step for a person (README, "Moving to another machine"). Were both on, then from the second day the one that
  is behind is refused, because its folder is not equal to `main` on GitHub.
- **It never updates or repairs anything.** A project folder that is not equal to `main` on GitHub is a refused start, and a message.

**What this changes in "Consequences" above.** "Nothing runs when the owner does not start it" no longer holds: about five
rounds a week now run without anybody deciding so that day, about a fifth of the week's usage limit (pilot report). The cap of the spec (section 7)
stands. To stop: `systemctl --user disable --now bobby-round.timer bobby-round-boot.timer`; for one emergency: the `STOP` file.
**Hindsight:** no change, and one door less: the time of the round no longer depends on what somebody saw that morning.

**Tried on 2026-12-29** (Claude Code 2.1.358), in a copy of the project with a data folder of its own; nothing of it is in any
log that counts. A systemd service with the bare environment of the timer ran `bobby-round`; the round's session passed the check
with the timer's sentence, and a whole pilot round (Careful fund only) ran to its summary without a person: 9 minutes. Found by it: the list of
sessions, narrowed to one folder, was empty for a worktree, so the program would have reported a round that was running
well as stopped; it now looks in the whole list. That is why the round was watched to its end by the corrected program, started
separately. Not tried: a scheduled *real* round (publishing); its code is that of the rounds of 28 and 29 December.

**Review.** A reviewer agent (Opus) said "fix first"; worked in, with tests: a GitHub login that is locked after a restart was
noticed only when publishing; two starts within minutes of each other could disturb each other; a round GitHub did not get, and a day lost to a power cut,
could pass in silence; the program could be started from a command line; a second machine could be switched on without a word about the first. A second look at the fixes found three more, worked in:
a restart of the machine after 08:30 was not looked at any more that day, a try-out could have started a real round, and a lost day stayed
silent when the owner had been told something else that day.

## Sources
Read on 2026-11-17 unless noted.
- Claude Code documentation: [skills and typed commands](https://code.claude.com/docs/en/skills.md),
  [agent files](https://code.claude.com/docs/en/sub-agents.md), [hooks](https://code.claude.com/docs/en/hooks.md),
  [where sessions are stored](https://code.claude.com/docs/en/claude-directory.md),
  [status line](https://code.claude.com/docs/en/statusline.md),
  [scheduled tasks in the desktop app](https://code.claude.com/docs/en/desktop-scheduled-tasks.md),
  [running without a person](https://code.claude.com/docs/en/headless.md),
  [background sessions](https://code.claude.com/docs/en/agent-view.md) (2026-12-24)
- Read on 2026-12-29: [scheduling options](https://code.claude.com/docs/en/scheduled-tasks.md),
  [scheduled tasks in the desktop app](https://code.claude.com/docs/en/desktop-scheduled-tasks.md),
  [cloud scheduled tasks](https://code.claude.com/docs/en/routines.md),
  [login for scripts](https://code.claude.com/docs/en/authentication.md),
  [the session list for a scheduler](https://code.claude.com/docs/en/agent-view.md),
  [Agent SDK and `claude -p` with a Claude plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan),
  the consumer terms and the legal page again (below); [systemd timers](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
- Terms: [Anthropic consumer terms](https://www.anthropic.com/legal/consumer-terms),
  [Claude Code legal and compliance](https://code.claude.com/docs/en/legal-and-compliance.md)
- Filling at the next opening price: [Backtrader, "cheat-on-open"](https://www.backtrader.com/docu/cerebro/cheat-on-open/cheat-on-open/),
  [QuantConnect, market orders outside trading hours](https://www.quantconnect.com/docs/v2/writing-algorithms/trading-and-orders/order-types/market-orders)
- Fixing a prediction before the outcome exists: [OSF registrations](https://help.osf.io/article/330-welcome-to-registrations),
  [Center for Open Science on preregistration](https://www.cos.io/initiatives/prereg),
  [ForecastBench](https://arxiv.org/abs/2409.19839) (only questions without a known answer at the time of the forecast)
- Trading days and hours: [NYSE hours and calendars](https://www.nyse.com/markets/hours-calendars).
  Clock changes: [EU directive 2000/84/EC](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32000L0084); US and
  EU dates for 2027 checked against Python's time-zone data
- [exchange_calendars](https://pypi.org/project/exchange-calendars/) (Apache 2.0)
- Earlier research: `docs/research/notes/H-how-agents-run.md`; `docs/research/OPEN-SOURCE.md`, 3.5

Not verified: the Nasdaq holiday page did not load (the New York Stock Exchange list is used; the two exchanges are
believed to close on the same days). Whether `/clear` gives a session a new identity is checked in the pilot.
