"""Streams 4 and 5: cash and burn from quarterly reports, the catalyst calendar, the nightly files and the Rules
fund that draws from them. All companies, figures and filings here are made up."""

from __future__ import annotations

import csv
import json
from datetime import UTC, date, datetime
from pathlib import Path

from bobby_hedgefund.archive.store import Archive
from bobby_hedgefund.filings import catalysts, derive, quarterly
from bobby_hedgefund.funds import rules
from bobby_hedgefund.session import sources

STORED = datetime(2027, 1, 20, 12, 0, tzinfo=UTC)
OPERATING = "us-gaap:NetCashProvidedByUsedInOperatingActivities"


def submission(accession: str, form: str, filed: str, main: str, extra: str = "", period: str = "") -> bytes:
    return f"""<SEC-DOCUMENT>{accession}.txt : {filed}
<SEC-HEADER>{accession}.hdr.sgml : {filed}
<ACCEPTANCE-DATETIME>{filed}160000
ACCESSION NUMBER:\t\t{accession}
CONFORMED SUBMISSION TYPE:\t{form}
CONFORMED PERIOD OF REPORT:\t{period or filed}
FILED AS OF DATE:\t\t{filed}
FILER:
\tCOMPANY DATA:
\t\tCOMPANY CONFORMED NAME:\t\t\tAaa Therapeutics Inc
</SEC-HEADER>
<DOCUMENT>
<TYPE>{form}
<SEQUENCE>1
<FILENAME>main.htm
<TEXT>
<html><body>{main}</body></html>
</TEXT>
</DOCUMENT>
{extra}</SEC-DOCUMENT>
""".encode()


def context(cid: str, *, instant: str = "", start: str = "", end: str = "", dimension: bool = False) -> str:
    period = (
        f"<xbrli:instant>{instant}</xbrli:instant>"
        if instant
        else f"<xbrli:startDate>{start}</xbrli:startDate><xbrli:endDate>{end}</xbrli:endDate>"
    )
    segment = "<xbrli:segment><xbrldi:explicitMember>x</xbrldi:explicitMember></xbrli:segment>" if dimension else ""
    entity = f"<xbrli:entity>{segment}</xbrli:entity>"
    return f'<xbrli:context id="{cid}">{entity}<xbrli:period>{period}</xbrli:period></xbrli:context>'


def fact(name: str, cid: str, shown: str, *, scale: int = 6, negative: bool = False) -> str:
    sign = ' sign="-"' if negative else ""
    attrs = f'name="{name}" contextRef="{cid}" unitRef="usd" decimals="-5" scale="{scale}"{sign}'
    return f'<ix:nonFraction {attrs} format="ixt:num-dot-decimal">{shown}</ix:nonFraction>'


def ten_q(accession: str = "0000000101-27-000001", filed: str = "20261110", *, cash: str = "60.0") -> bytes:
    parts = [
        context("now", instant="2026-09-30"),
        context("seg", instant="2026-09-30", dimension=True),
        context("q3", start="2026-07-01", end="2026-09-30"),
        context("ytd", start="2026-01-01", end="2026-09-30"),
        '<ix:nonNumeric name="dei:DocumentPeriodEndDate" contextRef="now">September 30, 2026</ix:nonNumeric>',
        f"<p>Cash {fact('us-gaap:CashAndCashEquivalentsAtCarryingValue', 'now', cash)}</p>",
        f"<p>A segment {fact('us-gaap:CashAndCashEquivalentsAtCarryingValue', 'seg', '999.0')}</p>",
        f"<p>Investments {fact('us-gaap:ShortTermInvestments', 'now', '30.0')}</p>",
        f"<p>Quarter {fact(OPERATING, 'q3', '9.0', negative=True)}</p>",
        f"<p>Nine months {fact(OPERATING, 'ytd', '27.0', negative=True)}</p>",
        f"<p>Loss {fact('us-gaap:NetIncomeLoss', 'ytd', '30.0', negative=True)}</p>",
        "<p>We believe that our existing cash, cash equivalents and investments will be sufficient to fund our "
        "operations into the second half of 2028.</p>",
    ]
    return submission(accession, "10-Q", filed, "".join(parts), period="20260930")


