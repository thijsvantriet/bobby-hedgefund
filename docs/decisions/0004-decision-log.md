# 0004. Decision log: format, fingerprint chain, publication and proof of time
Date: 2026-11-17
Status: accepted (owner, 2026-11-17: read the main points and said "merge")

## Context
The project's central promise is that every decision of every fund is public before the market can act on it and
is never edited afterwards (`CLAUDE.md`; `docs/SPEC.md`, sections 2 and 5). The log is where that promise is kept
or broken. Its format cannot be changed later without breaking the chain of fingerprints, so it is fixed before any
agent code is written.

The spec chose: one JSON Lines file per session day in `track-record/log/`; lines are only ever added; every record
carries the fingerprint (SHA-256) of the record before it, also across files; a small `HEAD` file guards the newest
end; one commit per day pushed straight to the main branch by a script; the main branch refuses rewrites; an
independent public timestamp is to be weighed. Left to this record: exactly what is fingerprinted, what GitHub can
really enforce, how the time of publication is proven, and how the log deals with things that may not be public
(prices, record 0007; text removed by the leak check).

The hard part, from the literature: **a chain of fingerprints proves nothing against its own author.** Whoever writes
the log can change an old record and recompute every fingerprint after it, and the `HEAD` file too. The chain only
becomes evidence when its newest fingerprint is handed, every day, to parties the author does not control.

## Options considered

**What is fingerprinted**

| Option | For | Against |
|---|---|---|
| **The exact bytes of the line as written** | Simple; nothing to interpret; the same as the archive (`docs/decisions/0001`) | Anything that rewrites the bytes breaks the check, for example a program that converts line endings |
| A standard "canonical" form of the JSON (RFC 8785) | Survives re-formatting | Only needed when others rewrite the data, and nobody does; an extra library; does not settle how accented letters are written |
| One fingerprint per day file | Even simpler | Shows that a file changed, not which record |

**An independent timestamp for the daily fingerprint**

| Option | What it proves | What is sent out | Depends on | Checking it years later |
|---|---|---|---|---|
| None: GitHub's own record of when it received the push, plus GH Archive (a public copy of GitHub's event stream, run by a volunteer) | The time to the second, as long as GitHub and that archive are believed | Nothing extra | GitHub; one archive | Through GitHub's service or the archive's files |
| **OpenTimestamps** (open source) | That the fingerprint existed before a certain block of the Bitcoin chain: within hours, not to the minute | Only a scrambled fingerprint | Nobody, once the proof is complete and stored | With free software, by anyone |
| Sigstore Rekor (open source, a public log) | The time of entry in that log | Fingerprint and a signature; **the usual way of signing publishes the signer's e-mail address for good** | The Sigstore project | With its tools |
| A timestamp service after the internet standard RFC 3161 (for example FreeTSA) | A signed time to the second | The fingerprint | One operator, trusted and alive | With standard tools and the saved certificates |

**Protection of the main branch on GitHub** (personal public repository, free plan)

| Option | For | Against |
|---|---|---|
| **A ruleset on `main`: no rewriting, no deleting, nobody exempt** | Available on this plan. Anyone can see that the ruleset exists and when it was last changed | The owner can switch it off; outsiders see that it changed, not what |
| The older "branch protection" setting | Does the same | Outsiders cannot see the setting at all |
| Also force every change through a pull request | Closes direct pushes | The daily publication must be a direct push; an exemption for it would exempt everything pushed with the owner's login |

## Decision

### 1. Records and fingerprints
- **JSON Lines**, one record per line, UTF-8, lines ending in a single line-feed. The layout of the spec:
  `track-record/log/<year>/<month>/<date>.jsonl`.
- **The fingerprint of a record is the SHA-256 of: the fingerprint of the previous record (as text), a line-feed
  (the character that ends a line), and the exact bytes of the line without its own final line-feed.** The first
  record uses a fixed, published starting value. The chain runs on across day files.
- Every record carries: the format version, its running number, its kind, the time, the fingerprint of the record
  before it.
- To keep the bytes stable on every computer: one fixed way of writing JSON; letters outside the basic English
  set written as codes; amounts as whole cents and percentages as text (never numbers with a floating decimal
  point, which different programs print differently); and a setting in the repository (`.gitattributes`) that stops
  git from converting line endings in `track-record/`.
