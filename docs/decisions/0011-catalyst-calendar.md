# 0011. Catalyst calendar: made by script from filings and the trial registry
Date: 2026-12-12
Status: accepted (owner, 2026-12-12, by merging PR #36)

## Context
The funds are organised around catalysts: an expected trial result or an FDA decision that can move a share price
a lot (`docs/SPEC.md`, sections 4 and 6, stream 5). Three things need such dates:
- the **Rules fund** (no AI) buys covered companies with a large final-phase trial or an FDA decision within six
  months (record 0010);
- the **round** gives a company with a catalyst within 60 days a deep analysis (`session/select.py`);
- the **analysts and managers** read a company's dates next to its filings.

No open catalyst calendar exists. The commercial ones (for example BiopharmCatalyst, the calendars of data vendors
and brokers) are closed and paid, and their terms forbid copying the data elsewhere. The owner chose free sources only.

The calendar must not depend on a model: the Rules fund is the "no AI" fund, so its inputs must be repeatable
without one. Every date must point to the filing or trial record it came from, and every change must be dated.
The look-ahead rule must also hold: a session may only use dates from files saved before its data cut-off.

The company news feeds (stream 6, the second half of this record's title in the spec) are not built yet; their
terms are read and recorded when that stream starts.

## Options considered
| | How it works | For | Against |
|---|---|---|---|
| **A. Script** (chosen) | Each night a script reads the company's stored 8-K, 10-Q and 10-K filings (press releases included) for sentences with an FDA decision date (PDUFA, "target action date") or with words about expected data and a period ("topline data in the second half of 2027"). It adds the main completion dates of the company's final-phase trials from the registry. | Repeatable, free, no model, every date has its source sentence; cheap to run (3 minutes the first night, under a second after that) | Reads words, not meaning: misses dates written in unusual ways and takes a few vague sentences; a company's own forecast date is often optimistic |
| B. A model reads the filings | An agent writes the dates while it reads | Understands odd wording | Not repeatable, uses the usage limit every night, and would make the Rules fund depend on AI |
| C. A commercial calendar | Buy or copy one | Checked by people | Paid, closed, and its terms forbid copying; against the owner's free-sources rule |

## Decision
Option A, as built in `filings/catalysts.py` and `filings/derive.py` (`bobby-filings derive`, run every night
straight after the trial job):

1. **From filings.**
   - Only the company's own filings count: 8-K, 10-Q and 10-K, with their amendments, and the press releases
     attached to them.
   - **FDA decision:** a sentence that names a PDUFA date or a target action date. The first date after those
     words is the decision date: not a press release's dateline before them, nor a submission date. When no
     date follows the words, the nearest one counts. The date must lie after the filing day. Sentences about the
     user-fee law itself are left out: a risk factor saying when the current PDUFA law expires is no decision.
   - **Readout guidance:** a sentence with words about data or results and a period. Only the period nearest to
     the data words is kept: "start the trial by year-end 2026, with topline data in late 2028" gives late 2028.
   - **How periods become days:** a period becomes its first and last day. A quarter, a half year, "mid-2027"
     (May to August), "early" or "late" (four months each) and a bare year all count.
   - **Left out:** sentences about cash runway, financial results or fiscal periods; decisions already taken;
     sentences about a law being reauthorised or expiring; dates already past when the filing was made; dates
     more than four years ahead.
   - **A newer filing replaces an older one:** for each company and each kind, only the newest filing that names
     such dates counts.
2. **From the registry.** Each linked trial in phase 3 (phase 2/3 included) gives one entry, its main completion
   date, if three things hold:
   - it is open or completed;
   - it has no posted results;
   - its date is not more than six months past.

   The entry records the number of patients. "Large" means at least 100 (record 0010).
3. **For the order of deep analysis** (a catalyst within 60 days moves a company up), a period counts at its
   last day, and only a quarter or shorter. "Data in 2027" would otherwise put the same companies first every day
   of the year. On the same day, the company whose report is oldest goes first. (The Rules fund has its own rule,
   in record 0010.)
4. **Files.** A dated private file `calendar/<date>_calendar.jsonl`, with its list of inputs: when it was made,
   and the fingerprint of every stored filing and trial page it was made from.
   - A new file is written only when something changed. All earlier files are kept, so every change has a date.
   - The session preparation and the Rules fund take the newest file made before their cut-off. Its inputs must
     all have been saved before that cut-off as well.
   - A filing that was already read is not read again: the filings in the archive never change. Its old lines
     are taken over only when the file was made by the same reading code: the version in the list of inputs is
     a fingerprint of that code, so a change to it makes the next night read everything again.
5. **What the agents see.** Each company folder gets `calendar.md`:
   - each date with its kind;
   - for a filing date: the sentence it came from, and the filing's number in the list of sources;
   - for a trial date: the number of the very copy of the trial record it was read from.

   The files say plainly that these are dates as the source gave them, not our forecasts.

The same nightly run makes the cash figures of stream 4 (`filings/quarterly.py`: cash, investments, cash used in
operations, the company's own sentences on how long its cash lasts and on "substantial doubt"). Record 0010 uses
those figures. They are read the same way: from the tagged figures (inline XBRL) of the stored 10-Q and 10-K,
without a model.

## Review (2026-12-12)
An Opus reviewer agent read the code before the merge. It found no way for later data to get in and no way to
overwrite a file. It did find two faults that would have reached the Rules fund: the user-fee law sentence, and
datelines read as decision dates. It also found that broad periods let the same companies take every deep
analysis. All three are fixed as described above, with tests.

## How good it is (measured 2026-12-12, on the archive of that day)
- **Coverage:**
  - Filings read: 843 for the calendar, 229 for the cash figures.
  - Current entries, after the review's fixes: 542 for 186 companies (291 from filings, 251 from the registry).
    67 companies have a date within 60 days that counts for the order of deep analysis.
  - Cash figures: 228 of 229 reports read. The one failure is an amendment without financial statements. For
    Rezolute the figures matched the company's own sentences, $107.8M at 2026-06-30 and $90.0M at 2026-09-30.
- **Precision:** of 20 entries from filings drawn at random and read by hand:
  - 17 were right.
  - 2 were partly right: the sentence named two dates, and only the later one was kept.
  - 1 was a vague sentence ("data events in 2026, 2027 and beyond").
- **Known limits:**
  - Dates in slide headers are missed.
  - A sentence about several trials keeps one period.
  - A company's own guidance is often optimistic, and the agents are told so.
  - Trials run by a partner under the partner's name are missing, as in the linking table (record 0006).
  - A newer filing replaces all of a company's dates of the same kind. A company with two drugs under FDA review
    whose newest 8-K names only one date loses the other from the calendar until a report names both again
    (10-Qs and 10-Ks usually do).

## Consequences
- The Rules fund and the choice of deep analyses rest on the same calendar the agents read, and anyone with the
  archive can rebuild it.
- With about 67 companies that have a catalyst within 60 days and four deep analyses a day, the rotation
  (companies without a near date) is reached less often. That is the spec's order: near catalysts first. Among
  them, the oldest report goes first, so they take turns.
- A wrong date can make the Rules fund buy too early. It sells at the next monthly draw if the date has passed or
  moved.
- The calendar stays private: it is made from filings (public), but it is our own derived file, and nothing in it
  needs to be published. The public log names only the file the Rules fund used.
- The vague-sentence filter and the period rules can change. Any change to the reading code changes the version
  (a fingerprint of that code), so no line of an older reading is kept, and the next file says which version made
  it.

## Later, maybe
Keep every period of a sentence that has data words right before it, instead of only the nearest; dates from
company news feeds (stream 6); a check of the calendar against the results that were in fact announced, once the
funds have run a few months.

## Sources
- FDA, PDUFA dates and goal dates: https://www.fda.gov/industry/prescription-drug-user-fee-amendments
- SEC, inline XBRL (the tagged figures in 10-Q and 10-K): https://www.sec.gov/data-research/structured-data/inline-xbrl
- ClinicalTrials.gov data element definitions (primary completion date, enrollment, phase):
  https://clinicaltrials.gov/policy/protocol-definitions
- Record 0008 (SEC access), record 0001 (archive, trial records), record 0006 (linking table).
