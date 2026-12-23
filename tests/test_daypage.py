"""The day page seals what no filing states, and never its own words (pilot report, proposal 5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from logkit import ACME, DAY1, clock, decision, fill, forecast, make_log, session_start, thesis

from bobby_hedgefund.log import records
from bobby_hedgefund.log.seal import Sealed
from bobby_hedgefund.log.text import TextCheck, clean
from bobby_hedgefund.session import daypage

# Said in the pilot in much the same words: no price in it, but one percentage away from reading like one.
OFFERING = "The company sells new shares of its common stock under its shelf, up to the number it registered"
HOLDERS = "Holders approve new shares equal to 4% of the total"
CASH = "Cash was $245.3 million at the end of the quarter."


def write(tmp_path: Path, bodies: list[tuple[str, dict[str, Any]]], check: TextCheck) -> tuple[str, int]:
    log = make_log(tmp_path)
    with log.writer(DAY1, clock(), check) as writer:
        for kind, body in bodies:
            writer.add(kind, body)
    return daypage.render(log.entries(), DAY1, "live", check)


def every_kind(rule: str = records.FILL_RULE) -> list[tuple[str, dict[str, Any]]]:
    talk = {"claim": CASH, "edge": OFFERING, "catalyst": HOLDERS, "risks": OFFERING, "sell_if": OFFERING}
    sealed = {"basis": Sealed({"value": 1})}
    common = {"ref": 2, "fund": "careful", "company": dict(ACME), "limit": "per-stock limit", "asked_pct": "6%"}
    return [
        ("session_start", session_start()),
        ("decision", decision(fill_rule=rule, thesis={**thesis(), **talk})),
        ("order_reduced", {**common, "allowed_pct": "5%", **sealed}),
        ("forecast", {**forecast("3%"), "event": OFFERING + ".", "reasoning": CASH}),
        ("forecast", {**forecast("3%"), "event": HOLDERS}),
        ("fill", fill(2)),
        ("decision", decision("sell", None, fill_rule=rule, reason=OFFERING)),
    ]


def test_the_page_seals_nothing_the_log_let_through(tmp_path: Path) -> None:
    page, cut = write(tmp_path, every_kind(), TextCheck([], {ACME["cik"]: {245_300_000}}))
    assert cut == 0 and "[sealed]" not in page and page.count("$245.3 million") == 2
    assert "Fill rule: filled at the first US market opening" in page and "filled at the opening of 2027-02-04" in page
    assert "Size asked: 6%; size allowed: 5%." in page
    assert "Our probability: **3%** (clinical-analyst; record 4)." in page
    assert f"{OFFERING}, by 2027-06-01. Make-or-break." in page


def test_the_page_still_seals_what_no_filing_states(tmp_path: Path) -> None:
    # The log was written with the filing at hand, the page is made without: in doubt it seals.
    log = make_log(tmp_path)
    with log.writer(DAY1, clock(), TextCheck([], {ACME["cik"]: {245_300_000}})) as writer:
        for kind, body in every_kind():
            writer.add(kind, body)
    page, cut = daypage.render(log.entries(), DAY1, "live", TextCheck())
    assert cut == 2 and "$" not in page


@pytest.mark.parametrize("limit", records.LIMITS)
def test_no_limit_makes_the_page_seal_its_own_line(limit: str) -> None:
    for line in (f"  - **Refused** by a limit: {limit}.", f"  - **Cut down** by a limit: {limit}."):
        assert clean(line).text == line


def test_the_page_looks_an_amount_up_in_the_filings_of_the_right_company(tmp_path: Path) -> None:
    log = make_log(tmp_path)
    knows = TextCheck([], {ACME["cik"]: {245_300_000}})
    with log.writer(DAY1, clock(), knows) as writer:
        writer.add("session_start", session_start())
        writer.add("forecast", {**forecast(), "reasoning": CASH})
        summary = {"ref": 2, "result": "yes", "resolved_on": "2027-02-02", "summary": CASH, "sources": []}
        writer.add("outcome", summary, about=ACME["cik"])
    page, cut = daypage.render(log.entries(), DAY1, "live", knows)
    assert cut == 0 and page.count("$245.3 million") == 2
    page, cut = daypage.render(log.entries(), DAY1, "live", TextCheck([], {7654321: {245_300_000}}))
    assert cut == 2 and "$245.3" not in page