- **`track-record/HEAD`** holds the newest fingerprint and the number of records. It catches a log that lost its
  last lines by accident.
- Nothing is edited: an outcome, a second thought or a found mistake is a new record that points to the old one
  (spec, section 5). A new format version applies from its first record on; old records are never rewritten.

### 2. Sealed fields: things that may not be public
Some content may not be published:
- **everything on the list in record 0007, point 6** (content that comes from prices). That list is not repeated
  here, so that there is only one;
- text that the leak check removes: a key, an address, a quote that is too long.

How it works:
- The **public record** holds, in place of that content, the word "sealed" or "[removed]" and **the fingerprint of
  the content** (mixed with a random value, so that a price cannot be guessed from it).
- The **content itself** and the random value are written to a private file with the same record number, in
  `~/bobby-hedgefund-data/log-private/`. One exception: a key or an address that the leak check removes is not kept
  anywhere.
- The public line is written **once** and never changed. If content may be shown later (for example after a yes
  from the price service), a new record reveals it, and anyone can check it against the fingerprint published at
  the time. Without such permission nothing is revealed.
- The fields that say what was decided (fund, company, action, size in percent, and the rule by which it will be
  filled) are never sealed and never touched by the leak check. A decision states the fill **rule**; the fill
  **day** is only known later and is stated in the fill record.
- **Written text is checked by a script before the line is written.** The thesis has a part "the numbers" that
  scripts fill in; its entries that come from prices are sealed automatically. In the free text the agents are
  told to use no prices, market values or per-share figures, and the script removes and seals any amount of money
  it cannot trace to a filing. In doubt it seals. The same check runs on the day page and the letters.
- Private files that contain prices fall under the deletion rule of record 0007. After such a deletion `verify`
  reports those fingerprints as "content deleted under record 0007", not as damage.

### 3. Publication
- A script makes **one commit per session for the day's decisions**: the day's lines, the day page, new lines in
  `forecasts.csv` and `HEAD`, pushed straight to `main` (spec, section 5). This is the commit whose receipt time
  counts. The day's files are prepared in the data folder and placed in `track-record/` only at this moment.
- `forecasts.csv` only grows as well: the outcome of a forecast is a new line that points to the forecast, not a
  change of the old line. `values.csv` is kept privately and is not part of the public track record (record 0007, open
  point 1: answered no).
- After the day's commit, the same script may make further commits that only **add new files** in `track-record/`:
  the timestamp proof (point 4), the weekly summary, the monthly letter, and a new universe list (under the
  condition of the next point). They never touch the log.
- **Nothing that names a company is published** (a decision, a draw of the Dice funds, the universe list, a record
  of the pilot) **before the point on the XBI fund in record 0006 is closed**: the owner chose its option a on
  2026-11-17, and the first universe run must show that no named company points to the XBI fund. Until then the
  pilot's log stays in the data folder.
- A commit that GitHub did not receive is sent again at the start of the next session, before anything else
  (record 0003). The fill day follows from when GitHub received it: the first US trading day whose opening is at least 30 minutes after GitHub received the publication.
- The script refuses to commit anything outside `track-record/`, and refuses when an existing line would change.
  **GitHub cannot enforce the folder limit on this plan; the script and `bobby-log verify` do.**
- The script runs from the published main branch only (record 0003).
- Code and documents keep the route of a branch and a pull request. That is a working rule, not a lock.
- **Ruleset on `main`** (a set of rules that GitHub enforces on a branch): rewriting history (a "forced push") and
  deleting the branch are blocked, with nobody exempt. Switched on before the pilot.

### 4. Proof of time
Three layers, from precise to independent:
1. **GitHub's receipt time.** GitHub keeps, per push, the time it received it and the commit it contained; anyone
   can read this for a public repository. The script reads it at the next session and writes it into that
   session's first record (spec, section 2, point 4). The date inside a commit is not used: the sender sets it.
2. **GH Archive** records the same push independently of the owner. Nothing to build; it is named in the README
   as a way to check.
