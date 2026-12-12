"""Stream 5 of the spec: our own catalyst calendar, made by script from stored filings and trial records.

No open calendar of biotech catalysts exists (docs/research/DATA-SOURCES.md, "Recipe: our own catalyst calendar").
This one is made without any model (docs/decisions/0011): a model would make the Rules fund, which must work
without AI, depend on one. It finds three kinds of entries:

- **FDA decision** (`fda decision`): a sentence of a filing that names a PDUFA date or a target action date, with
  the date or period it gives.
- **Readout, company guidance** (`readout guidance`): a sentence of a filing that says data or results are
  expected, with the period it gives ("in the first half of 2027", "by the end of 2027", "in mid-2027").
- **Final-phase trial, registry** (`final-phase trial`): a phase 3 (or 2/3) trial linked to the company, with the
  main completion date the registry gives. Results usually follow that date by one to six months.

A period becomes a window of days (its first and last day). Only windows that end on or after the day the filing
was made are kept: a date in the past is history, not a catalyst. Each entry keeps the sentence (cut), the filing
and the day it was filed; nothing is ever changed, so a date that moves shows as a new entry of a later filing.
Which entries count "now" is decided by `current`: per company and kind, those of its newest filing that has any.
"""

from __future__ import annotations

import calendar as _calendar
import re
from datetime import date, timedelta
from typing import Any

from ..session import plaintext
from . import read as filings

FORMS = ("8-K", "8-K/A", "10-Q", "10-K", "10-Q/A", "10-K/A")
TEXT_TYPES = ("8-K", "10-Q", "10-K", "EX-99")
SENTENCE_CHARS = 400
MOST_PER_FILING = 12
SLIDE_PERIODS = 3  # an FDA sentence with this many periods and no exact day is a slide or a table

MONTHS = {name.lower(): n for n, name in enumerate(_calendar.month_name) if name}
_M = "(" + "|".join(MONTHS) + ")"
_Y = r"(20[2-4]\d)"
# Periods, from the most exact to the least; each gives (first day, last day, exact).
PERIODS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"\b{_M}\s+(\d{{1,2}}),?\s+{_Y}", re.I), "day"),
    (
        re.compile(rf"\b(first|second|third|fourth|1st|2nd|3rd|4th)\s+(?:calendar\s+)?quarter\s+(?:of\s+)?{_Y}", re.I),
        "quarter",
    ),
    (re.compile(rf"\b(?:Q([1-4])|([1-4])Q)\s*'?{_Y}", re.I), "quarter-short"),
    (re.compile(rf"\b(first|second|1st|2nd)\s+half\s+(?:of\s+)?{_Y}", re.I), "half"),
    (re.compile(rf"\b(?:([12])H|H([12]))\s*'?{_Y}", re.I), "half-short"),
    (
        re.compile(rf"\b(mid|early|late|end of|year-end|year end|by the end of|the end of)[\s-]+(?:of\s+)?{_Y}", re.I),
        "part",
    ),
    (re.compile(rf"\b{_M}\s+(?:of\s+)?{_Y}", re.I), "month"),
    (re.compile(rf"\b(?:in|during|by|throughout)\s+{_Y}\b", re.I), "year"),
]
FDA = re.compile(r"\bPDUFA\b|Prescription Drug User Fee Act|target action date|action goal date", re.I)
READOUT = re.compile(
    r"\b(top-?line|readout|read-out|data|results)\b[^.]{0,160}\b(expect|anticipat|plan|on track|guid|remain)"
    r"|\b(expect|anticipat|plan|on track|guid|remain)\w*\b[^.]{0,160}\b(top-?line|readout|read-out|data|results)\b",
    re.I,
)
# Sentences that look like a catalyst but are not one: how long the cash lasts, the company's financial results
# and its fiscal periods, an FDA decision that has already been made, and the user-fee law itself (risk factors say
# when the current PDUFA law expires; that is no decision about a drug).
NOT_A_CATALYST = re.compile(
    r"sufficient to fund|enough to fund|fund (our|its) operat|cash runway|"
    r"(financial|operating) results|results of operations|not necessarily indicative|"
    r"(three|six|nine|twelve) months ended|fiscal (year|quarter)|year end(ed|ing) (december|march|june|september)|"
    r"\b(FDA|has|have|was|were) approved\b|\bgranted (full |accelerated |traditional )?approval|"
    r"\breceived (FDA |full |accelerated )?approval|ahead of the [^.]{0,40}(PDUFA|target action) date|"
    r"reauthori[sz]|\bexpir(e|es|ed|ing|ation)\b|\bPDUFA\s+[IVX]+\b|user fee (program|goals|law)s?\b",
    re.I,
)
_READOUT_WORD = re.compile(r"top-?line|readout|read-out|\bdata\b|\bresults\b", re.I)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z(“\"])")
_QUARTER_WORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}


