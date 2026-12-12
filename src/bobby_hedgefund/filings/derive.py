"""Streams 4 and 5, made each night from what is stored: `bobby-filings derive`. No download, no model.

Writes two dated private files, each with a list of inputs, like the linking table:

```
~/bobby-hedgefund-data/money/<date>_reports.jsonl      one line per quarterly or yearly report: cash, burn, ...
~/bobby-hedgefund-data/calendar/<date>_calendar.jsonl  every catalyst entry from filings and trial records
```

A file is written only when its content differs from the newest one. A filing that an earlier file already read
with the same version of the code is not read again: its lines are taken over (the stored file never changes).
The session preparation and the Rules fund take the newest file made before their data cut-off.
"""

from __future__ import annotations

import contextlib
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

from ..archive.sec_filings import FILINGS_SOURCE
from ..archive.store import iso, sha256_hex, utcnow
from ..session import sources
from ..trials import records as trial_records
from ..universe.inputs import InputError, Inputs
from ..universe.output import free_label, write_new
from . import catalysts, quarterly
from . import read as filings

# The version of the reading: a fingerprint of the code that reads filings, so that no line of an older reading
# is ever taken over after that code changed (nobody has to remember to raise a number).
VERSION = sha256_hex(b"".join(Path(m.__file__).read_bytes() for m in (catalysts, quarterly) if m.__file__ is not None))[
    :16
]


def _newest(folder: Path, ending: str) -> Path | None:
    files = [p for p in folder.glob(f"*_{ending}") if not p.name.startswith(".")] if folder.is_dir() else []
    return max(files, key=lambda p: sources.label_key(p, ending)) if files else None


def _version_of(path: Path, ending: str, inputs_ending: str) -> bool:
    """Was this file made by the code as it is now?"""
    head = path.with_name(path.name[: -len(ending)] + inputs_ending)
    return f"# version: {VERSION}\n" in (head.read_text(encoding="utf-8") if head.exists() else "")


def _earlier(folder: Path, ending: str, inputs_ending: str) -> dict[str, list[dict[str, Any]]]:
    """Lines of the newest file per filing, when that file was made by the code as it is now. (A file with the same
    lines made by older code is written again, so that the next night can take its lines over.)"""
    newest = _newest(folder, ending)
    if newest is None or not _version_of(newest, ending, inputs_ending):
        return {}
    out: dict[str, list[dict[str, Any]]] = {}
    for raw in newest.read_text(encoding="utf-8").splitlines():
        line = json.loads(raw)
        if line.get("accession"):
            out.setdefault(str(line["accession"]), []).append(line)
    return out


def _write(folder: Path, ending: str, inputs_ending: str, lines: list[dict[str, Any]], head: list[str]) -> str:
    text = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for x in lines)
    newest = _newest(folder, ending)
    if newest is not None and newest.read_text(encoding="utf-8") == text and _version_of(newest, ending, inputs_ending):
        return f"{ending}: the same as {newest.name}; no file written"
    listed = sorted({(str(x["sha256"]), str(x["archive_path"])) for x in lines if x.get("archive_path")})
    label = free_label(date.today(), [(folder, ending), (folder, inputs_ending)])
    body = [*head, f"# made: {iso(utcnow())}", f"# version: {VERSION}", f"# lines: {len(lines)}"]
    body.append("# files read from the archive (fingerprint, path):")
    # The list of inputs first: a result never exists without the record of what it was made from.
    write_new(folder / f"{label}_{inputs_ending}", "\n".join(body) + "\n" + "".join(f"{s}  {p}\n" for s, p in listed))
    write_new(folder / f"{label}_{ending}", text)
    return f"{ending}: {len(lines)} lines written to {folder / f'{label}_{ending}'}"


def linking_owners(linking_dir: Path) -> dict[str, list[int]]:
    """Trial number -> the companies the newest linking table links it to."""
    newest = _newest(linking_dir, "linking.csv")
    if newest is None:
        return {}

    out: dict[str, list[int]] = {}
    with newest.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for nct in (row.get("trial_numbers") or "").split():
                cik = int(row["cik"])
                if cik not in out.setdefault(nct, []):
                    out[nct].append(cik)
    return out


