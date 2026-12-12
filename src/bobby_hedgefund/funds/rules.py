"""The Rules fund: no AI, simple rules (docs/SPEC.md section 4; exact rules: docs/decisions/0010). It holds, in
equal parts, the covered companies with at least 18 months of cash and a catalyst from a large final-phase trial or
an FDA decision on our calendar within 6 months; nearest catalyst first, at most 20; re-drawn on the first session
of each month.

The months of cash come from the quarterly reports (stream 4, `filings/quarterly.py`) and the catalysts from our
own calendar (stream 5, `filings/catalysts.py`), both made by script and taken from the newest files made before
the session's data cut-off. Nothing here was made by a model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from ..archive.store import sha256_hex
from ..filings import catalysts as calendar_rules
from ..filings import derive, quarterly
from ..session import sources

RULE_VERSION = "rules-0010-2026-12-12"
MIN_MONTHS_OF_CASH = 18
CATALYST_WITHIN_DAYS = 183  # six months
MOST = 20
KINDS = ("final-phase trial", "fda decision")
NO_BURN = 999  # months of cash of a company whose operations bring cash in: cash is not what limits it
NO_INPUTS = "no file of cash figures or of catalyst dates could be used at this cut-off (streams 4 and 5)"


class RulesError(Exception):
    pass


@dataclass(frozen=True)
class Candidate:
    cik: int
    months_of_cash: int
    catalyst: date
    kind: str


def candidates_from(money: list[dict[str, Any]], calendar: list[dict[str, Any]], today: date) -> list[Candidate]:
    """One candidate per company and catalyst. Months of cash: from the company's newest report, what is left on
    `today` at the report's burn, rounded down; a company without a burn figure is left out. Catalysts: the FDA
    decision dates of the current calendar, and the main completion dates of large final-phase trials. A period
    (a quarter, a half year) counts only when it ends within the six months; its date is its first day, or
    tomorrow when it has begun."""
    months: dict[int, int] = {}
    for cik, reports in derive.newest_reports(money).items():
        burn = quarterly.burn_per_month_cents(reports[0])
        if burn is None:
            continue
        left = quarterly.months_of_cash(reports[0], today)
        months[cik] = NO_BURN if burn == 0 or left is None else max(0, math.floor(left))
    horizon = today + timedelta(days=CATALYST_WITHIN_DAYS)
    out: list[Candidate] = []
    for e in calendar_rules.current([x for x in calendar if x.get("kind") != "none"]):
        cik = int(e["cik"])
        if cik not in months:
            continue
        if e["kind"] == "fda decision":
            kind = "fda decision"
        elif e["kind"] == "final-phase trial" and e.get("large"):
            kind = "final-phase trial"
        else:
            continue
        first, last = date.fromisoformat(e["first"]), date.fromisoformat(e["last"])
        if last <= today or last > horizon:
            continue
        out.append(Candidate(cik, months[cik], max(first, today + timedelta(days=1)), kind))
    return out


def load(data_dir: Path, cutoff: datetime, today: date) -> tuple[str, list[Candidate]] | None:
    """The candidates from the newest files of streams 4 and 5 made before the cut-off, and the names of those
    files; None when either is missing."""
    times = sources.stored_times(data_dir / "archive", data_dir / "prices")
    money_path, money, _ = derive.admitted(data_dir, derive.MONEY, times, cutoff)
    calendar_path, calendar, _ = derive.admitted(data_dir, derive.CALENDAR, times, cutoff)
    if money_path is None or calendar_path is None:
        return None
    named = "; ".join(
        f"{what}: {path.name} sha256 {sha256_hex(path.read_bytes())[:16]}"
        for what, path in (("cash", money_path), ("calendar", calendar_path))
    )
    return named, candidates_from(money, calendar, today)


def select(candidates: list[Candidate], covered: set[int], today: date) -> list[int]:
    """The companies the fund holds from this draw on: nearest catalyst first, at most 20."""
    horizon = today + timedelta(days=CATALYST_WITHIN_DAYS)
    fit = [
        c
        for c in candidates
        if c.cik in covered
        and c.months_of_cash >= MIN_MONTHS_OF_CASH
        and c.kind in KINDS
        and today < c.catalyst <= horizon
    ]
    best: dict[int, Candidate] = {}
    for c in sorted(fit, key=lambda c: (c.catalyst, c.cik)):
        best.setdefault(c.cik, c)
    return [c.cik for c in sorted(best.values(), key=lambda c: (c.catalyst, c.cik))][:MOST]