PRESS = """<DOCUMENT>
<TYPE>EX-99.1
<SEQUENCE>2
<FILENAME>press.htm
<TEXT>
<html><body>
<p>The FDA has assigned a Prescription Drug User Fee Act (PDUFA) target action date of March 15, 2027 for the drug.</p>
<p>The company expects topline data from the Phase 3 trial in the second half of 2027.</p>
<p>The company expects its cash runway to extend into the first quarter of 2029.</p>
<p>Third quarter 2026 financial results were reported today.</p>
<p>Topline data from the earlier trial were reported in March 2025.</p>
</body></html>
</TEXT>
</DOCUMENT>
"""


def eight_k(accession: str = "0000000101-27-000002", filed: str = "20261112", extra: str = PRESS) -> bytes:
    return submission(accession, "8-K", filed, "<p>Item 8.01 Other Events. See the press release.</p>", extra)


# ---------------------------------------------------------------- stream 4: cash and burn


def test_a_quarterly_report_gives_cash_investments_and_the_burn_over_its_longest_period() -> None:
    report = quarterly.read_report(ten_q())
    assert report["period_end"] == "2026-09-30" and report["form"] == "10-Q"
    # The figure of a segment (a dimension) is not the company's cash.
    assert report["cash"] == 60_000_000_00 and report["short_term_investments"] == 30_000_000_00
    assert quarterly.liquid_cents(report) == 90_000_000_00
    # Nine months of operations, not the last quarter: 27 million over 273 days, about 3.0 million a month.
    assert report["operating_cash_flow"] == -27_000_000_00 and report["operating_days"] == 273
    burn = quarterly.burn_per_month_cents(report)
    assert burn is not None and 3_000_000_00 <= burn <= 3_020_000_00
    months = quarterly.months_of_cash(report)
    assert months is not None and 29 < months < 31
    later = quarterly.months_of_cash(report, date(2027, 3, 31))
    assert later is not None and 23 < later < 25  # six months used up
    assert report["runway_sentences"] and "second half of 2028" in report["runway_sentences"][0]
    text = quarterly.block(report, 7, date(2027, 3, 31))
    assert "[7]" in text and "$90.0 million" in text and "about 24 left on 2027-03-31" in text


def test_a_report_without_tags_is_refused_and_a_company_that_earns_cash_has_no_runway() -> None:
    try:
        quarterly.read_report(submission("0000000101-27-000009", "10-Q", "20261110", "<p>No tags.</p>"))
        raise AssertionError("a report without tags was read")
    except quarterly.QuarterlyError:
        pass
    earning = {"cash": 100, "short_term_investments": 0, "long_term_investments": 0}
    earning |= {"operating_cash_flow": 5, "operating_days": 90, "period_end": "2026-09-30"}
    assert quarterly.burn_per_month_cents(earning) == 0 and quarterly.months_of_cash(earning) is None


# ---------------------------------------------------------------- stream 5: the calendar


def test_a_filing_gives_fda_dates_and_readout_guidance_but_not_runway_results_or_history() -> None:
    found = catalysts.from_filing(eight_k(), 101)
    got = {(e["kind"], e["first"], e["last"], e["exact"]) for e in found}
    assert got == {
        ("fda decision", "2027-03-15", "2027-03-15", True),
        ("readout guidance", "2027-07-01", "2027-12-31", False),
    }
    assert all(e["accession"] == "0000000101-27-000002" and e["filed"] == "2026-11-12" for e in found)
    assert catalysts.from_filing(ten_q(), 101) == []  # the runway sentence is not a catalyst


def test_a_final_phase_trial_is_on_the_calendar_until_its_results_or_half_a_year_after_its_date() -> None:
    today = date(2027, 2, 1)
    rec = {
        "nct": "NCT09000001",
        "phases": ["PHASE3"],
        "overall_status": "RECRUITING",
        "has_results": False,
        "primary_completion_date": {"date": "2027-05", "type": "ESTIMATED"},
        "enrollment": {"count": 300},
        "title": "A made-up trial",
    }
    entry = catalysts.from_trial(rec, 101, today)
    assert entry is not None and entry["first"] == "2027-05-31" and entry["large"] and not entry["exact"]
    assert catalysts.from_trial({**rec, "enrollment": {"count": 40}}, 101, today)["large"] is False  # type: ignore[index]
    assert catalysts.from_trial({**rec, "phases": ["PHASE2", "PHASE3"]}, 101, today) is not None
    assert catalysts.from_trial({**rec, "phases": ["PHASE2"]}, 101, today) is None
    assert catalysts.from_trial({**rec, "has_results": True}, 101, today) is None
    assert catalysts.from_trial({**rec, "overall_status": "WITHDRAWN"}, 101, today) is None
    old = {**rec, "primary_completion_date": {"date": "2026-07-15", "type": "ACTUAL"}}
    assert catalysts.from_trial(old, 101, today) is None