def derive(data_dir: Path, today: date) -> list[str]:
    inputs = Inputs(data_dir / "archive")
    money_dir, calendar_dir = data_dir / "money", data_dir / "calendar"
    old_money = _earlier(money_dir, "reports.jsonl", "reports-inputs.txt")
    old_calendar = _earlier(calendar_dir, "calendar.jsonl", "calendar-inputs.txt")
    reports: list[dict[str, Any]] = []
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    unreadable = 0
    for rec in inputs.files(FILINGS_SOURCE):
        meta = sources.record_meta(rec)
        accession, cik, form = meta.get("accession"), meta.get("cik"), str(meta.get("form") or "")
        if not accession or not isinstance(cik, int) or accession in seen:
            continue
        seen.add(accession)
        wanted_money, wanted_calendar = form in quarterly.FORMS, form in catalysts.FORMS
        if not (wanted_money or wanted_calendar):
            continue
        where = {"archive_path": rec["path"], "sha256": rec["sha256"], "cik": cik}
        read_money = wanted_money and accession not in old_money
        read_calendar = wanted_calendar and accession not in old_calendar
        if wanted_money and not read_money:
            reports += old_money[accession]
        if wanted_calendar and not read_calendar:
            entries += old_calendar[accession]
        if not (read_money or read_calendar):
            continue
        try:
            body = inputs.read(rec)
            if read_money:
                # An amendment of the cover page, or a report without tags: nothing to take (it is read again).
                with contextlib.suppress(quarterly.QuarterlyError):
                    reports.append({**quarterly.read_report(body), **where})
            if read_calendar:
                found = catalysts.from_filing(body, cik)
                # A filing without entries is noted too, so that it is not read again every night.
                entries += [{**e, **where} for e in found] or [{"accession": accession, "kind": "none", **where}]
        except (InputError, filings.FilingError):
            unreadable += 1
    # Trial records: the newest file of key facts, and the newest linking table for who owns which trial.
    facts_file = _newest(data_dir / "trial-records", "records.jsonl")
    owners = linking_owners(data_dir / "linking")
    registry: list[dict[str, Any]] = []
    head_calendar = ["# catalyst calendar: entries from filings and trial records"]
    if facts_file is not None:
        head_calendar.append(f"# trial facts from: {facts_file.name}")
        for nct, rec in trial_records.read_snapshot(facts_file).items():
            for cik in owners.get(nct, []):
                entry = catalysts.from_trial(rec, cik, today)
                if entry is not None:
                    registry.append(entry)
    calendar_lines = sorted(
        entries + registry,
        key=lambda e: (int(e["cik"]), str(e.get("first", "")), str(e.get("accession", e.get("nct")))),
    )
    out = [
        _write(
            money_dir,
            "reports.jsonl",
            "reports-inputs.txt",
            reports,
            ["# cash and burn from quarterly and yearly reports"],
        ),
        _write(calendar_dir, "calendar.jsonl", "calendar-inputs.txt", calendar_lines, head_calendar),
    ]
    if unreadable:
        out.append(f"{unreadable} stored filing(s) could not be read")
    return out


def read_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(raw) for raw in path.read_text(encoding="utf-8").splitlines()]


MONEY = ("money", "reports.jsonl", "reports-inputs.txt")
CALENDAR = ("calendar", "calendar.jsonl", "calendar-inputs.txt")


def admitted(
    data_dir: Path, which: tuple[str, str, str], times: dict[tuple[str, str], str], cutoff: Any
) -> tuple[Path | None, list[dict[str, Any]], list[str]]:
    """The newest file of `which` (MONEY or CALENDAR) that may be used at this cut-off, its lines and the notes on
    newer files that were passed over."""
    folder, ending, inputs_ending = which
    path, notes = sources.newest_admitted(data_dir / folder, ending, inputs_ending, times, cutoff)
    return path, (read_lines(path) if path is not None else []), notes


def newest_reports(lines: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    """Per company its reports, newest period first (an amendment after the report it amends)."""
    out: dict[int, list[dict[str, Any]]] = {}
    for line in sorted(lines, key=lambda x: (str(x["period_end"]), str(x["filed"]), str(x["accession"])), reverse=True):
        out.setdefault(int(line["cik"]), []).append(line)
    return out


SHORT_PERIOD_DAYS = 92  # a quarter at most: a half year or a whole year says too little about when


def calendar_dates(lines: list[dict[str, Any]], today: date, within_days: int) -> dict[int, date]:
    """For the order of deep analysis (record 0011): company -> the nearest date of a current calendar entry within
    `within_days`. A period counts at its last day (the latest the source gave), and only when it is a quarter or
    shorter; otherwise "data in 2027" would put the same companies first all year."""
    from datetime import timedelta

    horizon = today + timedelta(days=within_days)
    found: dict[int, date] = {}
    for e in catalysts.current([x for x in lines if x.get("kind") != "none"]):
        first, last = date.fromisoformat(e["first"]), date.fromisoformat(e["last"])
        if last < today or (last - first).days > SHORT_PERIOD_DAYS:
            continue
        when = last
        cik = int(e["cik"])
        if when <= horizon and (cik not in found or when < found[cik]):
            found[cik] = when
    return found
