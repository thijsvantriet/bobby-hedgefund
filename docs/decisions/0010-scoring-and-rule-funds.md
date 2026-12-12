# 0010. Scoring, the exact rules of the Rules and Dice funds, and the registry-edit measure
Date: 2026-12-12
Status: accepted (owner, 2026-12-12, by merging PR #36)

## Context
The spec fixes what counts as the result before the funds start (`docs/SPEC.md`, section 4, "What counts as the
result"), and leaves four things to this record:
1. the exact formulas: how a forecast is scored, how the funds are compared, and when "fund X did better than
   fund Y" may be said;
2. the exact rules of the two funds without AI, Rules and Dice;
3. the measure of the one side-hypothesis: do edits to a trial's registry record come before price moves?
4. where the base rates come from while the historical study (docs/study/RULES.md) has not delivered them.

All four must be fixed before the start, because changing them after the results are known would let us pick the
measure that flatters a fund. Constraints:
- six months is short, so no claim may rest on a few events;
- nothing computed from prices may be published (record 0007), so fund results and the side-hypothesis stay private;
- the Rules fund may not depend on a model;
- every number is worked out by a script from the log and the stored files.

What the research found (2026-12-12, sources below): the Brier score and the Brier skill score against a base
rate are the standard; a paired resampling test on per-event score differences is the recommended way to tell
whether one forecaster beats a reference; no source gives a minimum number of events. Random portfolios drawn
from the same list, under the same rules and costs, are an established "no skill" yardstick for a fund, and the
share of them that did as well is read as a one-sided p-value; no source sets a fixed threshold. No study of share
prices after edits of registry records was found, so the side-hypothesis measure below is our own design, built
from the standard short-window event study.

## Options considered
| Question | Options | Chosen |
|---|---|---|
| Reference for forecast scores | (a) the historical base rate per kind of event; (b) the observed frequency of our own resolved forecasts ("sample climatology"); (c) the base rate the agent named itself | All three, side by side: (a) is what the spec asks; (b) is the hardest test but is known only afterwards; (c) shows whether the agents' own adjustments helped |
| "Better than the base rate" | (a) a lower average Brier score; (b) a paired bootstrap interval of the difference that lies wholly below 0 | (b), from 30 resolved events on; below that, numbers are shown but no claim is made |
| Fund against luck | (a) above the median of the Dice funds; (b) in the top 5%; (c) a threshold corrected for four funds tested at once | (c): "better than luck" only in the top 1.25%; the place itself is always shown |
| Rules fund: positions that stay at a draw | (a) brought back to 5% (record 0005); (b) left as they are | (b): a resize in the public log gives the share's return away (record 0007) |
| Side-hypothesis | (a) a fixed window after each edit against all other days; (b) against record updates without such an edit | (b), the spec's "against unedited trials" |

## Decision

### 1. Scoring the forecasts
- **Score of one forecast:** the Brier score `(p - o)^2`, with `p` the stated probability and `o` 1 when the event
  happened by the date and 0 when not. 0 is perfect; always saying 50% scores 0.25. A forecast declared void is
  not scored. (Already built: `log/forecasts.py`.)
- **One event counts once.** Several forecasts of one role on the same event (the three manager runs, or the
  same event on later days) are scored each, but in every average and test the event counts once, with the mean
  of their scores. Otherwise a much-discussed event would weigh more than a quiet one.
- **Groups:** per role, per fund (its managers' forecasts), per kind of event and all together.
- **References**, each scored on the same events:
  1. the **historical base rate** of the kind of event. Until the study gives its own: for a final-phase
     trial result, 57.8% (BIO/Informa/QLS 2021, phase III to filing; used as a stand-in, as it counts filings, not
     main goals met); for an FDA decision, 64% (FDA 2026, median approval at the first review). For other kinds
     there is no published rate, and only references 2 and 3 are used;
  2. the **observed frequency** of our own resolved events of that kind (worked out afterwards: a hindsight
     reference, the hardest to beat);
  3. the **base rate the agent named** in the forecast, where it named one.
- **Skill score:** `1 - Brier(forecasts) / Brier(reference)`; above 0 means better than the reference.
- **"Better than the base rate"** is said only when the group has at least 30 resolved events and the 95%
  interval of the mean of `Brier(forecast) - Brier(reference)` per event lies wholly below 0. The interval comes
  from a paired bootstrap with 10,000 draws and a fixed, logged starting number. With fewer than 30 events the
  scores are shown with the words "too few to say". The spec's aim of 100 or more scored forecasts stays.

### 2. Comparing the funds
- **Return after costs:** the fund's value at the last close divided by its starting $1,000,000, minus 1. The
  funds receive no money in or out, so no correction is needed. Also before costs (costs added back).
- **Return of the invested part:** each day, the change in value of the positions held at the previous close
  and those bought that day (from the fill price, after costs), divided by what they were worth or cost; days
  chained. This ranks a fund by what it picked, not by how much cash it held.
- **Place among the Dice funds:** the share of the 1,000 Dice funds whose return after costs was as good or
  better: `(n + 1) / 1,001`. Shown for every fund, for both returns.
- **"Better than luck"** only when that share is 1.25% or less: 5% divided by the four funds that are tested
  (Careful, Bold, Debate, Rules). One fund in the top 5% will happen by chance about one time in five.
- **"Fund X did better than fund Y"**: X's return after costs is higher. **"Clearly better"** only when no more
  than 5% of 500 pairs of Dice funds (fund k against fund k + 500) differ by as much or more, in either direction.
- Returns against XBI, IBB and URTH are shown beside them, always with the sentence that six months cannot tell
  skill from luck.
- All of this is computed from prices and stays private (record 0007): in the app at home and the owner's
  monthly review, never in the public track record.

### 3. The Rules fund (`funds/rules.py`, version `rules-0010-2026-12-12`)
Drawn in the first session of each month from the newest cash and calendar files made before the session's
cut-off (streams 4 and 5, record 0011). The draw in the log names both files with their fingerprints, so it can be
checked later. Without them it holds nothing and the log says why.
- **Months of cash** on the draw day, from the company's newest report (by period end; an amendment after the
  report it amends): cash, short-term and long-term investments together, divided by the cash used in operations
  per month (over the longest period of the report that ends at its end; a month is 30.4375 days), minus the
  months between the period end and the draw day; rounded down. A company whose operations brought cash in has
  enough. A company without a figure for cash used in operations is left out.
- **Catalyst:** an FDA decision date, or the main completion date of a phase 3 trial (phase 2/3 included) with at
  least 100 patients that is open or completed and has posted no results. It must lie after the draw day and at
  most 183 days after it. A period (a quarter) counts only when it ends within those days, at its first day or the
  next day, whichever is later. A company's own guidance on data ("topline data in the second half") does not
  count: the sentence seldom says which trial, or how large.
- **Chosen:** covered companies with at least 18 months of cash and a catalyst; nearest catalyst first (a tie:
  the lower SEC number); at most 20; 5% each; the rest stays in cash.
- **At the next draw:** a company no longer chosen is sold whole; a new one is bought at 5%; one that stays is
  **left as it is**, not brought back to 5%.
- Everything else as for every fund: costs, the brake, the 0.5% minimum trade, the wait for a missing price.

### 4. The Dice funds (`funds/dice.py`, version `dice-0010-2026-12-12`)
As built and described in record 0005: for fund n every covered company gets the SHA-256 of
`<starting number>\n<YYYY-MM>\n<n>\n<SEC number>`; the fund holds the 20 lowest at 5% each (with fewer than 20
covered companies: all of them at 5%, the rest in cash). A company that stays is brought back to 5% when that takes
a trade of 0.5% of the fund or more: their orders are private, so this gives nothing away. The small difference
with Rules (which leaves them as they are) is accepted; it moves the Rules fund's result by far less than the
spread of the Dice funds.

### 5. The side-hypothesis: registry edits and price moves
Measured on the nightly trial-change files (stream 3; the followed fields are fixed in `trials/changes.py`).
- **Edit:** for a trial linked to a company of the universe, a change of its main goals (measure or time frame),
  or a main completion date moved 90 days or more later.
- **Control:** an update of a linked trial's record with none of these changes and no change of status or
  results.
- **Window:** from the close of the trading day before the day the record was posted, 21 trading days. The
  **abnormal return** is the company's return minus XBI's over the window.
- **One event per company per 30 days** (the first counts); a control within 30 days of an edit of the same
  company is left out.
- **Test:** the difference in the median abnormal return of edits and controls, two-sided permutation test with
  10,000 shuffles and a logged starting number; 5%. Reported after the 26 weeks, whatever it shows. With fewer
  than 30 edits: "too few to say".
- Computed from prices, so private; the method is public here, and the result is in the owner's final review.

## Consequences
- Every claim the project can make is fixed now, with its threshold; a result that misses the threshold is
  reported as missing it.
- With six months, about four reports a day and a few catalysts a week, most claims will probably end as "too few
  to say" or "not better than luck". That is an honest outcome, and the spec expects it.
- The two published base rates are stand-ins until the study gives its own; the study's rates replace them
  for scoring from the day the study is accepted, and the report shows both.
- Still to build, before the first monthly review: the scoring script (the references and the bootstrap), the
  fund comparison, and the side-hypothesis measure. The Rules and Dice rules are built (tests in
  `tests/test_filings_derived.py` and `tests/test_funds_dice.py`).

## Differs from record 0005
The Rules fund leaves a company that stays as it is at a new draw, instead of bringing it back to its equal part
(point 3 above).

## Later, maybe
Let readout guidance count for the Rules fund when the sentence names a phase 3 trial; a longer second window
(63 trading days) for the side-hypothesis.

## Sources
- Brier (1950), Verification of forecasts expressed in terms of probability:
  https://doi.org/10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2
- Murphy (1973), A new vector partition of the probability score:
  https://doi.org/10.1175/1520-0450(1973)012<0595:ANVPOT>2.0.CO;2
- WMO/WWRP Joint Working Group on Forecast Verification, methods page (Brier skill score, reference forecasts,
  bootstrapped intervals, small samples): https://jwgfvr.github.io/forecastverification
- Hamill (1999), Hypothesis tests for evaluating numerical precipitation forecasts (resampling recommended):
  https://doi.org/10.1175/1520-0434(1999)014<0155:HTFENP>2.0.CO;2
- Burns, Random portfolios for evaluating trading strategies:
  https://www.burns-stat.com/documents/random-portfolios-for-evaluating-trading-strategies/
- MacKinlay (1997), Event studies in economics and finance, J. Econ. Lit. 35(1): https://www.jstor.org/stable/2729691
- Brown and Warner (1985), Using daily stock returns: https://leeds-faculty.colorado.edu/bhagat/BrownWarner1985.pdf
- Singh et al. (2022), PLoS ONE, share price reactions to trial results:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC9439234/
- BIO, Informa Pharma Intelligence and QLS (2021), Clinical Development Success Rates 2011-2020 (phase III 57.8%;
  filing to approval 90.6%): https://go.bio.org/rs/490-EHZ-999/images/ClinicalDevelopmentSuccessRates2011_2020.pdf
- Wong, Siah and Lo (2019), Biostatistics 20(2) (phase 3 to approval 59.0%):
  https://academic.oup.com/biostatistics/article/20/2/273/4817524
- FDA/CDER (2026), First-cycle complete response rates, FY2008-2024 (first-cycle approval about 64%):
  https://www.fda.gov/media/194858/download