def test_a_newer_filing_replaces_the_dates_of_an_older_one_of_the_same_kind() -> None:
    def e(kind: str, filed: str, first: str) -> dict[str, object]:
        return {"cik": 1, "kind": kind, "filed": filed, "accession": f"a-{filed}", "first": first, "last": first}

    entries = [
        e("readout guidance", "2026-08-01", "2027-03-01"),
        e("readout guidance", "2026-11-01", "2027-06-01"),
        e("fda decision", "2026-08-01", "2027-04-01"),
        {"cik": 1, "kind": "final-phase trial", "first": "2027-05-31", "last": "2027-05-31", "nct": "NCT1"},
    ]
    kept = catalysts.current(entries)  # type: ignore[arg-type]
    assert [(x["kind"], x["first"]) for x in kept] == [
        ("readout guidance", "2027-06-01"),
        ("fda decision", "2027-04-01"),
        ("final-phase trial", "2027-05-31"),
    ]


# ---------------------------------------------------------------- the nightly files


def store(data: Path, cik: int, body: bytes, form: str, filed: str) -> None:
    accession = body.split(b"ACCESSION NUMBER:\t\t")[1].split(b"\n")[0].decode()
    meta = {"cik": cik, "accession": accession, "form": form, "filed": filed}
    with Archive(data / "archive") as archive:
        archive.store(
            "sec-filings", f"filing-{accession}.txt", body, run="r", when=STORED, compress=True, info={"meta": meta}
        )