3. **OpenTimestamps on the daily `HEAD` fingerprint.** After publishing, the script asks for a timestamp of the
   new fingerprint and stores the small proof file in `track-record/timestamps/`, in a second commit right after
   the day's commit. The proof is completed some hours later, when it is anchored in the public Bitcoin record; the
   next session stores the completed version (a new file; the first one stays). Only a fingerprint
   leaves the machine. If the timestamp service cannot be reached, the day's publication still counts and the next
   session tries again.

Sigstore Rekor is **not** used: it would publish an e-mail address. A second timestamp from an RFC 3161 service is
left for later.

### 5. `bobby-log verify`
Re-reads every line, recomputes the chain, compares it with `HEAD`, checks the stored timestamps, and, on the
owner's machine, checks every sealed fingerprint against the private file. It runs at the start of every session;
anyone can run the public part on a copy of the repository.

## What this proves, and what not
- **Proven to anyone:** the log as it stands is one unbroken chain; each day's state existed no later than its
  Bitcoin-anchored timestamp (precise to a few hours).
- **Recorded by GitHub, and readable by anyone today:** the second at which GitHub received each day's commit. How
  long GitHub keeps this is not documented, which is why the other two layers exist.
- **Proven for sealed content:** that it was fixed at the time, once it is revealed. Until then it is not checkable
  by outsiders.
- **Not proven by the chain alone:** that the author never replaced the whole log. That rests on the outside
  records: a rewritten history shows up as a forced push in GitHub's public record, as a changed ruleset, and as a
  mismatch with every timestamp and every copy made earlier.
- **Not closed:** the owner can switch the ruleset off, and deleting and recreating the repository would erase
  GitHub's own record (the timestamps and GH Archive would still contradict a new history). The project's answer is
  that such a step is visible, and that it ends the experiment (spec, section 9).

## Differs from the spec
1. Section 2, point 7, "the main branch is set to refuse rewrites": true, but the owner can switch it off. The
   protection is that this is visible and contradicted by outside records, not that it is impossible.
2. Section 5, the script "refuses to change anything outside `track-record/`": only the script enforces this.
3. Section 5, "`HEAD` guards the newest end": against accidents and outsiders. Against the author the guard is the
   daily timestamp.
4. Section 1, steps 6 and 7: the leak check on the log's text runs **before** the public line is written, not
   after, so that a line never has to be changed. The decision fields are fixed first and are not touched by it.
   The page for the day is still checked afterwards.
5. Section 5: fill prices, share counts and the other content on the list of record 0007 are sealed, not shown.
6. Section 5, "one commit": the day's decisions are one commit; proofs, summaries and letters follow in commits of
   their own.
7. Section 5, `forecasts.csv` "and the outcome once known": the outcome is added as a new line, never filled in on
   the old one. `values.csv` is not part of the daily commit until record 0007 allows it, and then holds our own
   funds only.

## Consequences
- A stranger can check the whole public log with one command and no account.
- Publishing depends on GitHub; the independent timestamp depends on volunteers' servers at the moment of
  stamping, and on nobody afterwards.
- The OpenTimestamps program is open source under the LGPL, a licence that asks for sharing changes to the program
  itself. It is used as a separate tool, not built into our code, so it does not change our MIT licence
  (`docs/decisions/0002`).
- The rule against numbers from prices in written text limits what a thesis may say; the agents' instructions
  (record 0009) must be written for it.
- Two files per day instead of one where something is sealed; `verify` needs the private files to check everything.
- Because whole numbers and text are used for amounts, every script that reads the log must convert them the same
  way; this gets a test.
- How long GitHub keeps its record of pushes is not documented. That is why the receipt time is copied into the
  log the next day and why the independent timestamp exists.
- The first sessions of the pilot test all of this on a separate pilot log (spec, section 7).

## Revisit
Revisit: by 2027-02, or before the owner's go for the start of the funds: check that the ruleset is on with nobody
exempt, that GitHub's record of pushes can still be read without an account, and that a stored timestamp can be
verified from a fresh copy of the repository.

## Update 2026-11-18: how it is built
Commands: `bobby-log verify | show | head`, `bobby-publish plan | day` (README, "Decision log").
- **Where.** The public files are written in the data folder first (`staging/`), as exactly the tree that goes to
  `track-record/`; the private half is `log-private/`, one file per record that has sealed content.