def _last_day(year: int, month: int) -> date:
    return date(year, month, _calendar.monthrange(year, month)[1])


def window(match: re.Match[str], kind: str) -> tuple[date, date, bool] | None:
    """The first and last day of a period found in a sentence, and whether it is one exact day."""
    g = match.groups()
    try:
        if kind == "day":
            day = date(int(g[2]), MONTHS[g[0].lower()], int(g[1]))
            return day, day, True
        if kind in ("quarter", "quarter-short"):
            q = _QUARTER_WORD[g[0].lower()] if kind == "quarter" else int(g[0] or g[1])
            year = int(g[-1])
            return date(year, 3 * q - 2, 1), _last_day(year, 3 * q), False
        if kind in ("half", "half-short"):
            h = (1 if g[0].lower() in ("first", "1st") else 2) if kind == "half" else int(g[0] or g[1])
            year = int(g[-1])
            return (
                (date(year, 1, 1), date(year, 6, 30), False)
                if h == 1
                else (date(year, 7, 1), date(year, 12, 31), False)
            )
        if kind == "part":
            word, year = g[0].lower(), int(g[1])
            if word == "mid":
                return date(year, 5, 1), date(year, 8, 31), False
            if word == "early":
                return date(year, 1, 1), date(year, 4, 30), False
            if word == "late":
                return date(year, 9, 1), date(year, 12, 31), False
            return date(year, 10, 1), date(year, 12, 31), False  # end of / year-end / by the end of
        if kind == "month":
            year, month = int(g[1]), MONTHS[g[0].lower()]
            return date(year, month, 1), _last_day(year, month), False
        if kind == "year":
            year = int(g[0])
            return date(year, 1, 1), date(year, 12, 31), False
    except (ValueError, KeyError, TypeError):
        return None
    return None


def periods_in(sentence: str) -> list[tuple[date, date, bool, str]]:
    """Every period in a sentence, the most exact reading of each stretch of text only."""
    taken: list[tuple[int, int]] = []
    out: list[tuple[date, date, bool, str]] = []
    for pattern, kind in PERIODS:
        for match in pattern.finditer(sentence):
            if any(match.start() < end and start < match.end() for start, end in taken):
                continue
            found = window(match, kind)
            if found is None:
                continue
            taken.append((match.start(), match.end()))
            out.append((*found, match.group(0)))
    return sorted(out, key=lambda x: sentence.find(x[3]))


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for block in text.split("\n"):
        out += [" ".join(s.split()) for s in _SENTENCE_END.split(block) if s.strip()]
    return out


def _cut(sentence: str) -> str:
    return sentence if len(sentence) <= SENTENCE_CHARS else sentence[: SENTENCE_CHARS - 3].rstrip() + "..."