def trial_files(data: Path) -> None:
    with Archive(data / "archive") as archive:
        page = archive.store("clinicaltrials-gov", "page.json", b"{}", run="r", when=STORED, compress=True)
    (data / "trial-records").mkdir(parents=True)
    rec = {
        "nct": "NCT09000001",
        "phases": ["PHASE3"],
        "overall_status": "RECRUITING",
        "has_results": False,
        "primary_completion_date": {"date": "2027-05-20", "type": "ESTIMATED"},
        "enrollment": {"count": 300},
        "title": "A made-up trial",
        "archive_path": page["path"],
        "sha256": page["sha256"],
    }
    (data / "trial-records" / "2027-01-20_records.jsonl").write_text(json.dumps(rec) + "\n")
    (data / "linking").mkdir(parents=True)
    with (data / "linking" / "2027-01-20_linking.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["cik", "trial_numbers"])
        writer.writerow([101, "NCT09000001"])


def test_the_nightly_files_are_made_once_and_take_over_what_was_read_before(tmp_path: Path, monkeypatch) -> None:
    data = tmp_path / "data"
    store(data, 101, ten_q(), "10-Q", "2026-11-10")
    store(data, 101, eight_k(), "8-K", "2026-11-12")
    trial_files(data)
    out = derive.derive(data, date(2027, 1, 21))
    assert "lines written" in out[0] and "lines written" in out[1]
    money = derive.read_lines(next((data / "money").glob("*_reports.jsonl")))
    assert len(money) == 1 and money[0]["cik"] == 101 and money[0]["archive_path"].startswith("raw/sec-filings/")
    calendar = derive.read_lines(next((data / "calendar").glob("*_calendar.jsonl")))
    assert sorted(e["kind"] for e in calendar) == [
        "fda decision",
        "final-phase trial",
        "none",
        "readout guidance",
    ]  # "none": the quarterly report was read for dates and had none
    head = next((data / "calendar").glob("*_calendar-inputs.txt")).read_text()
    assert "# made: " in head and f"# version: {derive.VERSION}" in head and "raw/sec-filings/" in head
    # The next night nothing has changed: nothing is read again and no file is written.
    monkeypatch.setattr(catalysts, "from_filing", lambda *a: (_ for _ in ()).throw(AssertionError("read again")))
    monkeypatch.setattr(quarterly, "read_report", lambda *a: (_ for _ in ()).throw(AssertionError("read again")))
    assert all("no file written" in line for line in derive.derive(data, date(2027, 1, 21)))
    assert len(list((data / "calendar").glob("*_calendar.jsonl"))) == 1


def test_the_rules_fund_takes_cash_and_catalysts_from_the_files_of_before_the_cut_off(tmp_path: Path) -> None:
    data = tmp_path / "data"
    store(data, 101, ten_q(), "10-Q", "2026-11-10")
    store(data, 101, eight_k(), "8-K", "2026-11-12")
    # A second company with too little cash: 6 million against a burn of 3 a month.
    store(data, 102, ten_q("0000000102-27-000001", cash="6.0").replace(b"30.0</ix", b"0.0</ix"), "10-Q", "2026-11-10")
    store(data, 102, eight_k("0000000102-27-000002"), "8-K", "2026-11-12")
    trial_files(data)
    derive.derive(data, date(2027, 1, 21))
    today = date(2027, 2, 1)
    after = datetime(2027, 2, 1, 8, 0, tzinfo=UTC)
    loaded = rules.load(data, after, today)
    assert loaded is not None and "calendar: " in loaded[0]
    found = {(c.cik, c.kind, c.catalyst.isoformat()) for c in loaded[1]}
    # The FDA date (company 101 and 102), and the large trial; readout guidance is not a Rules catalyst.
    assert found == {(101, "fda decision", "2027-03-15"), (101, "final-phase trial", "2027-05-20"),
                     (102, "fda decision", "2027-03-15")}  # fmt: skip
    assert {c.cik: c.months_of_cash for c in loaded[1]}[101] >= 18
    assert {c.cik: c.months_of_cash for c in loaded[1]}[102] < 18
    assert rules.select(loaded[1], {101, 102}, today) == [101]
    # Before the files were made (or before their filings were saved) the fund has nothing to go on.
    assert rules.load(data, datetime(2027, 1, 20, 12, 0, tzinfo=UTC), today) is None
    times = sources.stored_times(data / "archive", data / "prices")
    path, _, notes = derive.admitted(data, derive.CALENDAR, times, datetime(2027, 1, 20, 12, 0, tzinfo=UTC))
    assert path is None and notes


def test_the_dates_on_the_calendar_that_count_for_the_choice_of_deep_analysis() -> None:
    lines = [
        {"cik": 1, "kind": "fda decision", "filed": "2026-11-01", "accession": "a", "first": "2027-03-01",
         "last": "2027-03-01"},
        {"cik": 2, "kind": "readout guidance", "filed": "2026-11-01", "accession": "b", "first": "2027-01-01",
         "last": "2027-03-31"},
        {"cik": 3, "kind": "readout guidance", "filed": "2026-11-01", "accession": "c", "first": "2027-07-01",
         "last": "2027-12-31"},
        {"cik": 4, "kind": "none", "accession": "d"},
    ]  # fmt: skip
    found = derive.calendar_dates(lines, date(2027, 2, 1), 60)
    # A period counts at its last day, and only a quarter or shorter: "the second half of 2027" says too little.
    assert found == {1: date(2027, 3, 1), 2: date(2027, 3, 31)}
    assert 2 not in derive.calendar_dates(lines, date(2027, 1, 15), 30)  # its last day is more than 30 days away


def test_the_user_fee_law_a_dateline_and_a_submission_date_are_not_fda_decision_dates() -> None:
    page = """<DOCUMENT>
<TYPE>EX-99.1
<SEQUENCE>2
<FILENAME>press.htm
<TEXT>
<html><body>
<p>SAN DIEGO, November 12, 2026 (NEWSWIRE) -- The FDA accepted the application
and set a PDUFA target action date of August 1, 2027.</p>
<p>The company plans to submit the NDA in the first quarter of 2027,
which would give a PDUFA date in the fourth quarter of 2027.</p>
<p>PDUFA VII, the current user fee law, expires on September 30, 2027 unless it is reauthorized by Congress.</p>
<p>Upcoming milestones Q1 2027 study start Q4 2026 dosing PDUFA date 2H 2027 Phase 3 data 1H 2028</p>
</body></html>
</TEXT>
</DOCUMENT>
"""
    found = catalysts.from_filing(eight_k(extra=page), 101)
    assert {(e["kind"], e["first"], e["last"]) for e in found} == {
        ("fda decision", "2027-08-01", "2027-08-01"),
        ("fda decision", "2027-10-01", "2027-12-31"),
    }


def test_an_empty_self_closing_figure_does_not_swallow_the_next_one() -> None:
    nil = '<ix:nonFraction name="us-gaap:ShortTermInvestments" contextRef="now" unitRef="usd" xsi:nil="true"/>'
    body = ten_q().replace(b"<p>Cash ", f"<p>{nil}</p><p>Cash ".encode())
    report = quarterly.read_report(body)
    assert report["cash"] == 60_000_000_00
