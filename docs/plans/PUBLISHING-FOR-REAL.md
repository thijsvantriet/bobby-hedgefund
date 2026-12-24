# Plan: publishing for real (item (e), the last work before go-live)
Date: 2026-12-23. Status: **agreed; the owner followed all four recommendations on 2026-12-23** (section 4). **Section 2 is built (2026-12-23), not switched on;** section 3 is
still to do, with the owner.
Rules it follows: records 0003 (points 1, 2, 4) and 0004 (points 3, 4). This plan adds no new rule; it lists what
the code still lacks, in the order to build it.

## 1. What was checked first (2026-12-23)
| Question | Found |
|---|---|
| Is the rule on `main` still on? | Yes: no deleting, no rewriting |
| Can GitHub's receipt time be read? | Yes, also without logging in: the repository's activity list gives, per push, the time and the commit |
| Would the check on every commit and push let the log through? | **No.** It would stop all 11 of the pilot's log files and `forecasts.csv` for their file type, and 17 log lines because a fingerprint looks like a key |
| Is git kept from changing line endings in `track-record/`? | Yes (`.gitattributes`) |
| What does live mode start with? | An empty folder of its own: no reports, so **no covered company and nothing any fund may buy**. The list of companies that may not be named is made anew each round, and publishing already refuses without it |
| OpenTimestamps program | Version 0.8.0, October 2026, maintained; open source (LGPL), used as a separate tool |

## 2. What to build, in order
Everything is built and tested against a throwaway repository on this machine that plays GitHub. No test sends
anything out, and the `LIVE` file is not made.

1. **Start checks of a real round** (record 0003, point 1), instead of today's flat refusal: remove uncommitted
   leftovers in `track-record/`; send publication commits GitHub has not received; then refuse unless the folder
   is on `main`, clean, and equal to `main` on GitHub. No internet means no round.
2. **The live folder starts with the pilot's list of companies that may not be named.** That list only grows, so a
   company that has left the XBI fund stays on it; a list made anew would forget it. (Today both would be the same.)
3. **Publishing** (steps 7 and 8): the day's one commit in this repository, sent at once, never forced. If sending
   fails, the commit stays, the round ends normally and says so, and the next start sends it.
4. **GitHub's receipt time**: at the next start, find the push that brought the day's commit and write that time in
   the session's first record as source "github". Not found means the books wait; the laptop's clock never stands in.
   A push that brought several days counts for each of them.
5. **OpenTimestamps**: after the day's commit, a stamp of the newest fingerprint in a second commit; the completed
   proof is a new file in a later session. If the servers cannot be reached, the round goes on.
6. **The exception in the commit check**: only for the daily publication's own files (`track-record/log/**.jsonl`,
   `track-record/forecasts.csv`, the stamps), only for the file type and for bare fingerprints. The checks for
   e-mail addresses, keys with a known form, personal words and home paths stay on for them.
7. **The command** `/bobbyhedgefund-day` runs the real round when the `LIVE` file is there and the pilot when not, so
   the owner's one action stays the same.
8. **An amount must stand in a filing of the company the text is about.** Today a filing of any company analysed that
   day counts, within 5%; on a three-fund day so many amounts are known that about 65% of random amounts between
   $50 million and $10 billion would pass (review, 2026-12-23). A market value in unusual words ("the whole company
   is worth about ...") could then become public for good. Also: seal that wording.
9. **A rehearsal**: two days in a row with recorded answers against the stand-in for GitHub, including a failed
   push, a crash between commit and push, and a commit on `main` that is no publication.
10. **Review** by a second agent, then a pull request.

## 3. The day of the start
In this order, with the owner: the start date in the README at least a day before; the live folder filled (the list
of names, the pilot's 24 reports: `bobby-session fill-live`); the `LIVE` file; the funds started (`bobby-funds start
--live`); the first round. The project folder must be on `main` and up to date.

Exactly (worked out 2026-12-24; all in the project folder):

| When | Who | What |
|---|---|---|
| The day before, or earlier | Owner | Says the start date (done 2026-12-24: Monday 2026-12-28) |
| The same day | Claude | The start date in the README, merged into `main`, and the project folder brought up to date |
| The day itself, before the round | Claude, after the owner's yes to going live | `uv run bobby-session fill-live`; the file `LIVE` in the data folder; `uv run bobby-funds start --live --funds careful,bold,debate,rules,dice` |
| Right after, before 14:00 Amsterdam time | Owner | Starts the round: types the command, or asks the master session |

The three steps on the day belong together. With the `LIVE` file and no funds, a round would run and publish without a
decision; with the funds started, their first day is in the log for good. Without the `LIVE` file the same command
runs a **pilot** round, which does not count.

## 4. Decided by the owner (2026-12-23)
The owner followed every recommendation: **1 yes; 2 start with 24; 3 yes, narrow and with its own tests; 4 yes.**
The questions as they were asked:

1. **Do the pilot's 24 company reports count as the first covered companies?** All 24 can be bought today. Without them the first live days have
   nothing to buy. *Recommended: yes.* They are our own reports on public filings, and every company is analysed
   again in its turn. The pilot's trades and forecasts do not come along.
2. **Start with only 24 covered companies, or cover more first?** Each Dice fund holds 20 of the covered companies.
   With 24 to choose from, the 1,000 funds are nearly the same, so they say little about luck at first. Four new
   reports a day is the limit, so 60 companies would take about nine more rounds. *Recommended: start with 24.* The
   AI funds choose from the same short list, the Dice funds are drawn again every month from a longer one, and the
   letters say that the first months of that comparison are weak.
3. **The commit check is your own tool, shared by all your public projects** (outside this repository). May it get the
   narrow exception of step 6? *Recommended: yes, with its own tests.* The other way, skipping the check for the daily
   commit, would also skip it for addresses and keys.
4. **Start date.** The first Monday after the pull request is merged and one rehearsal went well?