- **The starting value** of the chain is the SHA-256 of the text `bobby-hedgefund decision log, format 1, live`.
  The pilot's log starts from the same text ending in `pilot`, and every record carries its mode, so a pilot
  record can never be placed in the real log.
- **A sealed field**: the SHA-256 of the random value (64 characters), a line-feed and the content in the log's
  fixed form; one random value per field. The private file is safely on disk before the public line is written.
  A private file left by a crash before its line was written is set aside under another name, not used again.
- **A written line is final.** After a crash the next writer adds lines. `HEAD` can then be one record behind,
  which `verify` reports as harmless and the next writer repairs (a missing `HEAD` counts as that only while the
  log has a single record); anything else (`HEAD` ahead, further behind, missing, or not matching) is reported as
  damage and stops writing. Writing a record either fails before the public line exists, or succeeds: once the
  line is on disk nothing can make the writer report a failure, so trying again can never write a decision twice.
  The first line of a new day is written under another name and gets its real name in one step.
- **Pointers are checked when a record is written**, and again by `verify`: an outcome must point to a forecast,
  a fill or a closed order to a decision, a draw to the starting number. A wrong pointer could never be put
  right afterwards.
- **Record kinds**, each with a checked form (`src/bobby_hedgefund/log/records.py`): start of the funds, session
  start, forecast, decision, no decision, refused order, reduced order, fill, closed order (lapsed, replaced,
  cancelled by the brake, too small), outcome, correction, restart, stop file, refused start, company event, the
  Dice starting number, a Dice draw, a Rules draw. A "reveal" record (point 2) is not built: after the price
  service's answer (record 0007) nothing may be revealed.
- **Checks on written text**, done by the writer itself for every record, so that no script can forget them,
  with the limits of record 0009, point 5: a long quote, a key, an e-mail address, a path of the home folder and
  the name of a company from the private list of record 0006 become "[removed]"; a sentence about a price, an
  index fund or something worked out from a price, and an amount of money that no filing among the session's
  inputs states (within 5%, so that a rounded figure counts), become "[sealed]". Keys and addresses are kept
  nowhere. Where such content sits in a field that is not free text it cannot be cut out, and the record is
  refused. A number in a thesis says where it comes from, and one that comes from prices is refused unless it is
  sealed. A link must be a plain https link without a question mark. The patterns can miss an unusual wording.
- **Publishing** refuses: anything outside `track-record/`, a changed or shortened published file, a link, a
  repository with uncommitted changes or on another branch, a prepared log that fails its own check, and any new
  content that names a company from the private list of record 0006 (reported by its number in that list, never
  by name). After a refusal `track-record/` is as it was.
