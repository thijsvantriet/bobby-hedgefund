"""Stream 4 of the spec: cash, burn and months of cash from the quarterly and yearly reports (10-Q, 10-K).

The figures are read from the machine-readable tags (inline XBRL) of the report as it was stored in the archive:
no download, no model. Numbers are worked out here, never by an agent (docs/SPEC.md section 1). Only figures of the
company as a whole are used (no tag with a "dimension", such as one segment or one class of shares).

- **Cash and investments** at the end of the period: cash and cash equivalents, plus short-term and long-term
  investments (the first tag found of each list below; one tag per list, so the same money is not counted twice).
- **Burn**: the cash used in operations over the longest period that ends on the report's date (the year so far),
  per month. A company whose operations brought cash in has no burn.
- **Months of cash** at the end of the period: cash and investments divided by the burn per month. A plain and
  common measure; it ignores debt, coming payments and new money, and the company's own estimate can differ. That
  estimate is kept next to it in the company's own words, as is any sentence about "substantial doubt" on going on
  as a going concern.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from ..session import plaintext
from . import read as filings

FORMS = ("10-Q", "10-K", "10-Q/A", "10-K/A")
CASH = (
    "us-gaap:CashAndCashEquivalentsAtCarryingValue",
    "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "us-gaap:Cash",
)
SHORT_TERM = (
    "us-gaap:ShortTermInvestments",
    "us-gaap:MarketableSecuritiesCurrent",
    "us-gaap:AvailableForSaleSecuritiesDebtSecuritiesCurrent",
    "us-gaap:HeldToMaturitySecuritiesCurrent",
    "us-gaap:OtherShortTermInvestments",
)
LONG_TERM = (
    "us-gaap:LongTermInvestments",
    "us-gaap:MarketableSecuritiesNoncurrent",
    "us-gaap:AvailableForSaleSecuritiesDebtSecuritiesNoncurrent",
    "us-gaap:HeldToMaturitySecuritiesNoncurrent",
)
OPERATING = "us-gaap:NetCashProvidedByUsedInOperatingActivities"
NET_INCOME = "us-gaap:NetIncomeLoss"
DAYS_PER_MONTH = Fraction(36525, 1200)  # 365.25 / 12
MOST_SENTENCES = 3
SENTENCE_CHARS = 400

_CONTEXT = re.compile(r"<(?:xbrli:)?context\b[^>]*\bid=\"([^\"]+)\"[^>]*>(.*?)</(?:xbrli:)?context>", re.S | re.I)
_INSTANT = re.compile(r"<(?:xbrli:)?instant>\s*(\d{4}-\d{2}-\d{2})\s*<", re.I)
_START = re.compile(r"<(?:xbrli:)?startDate>\s*(\d{4}-\d{2}-\d{2})\s*<", re.I)
_END = re.compile(r"<(?:xbrli:)?endDate>\s*(\d{4}-\d{2}-\d{2})\s*<", re.I)
_DIMENSION = re.compile(r"<(?:xbrli:)?(?:segment|scenario)\b", re.I)
# A tagged number, or an empty one written as a self-closing tag (a "nil" value), which has no closing tag.
_FACT = re.compile(r"<ix:nonFraction\b([^>]*?)(?:/>|>(.*?)</ix:nonFraction>)", re.S | re.I)
_NON_NUMERIC = re.compile(r"<ix:nonNumeric\b([^>]*)>(.*?)</ix:nonNumeric>", re.S | re.I)
_ATTR = re.compile(r"([\w:-]+)=\"([^\"]*)\"")
_TAGS = re.compile(r"<[^>]*>")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


class QuarterlyError(Exception):
    pass


@dataclass(frozen=True)
class Period:
    start: date | None  # None for a point in time
    end: date


def contexts(text: str) -> dict[str, Period]:
    """The periods of the report, for the company as a whole only (contexts with a dimension are left out)."""
    out: dict[str, Period] = {}
    for cid, body in _CONTEXT.findall(text):
        if _DIMENSION.search(body):
            continue
        instant = _INSTANT.search(body)
        if instant:
            out[cid] = Period(None, date.fromisoformat(instant.group(1)))
            continue
        start, end = _START.search(body), _END.search(body)
        if start and end:
            out[cid] = Period(date.fromisoformat(start.group(1)), date.fromisoformat(end.group(1)))
    return out


def number(attrs: dict[str, str], inner: str | None) -> Fraction | None:
    """The value of one tagged number: its text, times ten to its scale, negative when its sign says so."""
    if attrs.get("xsi:nil") == "true" or inner is None:
        return None
    text = html.unescape(_TAGS.sub("", inner)).strip()
    fmt = attrs.get("format", "")
    if "zero" in fmt or text in ("-", "\u2014", "\u2013", ""):
        value = Decimal(0)
    else:
        if "comma-decimal" in fmt or "numcommadecimal" in fmt:
            text = text.replace(".", "").replace(" ", "").replace(",", ".")
        else:
            text = text.replace(",", "").replace(" ", "")
        try:
            value = Decimal(text)
        except InvalidOperation:
            return None
    try:
        scale = int(attrs.get("scale") or 0)
    except ValueError:
        return None
    out = Fraction(value) * Fraction(10) ** scale
    return -out if attrs.get("sign") == "-" else out


def facts(text: str) -> dict[str, list[tuple[Period, Fraction]]]:
    """Every tagged number of the company as a whole: name -> (period, value), the first of each pair only."""
    periods = contexts(text)
    out: dict[str, list[tuple[Period, Fraction]]] = {}
    seen: set[tuple[str, str]] = set()
    for match in _FACT.finditer(text):
        raw_attrs, inner = match.group(1), match.group(2)  # inner is None for a self-closing tag
        attrs = dict(_ATTR.findall(raw_attrs))
        name, cid = attrs.get("name", ""), attrs.get("contextRef", "")
        if cid not in periods or (name, cid) in seen:
            continue
        value = number(attrs, inner)
        if value is None:
            continue
        seen.add((name, cid))
        out.setdefault(name, []).append((periods[cid], value))
    return out


def period_end(text: str) -> date | None:
    for raw_attrs, inner in _NON_NUMERIC.findall(text):
        if 'name="dei:DocumentPeriodEndDate"' in raw_attrs:
            found = re.search(r"(\d{4}-\d{2}-\d{2})", html.unescape(_TAGS.sub("", inner)))
            if found:
                return date.fromisoformat(found.group(1))
            try:  # "September 30, 2026"
                from datetime import datetime

                return datetime.strptime(" ".join(html.unescape(_TAGS.sub("", inner)).split()), "%B %d, %Y").date()
            except ValueError:
                return None
    return None


def _at(found: dict[str, list[tuple[Period, Fraction]]], names: tuple[str, ...], end: date) -> tuple[str, Fraction]:
    for name in names:
        for period, value in found.get(name, []):
            if period.start is None and period.end == end:
                return name, value
    return "", Fraction(0)


def _longest(found: dict[str, list[tuple[Period, Fraction]]], name: str, end: date) -> tuple[Period, Fraction] | None:
    best = None
    for period, value in found.get(name, []):
        if (
            period.start is not None and period.end == end and (best is None or period.start < best[0].start)  # type: ignore[operator]
        ):
            best = (period, value)
    return best


def sentences(text: str, keep: re.Pattern[str]) -> list[str]:
    """Sentences of the plain text that match `keep`, cut to length, without repeats."""
    out: list[str] = []
    for block in text.split("\n"):
        for sentence in _SENTENCE_END.split(block):
            sentence = " ".join(sentence.split())
            if not keep.search(sentence) or len(sentence) < 30:
                continue
            if len(sentence) > SENTENCE_CHARS:
                sentence = sentence[: SENTENCE_CHARS - 3].rstrip() + "..."
            if sentence not in out:
                out.append(sentence)
            if len(out) >= MOST_SENTENCES:
                return out
    return out


RUNWAY_WORDS = re.compile(
    r"(sufficient|enough|adequate)\b[^.]{0,120}\b(fund|meet|support)\b[^.]{0,200}"
    r"(\b20\d\d\b|\bmonths\b)|\bcash runway\b",
    re.I,
)
GOING_CONCERN = re.compile(r"substantial doubt", re.I)


def read_report(body: bytes) -> dict[str, Any]:
    """The figures and sentences of one stored quarterly or yearly report. Raises QuarterlyError when the report
    has no usable tags (an old or a paper-like filing)."""
    try:
        head = filings.header(body)
        docs = filings.documents(body)
    except filings.FilingError as exc:
        raise QuarterlyError(f"not a readable filing ({exc})") from exc
    if head.form not in FORMS:
        raise QuarterlyError(f"a {head.form}, not a quarterly or yearly report")
    main = next((d for d in docs if d.type.split("/")[0] in ("10-Q", "10-K")), None)
    if main is None:
        raise QuarterlyError("the report itself is not among its documents")
    raw = main.text.decode("utf-8", errors="replace")
    end = period_end(raw) or head.period
    if end is None:
        raise QuarterlyError("the report does not say which period it covers")
    found = facts(raw)
    cash_tag, cash = _at(found, CASH, end)
    if not cash_tag:
        raise QuarterlyError("no tagged figure for cash at the end of the period")
    short_tag, short = _at(found, SHORT_TERM, end)
    long_tag, long_ = _at(found, LONG_TERM, end)
    operating = _longest(found, OPERATING, end)
    income = _longest(found, NET_INCOME, end)
    plain = plaintext.to_text(main.text)
    out: dict[str, Any] = {
        "accession": head.accession,
        "form": head.form,
        "filed": head.filed.isoformat(),
        "period_end": end.isoformat(),
        "cash": _cents(cash),
        "short_term_investments": _cents(short),
        "long_term_investments": _cents(long_),
        "tags": {"cash": cash_tag, "short_term": short_tag, "long_term": long_tag},
        "operating_cash_flow": _cents(operating[1]) if operating else None,
        "net_income": _cents(income[1]) if income else None,
        "months_in_period": None,
        "runway_sentences": sentences(plain, RUNWAY_WORDS),
        "going_concern_sentences": sentences(plain, GOING_CONCERN),
    }
    if operating and operating[0].start is not None:
        days = (operating[0].end - operating[0].start).days + 1
        out["months_in_period"] = round(days / float(DAYS_PER_MONTH), 1)
        out["operating_days"] = days
    return out


def _cents(value: Fraction) -> int:
    return round(value * 100)


def liquid_cents(report: dict[str, Any]) -> int:
    return int(report["cash"]) + int(report["short_term_investments"]) + int(report["long_term_investments"])


def burn_per_month_cents(report: dict[str, Any]) -> int | None:
    """Cash used in operations per month; None when the report has no such figure; 0 when operations brought cash in."""
    ocf, days = report.get("operating_cash_flow"), report.get("operating_days")
    if ocf is None or not days:
        return None
    if ocf >= 0:
        return 0
    return round(Fraction(-int(ocf)) * DAYS_PER_MONTH / int(days))


def months_of_cash(report: dict[str, Any], on: date | None = None) -> Fraction | None:
    """Months the cash and investments last at the burn of the report: at the end of its period, or, with `on`,
    what is left of them on that day. None when there is no burn figure or no burn (then cash is not the limit)."""
    burn = burn_per_month_cents(report)
    if not burn:
        return None
    months = Fraction(liquid_cents(report), burn)
    if on is not None:
        months -= Fraction((on - date.fromisoformat(report["period_end"])).days) / DAYS_PER_MONTH
    return months


def dollars(cents: int | None) -> str:
    if cents is None:
        return "not given"
    millions = Fraction(cents, 100_000_000)
    sign = "-" if millions < 0 else ""
    return f"{sign}${abs(float(millions)):,.1f} million"


def block(
    report: dict[str, Any], n: int, on: date, before: dict[str, Any] | None = None, before_n: int | None = None
) -> str:
    """How one report's figures are shown to the agents. `n`: the report's number in the list of inputs."""
    lines = [
        f"From the {report['form']} for the period ending {report['period_end']} (filed {report['filed']}) [{n}], "
        "worked out by script from the report's tagged figures:"
    ]
    lines.append(f"- Cash and cash equivalents: {dollars(report['cash'])}")
    if report["short_term_investments"] or report["long_term_investments"]:
        lines.append(
            f"- Investments: {dollars(report['short_term_investments'])} short-term, "
            f"{dollars(report['long_term_investments'])} long-term"
        )
    lines.append(f"- Cash and investments together: {dollars(liquid_cents(report))}")
    burn = burn_per_month_cents(report)
    if report.get("operating_cash_flow") is None:
        lines.append("- Cash used in operations: no tagged figure")
    else:
        lines.append(
            f"- Cash from operations over the {report.get('months_in_period')} months to the period end: "
            f"{dollars(report['operating_cash_flow'])}"
            + (f" (about {dollars(burn)} a month)" if burn else " (operations brought cash in)")
        )
    if report.get("net_income") is not None:
        lines.append(f"- Net income (loss) over the same months: {dollars(report['net_income'])}")
    at_end, now = months_of_cash(report), months_of_cash(report, on)
    if at_end is not None and now is not None:
        lines.append(
            f"- Months of cash at that burn: about {float(at_end):.0f} at the period end, about "
            f"{max(0.0, float(now)):.0f} left on {on.isoformat()} (cash and investments / burn per month; ignores "
            "debt, payments to come and new money)"
        )
    if report["runway_sentences"]:
        lines.append("- The company's own words on how long its cash lasts:")
        lines += [f'  - "{s}"' for s in report["runway_sentences"]]
    if report["going_concern_sentences"]:
        lines.append('- Sentences about "substantial doubt" (going concern); read them, the words can also deny it:')
        lines += [f'  - "{s}"' for s in report["going_concern_sentences"]]
    if before is not None:
        lines.append(
            f"- Against the report before it ({before['form']}, period ending {before['period_end']})"
            + (f" [{before_n}]" if before_n is not None else "")
            + ": cash and "
            f"investments then {dollars(liquid_cents(before))}; "
            + (
                "the company's sentence on its cash changed"
                if before["runway_sentences"] != report["runway_sentences"]
                else "the company's sentence on its cash is the same"
            )
            + "; "
            + (
                "a sentence about substantial doubt is new"
                if report["going_concern_sentences"] and not before["going_concern_sentences"]
                else "the sentences about substantial doubt are gone"
                if before["going_concern_sentences"] and not report["going_concern_sentences"]
                else "no change in sentences about substantial doubt"
            )
        )
    return "\n".join(lines)