def from_filing(body: bytes, cik: int) -> list[dict[str, Any]]:
    """The catalyst entries of one stored filing. Empty for a filing of another kind."""
    head = filings.header(body)
    if head.form not in FORMS:
        return []
    texts = [
        plaintext.to_text(d.text)
        for d in filings.documents(body)
        if d.type.split("/")[0] in TEXT_TYPES or d.type.startswith("EX-99")
        if not plaintext.is_binary(d.text)
    ]
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for text in texts:
        for sentence in split_sentences(text):
            if len(sentence) < 30 or len(sentence) > 3000:
                continue
            if NOT_A_CATALYST.search(sentence):
                continue
            kind = "fda decision" if FDA.search(sentence) else "readout guidance" if READOUT.search(sentence) else ""
            if not kind:
                continue
            found = periods_in(sentence)
            if kind == "fda decision" and len(found) >= SLIDE_PERIODS and not any(f[2] for f in found):
                continue  # many periods and not one exact day: a pipeline slide or table, not one decision
            if kind == "fda decision" and found:
                # The date that follows the words ("PDUFA target action date of August 1, 2027"), not a dateline
                # or a submission date before them; when none follows, the nearest one.
                words_end = FDA.search(sentence).end()  # type: ignore[union-attr]  # kind says it matches
                after = [f for f in found if sentence.find(f[3]) >= words_end]
                found = after[:1] or [min(found, key=lambda f: abs(sentence.find(f[3]) - words_end))]
            if kind == "readout guidance" and found:
                # The period nearest to the words about data: "start the trial by year-end 2026, with topline data
                # in late 2028" is about late 2028.
                spots = [m.start() for m in _READOUT_WORD.finditer(sentence)]
                found = [min(found, key=lambda f: min(abs(sentence.find(f[3]) - at) for at in spots))]
            for first, last, exact, words in found:
                if last < head.filed or first > head.filed + timedelta(days=4 * 366):
                    continue  # history, or too far away to be a date at all
                if kind == "fda decision" and last <= head.filed:
                    continue  # a decision is ahead of the filing; its own day is the dateline
                key = (kind, first.isoformat(), last.isoformat())
                if key in seen:
                    continue
                seen.add(key)
                out.append(
                    {
                        "cik": cik,
                        "kind": kind,
                        "first": first.isoformat(),
                        "last": last.isoformat(),
                        "exact": exact,
                        "words": words,
                        "sentence": _cut(sentence),
                        "accession": head.accession,
                        "form": head.form,
                        "filed": head.filed.isoformat(),
                    }
                )
                if kind == "fda decision":
                    break  # the first date after the words is the decision date; later ones are other things
            if len(out) >= MOST_PER_FILING:
                return out
    return out


LARGE_TRIAL = 100  # patients; record 0010 (the Rules fund)
FINAL_PHASES = ("PHASE3",)
OPEN_STATUSES = frozenset(
    {"RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION", "COMPLETED"}
)


def from_trial(rec: dict[str, Any], cik: int, today: date) -> dict[str, Any] | None:
    """A final-phase trial of the registry as a calendar entry: its main completion date, when results have not
    been posted and the date is not long past (more than six months)."""
    if not any(p in (rec.get("phases") or []) for p in FINAL_PHASES):
        return None
    if rec.get("overall_status") not in OPEN_STATUSES or rec.get("has_results"):
        return None
    pcd = (rec.get("primary_completion_date") or {}).get("date") or ""
    parts = pcd.split("-")
    try:
        day = (
            date(int(parts[0]), int(parts[1]), int(parts[2]))
            if len(parts) == 3
            else _last_day(int(parts[0]), int(parts[1]))
        )
    except (ValueError, IndexError):
        return None
    if day < today - timedelta(days=183):
        return None
    patients = (rec.get("enrollment") or {}).get("count")
    return {
        "cik": cik,
        "kind": "final-phase trial",
        "first": day.isoformat(),
        "last": day.isoformat(),
        "exact": len(parts) == 3,
        "nct": rec["nct"],
        "patients": patients if isinstance(patients, int) else None,
        "large": isinstance(patients, int) and patients >= LARGE_TRIAL,
        "date_type": str((rec.get("primary_completion_date") or {}).get("type") or "").lower(),
        "title": str(rec.get("title") or "")[:200],
        "phases": rec.get("phases") or [],
        "record_posted": rec.get("last_update_posted") or "",
        "archive_path": rec.get("archive_path"),
        "sha256": rec.get("sha256"),
    }


def current(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The entries that count now: registry entries as they are, and for each company and filing kind the entries
    of its newest filing that has entries of that kind (a newer statement replaces an older one)."""
    newest: dict[tuple[int, str], str] = {}
    for e in entries:
        if e["kind"] == "final-phase trial":
            continue
        key = (int(e["cik"]), str(e["kind"]))
        stamp = f"{e['filed']} {e['accession']}"
        if stamp > newest.get(key, ""):
            newest[key] = stamp
    return [
        e
        for e in entries
        if e["kind"] == "final-phase trial"
        or f"{e['filed']} {e['accession']}" == newest.get((int(e["cik"]), str(e["kind"])))
    ]