- **Not switched on yet:** sending to GitHub and the real log (both need a file `LIVE` in the data folder, the
  owner's go), reading GitHub's receipt time, the OpenTimestamps step and the ruleset on `main`. In the pilot the
  time of the local commit stands in for the receipt time, and each record says it is a pilot record.
- **Known snag before the first real publication:** the check the owner's machine runs on every commit treats
  `.jsonl` and `.csv` files as data files; it needs an exception for `track-record/`.
- The deletion command for prices (record 0007, point 4) now also removes the private half of the log, the fund
  books, the session folders, the reports and the saved conversations, and leaves a marker for `verify`. The
  marker names the newest record at that moment: private content that goes missing later is damage again.

**Review.** A reviewer agent (Opus) read the code before the pull request and said "fix first". Worked in: a
failed write of `HEAD` after the line could make a caller write a decision twice; a failed first write of a day
left an empty file that blocked the log; pointers were not checked; the check for company names missed the short
forms people use ("X" for "X Therapeutics, Inc.") and took common abbreviations for tickers; the text check
missed wordings such as "shares have run 60%", "3x upside", "the market is pricing in" and index funds, split
sentences at "approx.", and was not called by the writer itself; publishing for real could have sent an
unrelated commit on `main` along; messages could show a value or a path of the home folder.

## Update 2026-11-21: the ruleset on `main` is on
Switched on with the owner's yes, before the pilot (point 3; the item "the ruleset on `main`" in "Not switched on
yet" above is done).
- **The ruleset** "main: no rewriting, no deleting" (GitHub id 27809729): branch `refs/heads/main`, enforcement
  active, two rules, `deletion` and `non_fast_forward` (a forced push), **nobody exempt** (no bypass list; GitHub
  reports `current_user_can_bypass: never` for the owner). No rule asks for a pull request, so the daily
  publication can still push straight to `main`; a pull-request merge only moves `main` forward and is allowed too.
- **Made with** `gh api -X POST repos/<owner>/bobby-hedgefund/rulesets` and a JSON body holding exactly the values
  above. Checked with `gh api repos/<owner>/bobby-hedgefund/rules/branches/main`, which lists both rules for `main`.
- **Tested without touching `main`:** a temporary ruleset with the same two rules on a throwaway branch. A real
  forced push to it and a real deletion were both refused by GitHub ("GH013 ... Cannot force-push to this branch",
  "Cannot delete this branch"). The test ruleset and the branch were then removed. A `git push --dry-run` cannot
  serve as the test: it sends nothing to GitHub, so GitHub's rules are never asked.
- What stays true (see "What this proves, and what not"): the owner can switch the ruleset off; anyone can see when it
  last changed.

## Update 2026-12-23: why the day page sealed so much (pilot report, proposal 5)
The log itself had sealed 12 amounts in the whole pilot; the day pages of the three-fund days had 41, 17 and 30
sealed pieces. The rules for what is public did not change. Three mistakes did it:
- **The page's second check did not know the filings.** It was made without the list of analysed companies, so no
  amount could be matched and every one was sealed again. It now gets the same list as the check on the log.
- **The page sealed its own words.** "Filled at the opening price of" (every booked order, and the live fill rule
  under every decision) reads as a price; and a probability in the same sentence as "sells new shares" reads as
  the move of a share. The check stays as strict; the page now words the fill differently and puts every
  probability and size on its own line. The log keeps the exact sentence of the fill rule.
- **"424B"**, the SEC's name for a prospectus, was read as 424 billion.

- **A date on the line** ("by 2027-06-01") made "new shares equal to 4%" read as a move of -06 (found by the review).

Accepted: a pilot forecast stored with "[sealed]" for "424B" no longer counts as the same when it is repeated word
for word. The real log starts empty, so it is not affected.

Measured by making the pilot's pages again (nothing on disk was changed): 41, 17 and 30 became 5, 1 and 0. No
amount that became visible lies within 2% of the market value of an analysed company. A test makes a page with
the lines a decision, a limit, a forecast and a fill give, and fails when the page seals what the log let through.

## Update 2026-12-23 (2): publishing for real is built (not switched on)
Plan: docs/plans/PUBLISHING-FOR-REAL.md. Nothing was published; the file `LIVE` does not exist.
- **A day is published by the commit that holds the last line of its log file.** While a line of that day is not
  committed, the day does not count as published.
- **GitHub's receipt time** is read from the repository's public activity list, without logging in: the entry whose
  "after" holds the commit and whose "before" does not. One push with several days gives its time to each. Days
  whose time comes late go into the next session's first record (`earlier_publications`). In doubt there is no time
  and the books wait. Only the newest 100 entries are read; with about two pushes a day that is over a month.
- **Proof of time:** `timestamps/<year>/<month>/<date>.head` (a copy of `HEAD`), `.head.ots` (the first proof) and
  `.complete.ots` (added by a later session), in a second commit titled "..., proof of time". `bobby-log verify`
  checks that each belongs to this log; whether Bitcoin holds it is for `ots verify`. The program
  (opentimestamps-client, LGPL) is in the locked environment and runs as a separate program.
- **The check on every commit and push** (the owner's own tool, outside this repository) lets the log's day files and
  `forecasts.csv` through for their file type, and in the log a bare fingerprint: a whole value of 40 or 64
  characters. Everything else stays on, and is stricter there: elsewhere the word "sha256" on a line excuses a long
  token, in the log it does not. Tried on the pilot's files: 29 findings before, none now. **To watch:** the tool
  also stops files over 1 MB; `forecasts.csv` may come near that after about half a year (settled 2026-12-30, see the
  update of that day).
- **The log's writer asks that check first** (`log/outside.py`). A written line is final, so one false alarm of the
  check would stop that day's publication and every later one (found by the review: "Insulin secretion:
  24-week-data" reads like a secret). A sentence the check would refuse becomes "[removed]" before the line is
  written. When the check cannot run, no round starts.
- **An amount of money must stand in a filing of the company the text is about** (was: of any company analysed that
  day). The value of a whole company in other words ("the whole company is worth about ...") is sealed whatever a
  filing says, and so is an amount in words. On the pilot's log this seals 8 more pieces, next to 89 amounts that
  were let through, and refuses no forecast. The patterns can still miss an unusual wording.
- **Terms read (2026-12-23).** GitHub's terms, section H, allow use of its API and forbid excessive requests and
  spam; we ask one to four times per round. Neither the terms nor the page on the activity list say how long it is kept,
  or promise that it can be read without logging in (it can, today). The OpenTimestamps servers are "free to use"
  and need no registration; no other conditions are stated.

**Review.** A reviewer agent (Opus) found no way to a fill day that is too early, and said "fix first" for: the false
alarm above; an owner's file in `track-record/` that could be deleted; two refusals about the list of names that
pointed at each other; eight more wordings for the value of a company; dates that made a merger event look like a
price. A second look at the fixes found that the pilot's older name of a company replaced a newer one on the live
list (every name and ticker a company had is now kept), and that the value check did not know a company by its own
name ("... is worth $2 billion"). All worked in, each with a test. Left open: the 1 MB limit above; the round warns from 800 KB on (settled 2026-12-30: see the update of that day).

## Sources
Read on 2026-11-17.
- Crosby and Wallach, [Efficient Data Structures for Tamper-Evident Logging](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf) (USENIX Security 2009): "Tamper-evidence requires auditing"
- Russ Cox, [Transparent Logs for Skeptical Clients](https://research.swtch.com/tlog)
- [RFC 6962, Certificate Transparency](https://www.rfc-editor.org/rfc/rfc6962); [RFC 8785, JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785)
- Git: [line-ending conversion](https://git-scm.com/docs/gitattributes); [commit dates are set by the sender](https://git-scm.com/docs/git-commit-tree)
- GitHub documentation: [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets),
  [repository activity](https://docs.github.com/en/rest/repos/repos#list-repository-activities),
  [events](https://docs.github.com/en/rest/activity/events)
- [GH Archive](https://www.gharchive.org/)
- Read 2026-12-23: [GitHub terms, section H](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service)
- [OpenTimestamps](https://opentimestamps.org), [client](https://github.com/opentimestamps/opentimestamps-client) (LGPL 3.0)
- [FreeTSA](https://freetsa.org/index_en.php); Sigstore's signing service [Fulcio](https://docs.sigstore.dev/certificate_authority/overview/) (records the signer's identity)
- The same chain already built for the archive: `docs/decisions/0001-day-1-archive-storage-and-backup.md`

Not verified: how long GitHub keeps its record of pushes and whether it stays readable without an account; who
runs the OpenTimestamps servers; how precise a Bitcoin block's time is (believed: within about two hours).

## Update 2026-12-30: the forecasts file may pass 1 MB
`forecasts.csv` only grows: a line per forecast and per outcome. After three real rounds it held 37 KB, about 12 KB a round, so it
would pass the check's limit of 1 MB after roughly 80 to 150 rounds, around the end of the 26 weeks, and from then on every day's publication
would be refused.

| Option | For | Against |
|---|---|---|
| **The check lets this one file grow, to a limit of its own (10 MB)** | Nothing changes in the published record; anyone's copy of the file stays one file | One more exception in a check that is meant to be strict |
| A new file per year or month | No exception needed | Changes a published format; every reader and `bobby-log verify` must follow |
| Skip the check for the daily commit | Simple | Also skips the checks for keys, addresses and personal words |

**Decision (owner, 2026-12-30: yes, for that file only).** The check on every commit and push lets exactly
`track-record/forecasts.csv` pass 1 MB, up to 10 MB. Every other file keeps the 1 MB limit, and every line of the forecasts file
is still read by all other rules. The round's summary warns from 8 MB on. At the rate above 10 MB is years away; should the
experiment run that long, splitting the file is the next step. GitHub itself warns from 50 MB.

