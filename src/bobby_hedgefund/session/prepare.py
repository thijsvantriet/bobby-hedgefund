"""Build the folder of one session: copies of what the agents may read, and nothing else (docs/decisions/0003,
point 1; docs/SPEC.md section 1).

Everything in it was saved before the data cut-off, is re-checked against its fingerprint, and is listed with its
fingerprint and the time it was saved in the session's list of inputs (`inputs.jsonl`, one numbered line per
source). The agents name their sources by those numbers.

```
sessions/<date>/
  session.json            start time, data cut-off, universe file, what was counted
  inputs.jsonl            every source: its number, what it is, fingerprint, when it was saved, the link
  companies/<SEC number>/
    company.md            who it is, its line of the universe list, what is new since the last session, and
                          its earlier filings that are in the folder for reference
    numbers.md            numbers worked out by script from saved prices (private; never to be copied into text)
    trials.md             its linked trials (from the linking table), the changes in their records, and for the
                          companies that may be analysed the key facts of the trials that can still give news
    filings/<n>-<form>.txt   the new filings, and for companies that may be analysed its earlier ones, as plain text
    report.md             our own newest report on it, if there is one, with today's numbers for the filings
                          it cites
    cash.md, calendar.md  for the companies that may be analysed, are held or covered: cash and burn from its
                          quarterly reports, and its dates on our catalyst calendar (streams 4 and 5)
  screening/batch-01.md   a short digest per company with news; companies without news are not in it
  screening/no-news.txt   the companies without any new item: marked by this script, sent to no model
```

Companies that are in the universe through the XBI fund only are left out here, in one place: they get no
folder, no screening and no analysis, so they can never be covered, bought, drawn or forecast (docs/decisions/0009,
open point 2). Their names go to a private list that the log and the publish script use as a last check.
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
from collections import deque
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path
from typing import Any

from ..archive.sec_filings import FILINGS_SOURCE
from ..archive.store import iso, sha256_hex
from ..filings import catalysts as calendar_rules
from ..filings import derive, quarterly
from ..filings import read as filings
from ..funds.prices import PriceBook
from ..funds.universe import Universe
from ..funds.universe import load as load_universe
from ..log import private
from ..trials import records as trial_records
from ..universe.inputs import InputError
from ..universe.output import plain_cell, write_new
from . import plaintext, select, sources

BATCH = 25  # companies per screening file
MAX_FILING_TEXT = 2_000_000  # characters of one filing that are copied; the saved file itself is never cut
BIG_MOVE = Fraction(15, 100)  # a move of the share since the last session that counts as an item by itself
# A filing saved since the last session is news only when it was also filed around then. One that was filed long
# before and fetched late (the first big download, a gap that was filled) is not: it stays in the archive.
LATE_FILING_DAYS = 3
HOLDER_FORMS = ("3", "4", "5", "SC 13D", "SC 13G", "SCHEDULE 13D", "SCHEDULE 13G")  # filed by an owner of shares
INSIDER_FORMS = ("3", "4", "5")
# Earlier filings (pilot, 2026-11-23 to 27): an analyst could not cite the filings behind our own earlier report,
# and the quarterly reports of the first big download were never shown. For a company that may be analysed today,
# its filings of this many days before the cut-off are in its folder too, marked as earlier, never as news.
EARLIER_DAYS = 90
READERS, READ_AHEAD = 3, 8  # files unpacked at the same time, and how many ahead
EARLIER_MOST = 30  # per company; event and periodic reports go before insider trades, newest first
# Trial records (pilot report 2026-12, proposal 1): for a company that may be analysed, or is held or covered,
# the key facts of the newest saved copy of its trials that can still give news, each with its own number.
TRIAL_FACTS_MOST = 25  # per company; late phases and the nearest main completion date first
# Columns of the universe list that say nothing about a price and nothing about the XBI fund's holdings.
UNIVERSE_SHOWN = (
    ("exchanges", "exchange"),
    ("sic", "industry code (SIC)"),
    ("filer_type", "kind of filer"),
    ("former_names", "former names"),
)
HOLDER_NOTE = (
    "NOTE: this company filed this as a holder of ANOTHER company's shares. It says nothing about this company's "
    "own shares or insiders."
)
NOT_NAMED = "[a company that is not named]"
MAX_VALUE = 300  # characters of one value of a trial record in a digest line
TEXT_EXHIBITS = ("EX-99",)  # press releases and presentations; other exhibits stay in the saved file
SKIPPED_TYPES = ("GRAPHIC", "ZIP", "EXCEL", "XML", "JSON", "PDF")
CHANGE_FIELDS = {
    "overall_status": "overall status",
    "why_stopped": "why stopped",
    "start_date": "start date",
    "primary_completion_date": "primary completion date",
    "completion_date": "completion date",
    "phases": "phases",
    "enrollment": "number of patients",
    "primary_outcomes": "primary outcomes",
    "lead_sponsor": "lead sponsor",
    "has_results": "has results",
    "results_first_posted": "results first posted",
}


class PrepareError(Exception):
    pass


@dataclass
class Item:
    """One new thing about a company, with the number of its source in the list of inputs."""

    n: int
    kind: str  # "filing", "insider trades", "trial change" or "price move"
    line: str  # one line for the screening digest
    results_news: bool = False  # an event report that announces results: the results reader looks at it


@dataclass
class Prepared:
    folder: Path
    session_day: date
    cutoff: datetime
    since: datetime
    universe: Universe
    companies: list[int] = field(default_factory=list)
    items: dict[int, list[Item]] = field(default_factory=dict)
    counts: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    inputs_sha256: str = ""


class Inputs:
    """The numbered list of everything the session folder was made from."""

    def __init__(self) -> None:
        self.lines: list[dict[str, Any]] = []

    def add(self, **fields: Any) -> int:
        n = len(self.lines) + 1
        self.lines.append({"n": n, **fields})
        return n

    def text(self) -> str:
        return "".join(json.dumps(line, sort_keys=True, ensure_ascii=True) + "\n" for line in self.lines)


def filing_link(cik: int, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.htm"


def trial_link(nct: str) -> str:
    return f"https://clinicaltrials.gov/study/{nct}"


def filing_text(body: bytes, head: filings.Header, holder: bool = False) -> str:
    """The readable part of a filing: the form itself and its press releases, as plain text."""
    out = [
        f"SEC filing {head.accession}",
        f"Kind: {head.form}    Filed: {head.filed.isoformat()}"
        + (f"    Period: {head.period.isoformat()}" if head.period else ""),
    ]
    if head.names:
        out.append("Parties: " + "; ".join(f"{role}: {name}" for role, name in head.names))
    if holder:
        out.append(HOLDER_NOTE)
    if head.items:
        out.append("Items: " + "; ".join(head.items))
    out.append("")
    if head.form.split("/")[0] == "4":
        try:
            trades = filings.insider_trades(body)
        except filings.FilingError:
            out.append("The lines of this insider filing could not be read; see the filing itself.")
            return "\n".join(out) + "\n"
        out.append("Insider trades reported (who, role, what, day, code, shares, price, shares held afterwards):")
        for t in trades:
            what = "acquired" if t.acquired else "disposed of" if t.acquired is False else "?"
            shares = t.shares if t.shares is not None else "?"
            price = t.price if t.price is not None else "?"
            after = t.shares_after if t.shares_after is not None else "?"
            kind = " [option or other derivative]" if t.derivative else ""
            who = f"{t.owner} ({', '.join(t.roles) or 'role not given'})"
            out.append(
                f"- {who}: {t.security}, {t.day or 'no day'}, code {t.code}, {what} {shares} at {price}, "
                f"held afterwards {after}{kind}"
            )
        return "\n".join(out) + "\n"
    used = 0
    for doc in filings.documents(body):
        kind = doc.type.upper()
        main = kind.split("/")[0] == head.form.split("/")[0]
        if not (main or kind.startswith(TEXT_EXHIBITS)) or kind in SKIPPED_TYPES or plaintext.is_binary(doc.text):
            continue
        text = plaintext.to_text(doc.text)
        room = MAX_FILING_TEXT - used
        out.append(f"===== document: {doc.type} {doc.description or doc.filename} =====")
        if len(text) > room:
            out.append(text[: max(room, 0)])
            out.append("[cut here: the saved filing is longer than what is copied for a session]")
            break
        out.append(text)
        used += len(text)
    return "\n".join(out) + "\n"


def _plain(name: str) -> str:
    return "".join(c for c in name.lower() if c.isalnum())


def is_holder_filing(head: filings.Header, company_name: str) -> bool:
    """A company's own list of filings also holds what it files as an owner of ANOTHER company's shares (an
    insider trade, a holding above 5%). Such a filing says nothing about the company itself."""
    form = head.form.upper().split("/")[0]
    if form not in HOLDER_FORMS:
        return False
    about = [name for role, name in head.names if role in ("issuer", "subject company")]
    ours = _plain(company_name)
    return bool(about) and not any(
        _plain(name) == ours or ours in _plain(name) or _plain(name) in ours for name in about
    )


def is_insider_form(form: Any) -> bool:
    return str(form or "").upper().split("/")[0] in INSIDER_FORMS


def announces_results(head: filings.Header) -> bool:
    """An event report with a press release or a "Regulation FD" or "other events" item: where trial results
    are announced. The results reader decides whether it really is one."""
    if head.form.split("/")[0] != "8-K":
        return False
    text = " ".join(head.items).lower()
    return any(word in text for word in ("regulation fd", "other events", "results of operations"))


def read_linking(path: Path) -> dict[str, list[int]]:
    """The linking table: trial number -> the companies it belongs to."""
    out: dict[str, list[int]] = {}
    for cik, rows in read_linking_rows(path).items():
        for row in rows:
            for nct in row["trial_numbers"].split():
                out.setdefault(nct, []).append(cik)
    return out


def read_linking_rows(path: Path) -> dict[int, list[dict[str, str]]]:
    """The linking table per company: its sponsor names in the registry and the trials under each."""
    out: dict[int, list[dict[str, str]]] = {}
    try:
        for row in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"), newline="")):
            plain = {key: plain_cell(row.get(key) or "") for key in ("sponsor_name", "relation", "as_lead")}
            plain["trial_numbers"] = plain_cell(row["trial_numbers"])
            out.setdefault(int(row["cik"]), []).append(plain)
    except (KeyError, ValueError, UnicodeDecodeError) as exc:
        raise PrepareError(f"{path.name} is not a linking table ({type(exc).__name__})") from exc
    return out


def universe_rows(path: Path) -> dict[int, dict[str, str]]:
    """The universe list, line by line, for the slices in the company folders. Read from the same file whose
    fingerprint is in the list of inputs."""
    try:
        rows = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"), newline=""))
        return {int(row["cik"]): {k: plain_cell(v or "") for k, v in row.items() if k} for row in rows}
    except (KeyError, ValueError, UnicodeDecodeError) as exc:
        raise PrepareError(f"{path.name} is not a universe file ({type(exc).__name__})") from exc


def universe_line(row: dict[str, str], n: int) -> str:
    """The company's own line of the universe list, without prices and without the XBI fund."""
    parts = [f"{label}: {row[key]}" for key, label in UNIVERSE_SHOWN if row.get(key)]
    if row.get("shares", "").isdigit():
        source = f", {row['shares_source']}" if row.get("shares_source") else ""
        as_of = f" as of {row['shares_as_of']}" if row.get("shares_as_of") else ""
        note = f"; note: {row['shares_note']}" if row.get("shares_note") else ""  # our own build's words
        parts.append(f"shares outstanding: {int(row['shares']):,}{as_of} (from the SEC{source}{note})")
    return f"- Universe list [{n}]: " + ("; ".join(parts) if parts else "in the universe") + "."


def linked_trials_text(rows: list[dict[str, str]], n: int) -> str:
    """The company's lines of the linking table: under which sponsor names its trials are registered."""
    if not rows:
        return f"Linking table [{n}]: no trials are linked to this company.\n"
    out = [f"Linking table [{n}]: its trials in the registry (ClinicalTrials.gov), by sponsor name."]
    for row in rows:
        trials = row["trial_numbers"].split()
        relation = "" if row["relation"] in ("", "yes") else f" ({row['relation']})"
        lead = f", {row['as_lead']} as lead sponsor" if row["as_lead"] else ""
        out.append(f"- {row['sponsor_name']}{relation}: {len(trials)} trial(s){lead}")
        out += [f"  - {nct}: {trial_link(nct)}" for nct in trials]
    out.append("The records themselves are not in the folder; their changes since the last session are listed above.")
    return "\n".join(out) + "\n"


def _value(value: Any) -> str:
    if isinstance(value, dict) and "date" in value:
        text = f"{value['date']} ({str(value.get('type', '')).lower() or 'no type'})"
    elif isinstance(value, list):
        text = "; ".join(_value(v) for v in value) or "none"
    elif isinstance(value, dict):
        text = ", ".join(f"{k}: {v}" for k, v in value.items())
    else:
        text = "none" if value is None else str(value)
    # Text from a registry record: on one line, and without square brackets, which here mean "source number".
    text = " ".join(text.split()).replace("[", "(").replace("]", ")")
    return text if len(text) <= MAX_VALUE else text[:MAX_VALUE] + " ..."


def change_line(change: dict[str, Any]) -> str:
    name = CHANGE_FIELDS.get(str(change.get("field")), _value(change.get("field")))
    moved = f" (moved {change['moved_days']} days)" if isinstance(change.get("moved_days"), int) else ""
    old, new = _value(change.get("old")), _value(change.get("new"))
    return f"trial {_value(change.get('nct'))}: {name} changed from {old} to {new}{moved}"


def pct(change: Fraction) -> str:
    sign = "+" if change >= 0 else "-"
    return f"{sign}{abs(float(change)) * 100:.1f}%"


def write_private_names(path: Path, hidden: list[Any], *, newer: bool = True) -> int:
    """The private list of companies that may not be named in public. It only ever grows: a company that was on it
    stays on it, names that were added by hand (a fourth column) are kept, and so is a name or ticker a company had
    before. `newer`: is `hidden` the newest there is? If not, what the list says already stays the name, and the
    other one is kept as an extra name. Returns how many companies it holds."""
    known: dict[int, private.PrivateCompany] = {}
    if path.exists():
        known = {c.cik: c for c in private.load(path)}
    for company in hidden:
        earlier = known.get(company.cik)
        main, other = (company, earlier) if newer or earlier is None else (earlier, company)
        more = [*getattr(main, "aliases", ()), *getattr(other, "aliases", ())]
        if other is not None and other.name != main.name:
            more += private.short_names(other.name)  # an extra name counts only as it stands: so its short forms too
        # As an extra name a ticker counts wherever it stands, so not one that is also an ordinary word.
        if other is not None and len(other.ticker) >= 3 and other.ticker not in private.COMMON_TOKENS:
            more += [other.ticker] if other.ticker != main.ticker else []
        known[company.cik] = private.PrivateCompany(company.cik, main.ticker, main.name, tuple(dict.fromkeys(more)))
    lines = [
        "# Companies that may not be named in public (docs/decisions/0006). Written by the session preparation;",
        "# it only grows. A fourth column, added by hand, may give more names of a company, separated by |.",
    ]
    for cik in sorted(known):
        c = known[cik]
        lines.append("\t".join([str(c.cik), c.ticker, c.name, *(["|".join(c.aliases)] if c.aliases else [])]))
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(f".{path.name}-{os.getpid()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, ("\n".join(lines) + "\n").encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    tmp.replace(path)
    return len(known)


def shown_before(sessions: Path, session_day: date) -> set[tuple[str, ...]]:
    """What earlier sessions were shown already: every filing and every change in a trial record in their lists
    of inputs. What is "new" is what no earlier session saw, not what happens to carry a later time."""
    seen: set[tuple[str, ...]] = set()
    for folder in sorted(sessions.iterdir()) if sessions.is_dir() else []:
        if (
            folder.name.startswith(".")
            or folder.name >= session_day.isoformat()
            or not (folder / "session.json").exists()
        ):
            continue
        for raw in (folder / "inputs.jsonl").read_text(encoding="utf-8").splitlines():
            line = json.loads(raw)
            if line.get("kind") == "sec filing":
                seen.add(("filing", str(line.get("accession"))))
            elif line.get("kind") == "trial record":
                seen.add(("trial", str(line.get("nct")), str(line.get("field")), str(line.get("archive_path"))))
    return seen


def prepare(
    *,
    data_dir: Path,
    mode_root: Path,
    session_day: date,
    start_time: datetime,
    cutoff: datetime,
    since: datetime,
    held: set[int] | None = None,
    catalysts: dict[int, date] | None = None,
    last_report: dict[int, date] | None = None,
) -> Prepared:
    """Build the session folder. Refuses when it exists already: a session folder is made once. It is built
    under another name and gets its own name in one step at the very end, so a half-built folder never counts.
    `held`: what the funds hold. `catalysts` and `last_report`: what the order of deep analysis uses besides the
    news (docs/SPEC.md section 1), so that every company it can reach today gets its earlier filings."""
    for when in (start_time, cutoff, since):
        if when.tzinfo is None:
            raise PrepareError("a time without a time zone cannot be used as a cut-off")
    if since >= cutoff:
        raise PrepareError("the last session's cut-off must lie before this one's")
    sessions = mode_root / "sessions"
    final = sessions / session_day.isoformat()
    if final.exists():
        raise PrepareError(f"the session folder of {session_day} exists already; it is made once and never changed")
    for left in sorted(sessions.glob(f".{session_day.isoformat()}.partial-*")) if sessions.is_dir() else []:
        if left.is_dir() and not left.is_symlink():
            shutil.rmtree(left)  # left by a preparation that stopped half-way; nothing ever read it
    folder = sessions / f".{session_day.isoformat()}.partial-{os.getpid()}"
    archive_root, prices_root = data_dir / "archive", data_dir / "prices"
    times = sources.stored_times(archive_root, prices_root)
    first_stored: dict[str, str] = {}
    for (path_, _sha), ts in times.items():
        if path_ not in first_stored or ts < first_stored[path_]:
            first_stored[path_] = ts
    notes: list[str] = []
    universe_path, passed = sources.newest_admitted(
        data_dir / "universe", "universe.csv", "universe-inputs.txt", times, cutoff
    )
    notes += passed
    if universe_path is None:
        raise PrepareError("no universe file may be used at this cut-off: " + ("; ".join(passed) or "there is none"))
    universe = load_universe(universe_path)
    rows_of = universe_rows(universe_path)
    hidden = sorted((c for c in universe.companies.values() if c.xbi_only), key=lambda c: c.cik)
    if not hidden:
        notes.append(
            "this universe file marks no company as in through the XBI fund only; check its 'door' column before "
            "anything is published"
        )
    listed = write_private_names(mode_root / private.FILE, hidden)
    names = private.PrivateNames(private.load(mode_root / private.FILE))
    companies = sorted(universe.buyable() - {c.cik for c in names.companies})
    done = Prepared(final, session_day, cutoff, since, universe, companies)
    done.notes = notes
    inputs = Inputs()
    # The whole list is not in the folder: it names companies that may not be named and holds prices. Each
    # company's own line is in its folder (pilot, 2026-11-27: agents looked for a file that was not there).
    n_universe = inputs.add(
        kind="universe",
        name=universe.file,
        sha256=universe.sha256,
        made_before_cutoff=True,
        in_folder="not as a file: each company's own line is in companies/<number>/company.md",
    )
    archive = sources.before(archive_root, cutoff)
    items: dict[int, list[Item]] = {cik: [] for cik in companies}
    files: dict[int, list[tuple[str, str]]] = {cik: [] for cik in companies}  # (file name, text)
    wanted = set(companies)
    earlier = shown_before(sessions, session_day)
    veiled = 0

    def veil(text: str) -> str:
        """Take the names of companies that may not be named out of a text the agents will read."""
        nonlocal veiled
        spans = names.spans(text)
        if not spans:
            return text
        out, at = [], 0
        for start, end, _ in spans:
            if start < at:
                continue
            out += [text[at:start], NOT_NAMED]
            at = end
            veiled += 1
        return "".join(out) + text[at:]

    def add_filing(
        rec: dict[str, Any], cik: int, earlier_one: bool, read: Callable[[], bytes] | None = None
    ) -> tuple[int, filings.Header, bool] | None:
        """One filing into the list of inputs and the company's folder: its number, header and whether the
        company filed it as a holder of another. None when it cannot be read."""
        try:
            body = read() if read else archive.read(rec)
            head = filings.header(body)
            holder = is_holder_filing(head, universe.companies[cik].name)
            text = veil(filing_text(body, head, holder))
        except (InputError, filings.FilingError) as exc:
            done.notes.append(f"a filing of company {cik} could not be read ({type(exc).__name__}); left out")
            return None
        form = "".join(c if c.isalnum() else "-" for c in head.form)[:20]
        n = inputs.add(
            kind="sec filing",
            cik=cik,
            accession=head.accession,
            form=head.form,
            date=head.filed.isoformat(),
            link=filing_link(cik, head.accession),
            source="SEC filing " + head.form,
            archive_path=rec["path"],
            sha256=rec["sha256"],
            stored=first_stored.get(str(rec["path"]), rec["ts"]),
            file=f"companies/{cik}/filings/{len(inputs.lines) + 1:04d}-{form}.txt",
            **({"earlier": True} if earlier_one else {}),
        )
        files[cik].append((f"filings/{n:04d}-{form}.txt", text))
        return n, head, holder

    # 1. new SEC filings: saved before the cut-off, filed around the last session, and shown to no earlier one.
    # The others are kept aside: for a company that may be analysed they come in as earlier filings (step 4).
    seen: set[str] = set()
    old = unreadable = shown = 0
    passed_over: dict[int, list[tuple[str, dict[str, Any]]]] = {cik: [] for cik in companies}  # (filed, record)
    earliest_filed = (since.date() - timedelta(days=LATE_FILING_DAYS)).isoformat()
    for rec in archive.files(FILINGS_SOURCE):
        meta = sources.record_meta(rec)
        accession, cik = meta.get("accession"), meta.get("cik")
        if not accession or cik not in wanted or accession in seen:
            continue
        seen.add(accession)
        if ("filing", str(accession)) in earlier:
            shown += 1
            passed_over[cik].append((str(meta.get("filed") or ""), rec))
            continue
        if str(meta.get("filed") or "9999") < earliest_filed:
            old += 1
            passed_over[cik].append((str(meta.get("filed") or ""), rec))
            continue
        added = add_filing(rec, cik, False)
        if added is None:
            unreadable += 1
            continue
        n, head, holder = added
        if holder:
            line = f"[{n}] {head.form} filed {head.filed.isoformat()}: filed by this company as a holder of another"
            items[cik].append(Item(n, "holder filing", line))
            continue
        about = f"; items: {'; '.join(head.items)}" if head.items else ""
        kind = "insider trades" if head.form.split("/")[0] == "4" else "filing"
        items[cik].append(
            Item(n, kind, f"[{n}] {head.form} filed {head.filed.isoformat()}{about}", announces_results(head))
        )
    done.counts["filings"] = len(seen) - shown - old - unreadable
    done.counts["filings_saved_late_and_left_out"] = old

    # 2. changes in trial records, through the linking table once the owner's check has made one
    linking_path, passed = sources.newest_admitted(
        data_dir / "linking", "linking.csv", "linking-inputs.txt", times, cutoff
    )
    done.notes += passed
    linking = read_linking(linking_path) if linking_path is not None else None
    linked_rows = read_linking_rows(linking_path) if linking_path is not None else {}
    n_linking = 0
    if linking_path is not None:
        n_linking = inputs.add(
            kind="linking table",
            name=linking_path.name,
            sha256=sha256_hex(linking_path.read_bytes()),
            in_folder="not as a file: each company's own lines are in companies/<number>/trials.md",
        )
    facts_path, passed = sources.newest_admitted(
        data_dir / "trial-records", "records.jsonl", "records-inputs.txt", times, cutoff
    )
    done.notes += passed
    trial_facts = trial_records.read_snapshot(facts_path) if facts_path is not None else {}
    if facts_path is None and linking_path is not None:
        done.notes.append("no file of trial facts may be used at this cut-off: the trial files list numbers only")
    money_path, money_lines, passed = derive.admitted(data_dir, derive.MONEY, times, cutoff)
    done.notes += passed
    calendar_path, calendar_lines, passed = derive.admitted(data_dir, derive.CALENDAR, times, cutoff)
    done.notes += passed
    if money_path is None or calendar_path is None:
        done.notes.append("no file of cash figures or of catalyst dates may be used at this cut-off")
    reports_of = derive.newest_reports(money_lines)
    calendar_now = [e for e in calendar_rules.current([x for x in calendar_lines if x.get("kind") != "none"])]
    from_calendar = {  # never a company that may not be named (the XBI-only ones)
        cik: when
        for cik, when in derive.calendar_dates(calendar_lines, cutoff.date(), select.CATALYST_DAYS).items()
        if cik in wanted
    }
    upper = iso(cutoff)
    earliest_change = iso(since - timedelta(days=LATE_FILING_DAYS))
    changes = unlinked = distrusted = 0
    sha_of = {path_: sha for (path_, sha) in times}
    folder_changes = data_dir / "trial-changes"
    for path in sorted(folder_changes.glob("*_changes.jsonl")) if folder_changes.is_dir() else []:
        for raw in path.read_text(encoding="utf-8").splitlines():
            try:
                change = json.loads(raw)
                saved, new_file = str(change["new_saved"]), str(change["new_file"])
                nct, field_ = str(change["nct"]), str(change["field"])
            except (ValueError, KeyError, TypeError):
                done.notes.append(f"a line of {path.name} could not be read; left out")
                continue
            if not (earliest_change < saved < upper) or ("trial", nct, field_, new_file) in earlier:
                continue
            # The line's own time is not taken on trust: the page it names must be in the saved-files list,
            # saved at that time, before the cut-off.
            if first_stored.get(new_file) != saved:
                distrusted += 1
                continue
            changes += 1
            owners = [c for c in (linking or {}).get(nct, []) if c in wanted]
            if not owners:
                unlinked += 1
                continue
            for cik in owners:
                n = inputs.add(
                    kind="trial record",
                    cik=cik,
                    nct=nct,
                    field=field_,
                    date=change.get("new_posted"),
                    link=trial_link(nct),
                    source="ClinicalTrials.gov record " + nct,
                    archive_path=new_file,
                    sha256=sha_of.get(new_file, ""),
                    stored=saved,
                )
                items[cik].append(Item(n, "trial change", veil(f"[{n}] {change_line(change)}")))
    done.counts |= {"trial_changes": changes, "trial_changes_not_linked": unlinked}
    done.counts["linking_table"] = linking is not None
    if distrusted:
        done.notes.append(
            f"{distrusted} trial change(s) name a page that the saved-files list does not confirm; left out"
        )

    # 3. numbers from saved prices (private)
    numbers: dict[int, list[str]] = {}
    prices = PriceBook(prices_root, cutoff)
    days = prices.days()
    if days:
        last = days[-1]
        # "Since the last session": against the newest price day that session could see, not against the
        # calendar. The final copy of a day arrives a day or two later, so the two differ.
        then_days = PriceBook(prices_root, since).days()
        seen_then = then_days if then_days and then_days[-1] < last else []  # no newer price day: nothing moved
        refs = {"1 trading day": 1, "5 trading days": 5, "20 trading days": 20, "60 trading days": 60}
        used_days = {
            last,
            *([seen_then[-1]] if seen_then else []),
            *(days[-1 - b] for b in refs.values() if len(days) > b),
        }
        number_of = {
            d: inputs.add(
                kind="prices",
                day=d.isoformat(),
                sha256=prices.sha256(d),
                copy="final",
                source="our own numbers from saved prices (private)",
            )
            for d in sorted(used_days, reverse=True)
        }
        n_last = number_of[last]

        def split_since(ticker: str, as_of: str, upto: date) -> bool:
            """A share split after the share count was taken makes count times price wrong; in doubt, yes."""
            try:
                splits = prices.splits()
            except Exception:  # no list of splits: the count cannot be trusted against today's price
                return True
            return any(sp.ticker == ticker and as_of < sp.day.isoformat() <= upto.isoformat() for sp in splits)

        for cik in companies:
            company = universe.companies[cik]
            now = prices.close(company.ticker, last)
            lines = [f"Numbers worked out by script from saved prices, as of the close of {last} [{n_last}]."]
            lines.append("PRIVATE: none of these may be written into a forecast, a thesis or a reason.")
            if now is None:
                lines.append(f"No closing price on {last}.")
                numbers[cik] = lines
                continue
            lines.append(f"Last closing price: {float(now):.2f}")
            if company.market_value is not None:
                lines.append(f"Market value at the last universe run: about ${company.market_value / 1e6:,.0f} million")
            shares = rows_of.get(cik, {}).get("shares", "")
            as_of = rows_of.get(cik, {}).get("shares_as_of") or ""
            if shares.isdigit() and int(shares) > 0 and split_since(company.ticker, as_of, last):
                lines.append("Market value now: not worked out: the shares were split since the share count")
            elif shares.isdigit() and int(shares) > 0:
                as_of = as_of or "the universe run"
                value = int(shares) * now / 1_000_000
                lines.append(
                    f"Market value now: about ${float(value):,.0f} million (last close [{n_last}] times the shares "
                    f"on the universe list [{n_universe}], as of {as_of})"
                )
            for label, back in refs.items():
                if len(days) > back:
                    then = prices.close(company.ticker, days[-1 - back])
                    if then:
                        lines.append(f"Change over {label}: {pct(now / then - 1)}")
            if seen_then:
                then = prices.close(company.ticker, seen_then[-1])
                if then:
                    move = now / then - 1
                    lines.append(f"Change since the prices the last session saw ({seen_then[-1]}): {pct(move)}")
                    if abs(move) >= BIG_MOVE:
                        line = f"[{n_last}] the share moved {pct(move)} since the prices the last session saw"
                        items[cik].append(Item(n_last, "price move", line))
            numbers[cik] = lines
        done.counts["price_day"] = last.isoformat()
    else:
        done.notes.append("no price file was stored before the cut-off: the numbers from prices are missing")

    # Who is "news": a filing a company made as a holder of another company is in its folder, but does not by
    # itself send the company to the screening.
    with_news = [cik for cik in companies if any(item.kind != "holder filing" for item in items[cik])]

    # 4. earlier filings, for the companies that may be analysed today: news, a holding, or one the order of deep
    # analysis can reach without news. Not for every company with a report: in time that is all of them.
    reports = mode_root / "reports"
    report_of = {cik: newest_report(reports / str(cik), session_day) for cik in companies}
    cited = {cik: report_sources(sessions, path, cik) for cik, path in report_of.items() if path is not None}
    reachable = select.deep_order(
        universe=wanted,
        held_with_news=set(),
        flagged=[],
        catalysts=select.merge(catalysts or {}, from_calendar),
        last_report=last_report or {},
        limit=len(select.merge(catalysts or {}, from_calendar)) + select.MOST,
    )
    may_be_analysed = (set(with_news) | set(held or ()) | {cik for cik, _ in reachable}) & wanted
    earliest_earlier = (cutoff.date() - timedelta(days=EARLIER_DAYS)).isoformat()
    earlier_lines: dict[int, list[str]] = {cik: [] for cik in companies}
    today_n: dict[int, dict[str, int]] = {cik: {} for cik in companies}  # accession -> today's number
    for line in inputs.lines:
        if line["kind"] == "sec filing":
            today_n[line["cik"]][line["accession"]] = line["n"]
    jobs: list[tuple[int, dict[str, Any]]] = []
    for cik in sorted(may_be_analysed):
        wanted_back = set(cited.get(cik, {}))
        chosen_ones = [
            (filed, rec)
            for filed, rec in passed_over[cik]
            if filed >= earliest_earlier or sources.record_meta(rec).get("accession") in wanted_back
        ]
        newest = sorted(chosen_ones, key=lambda pair: pair[0], reverse=True)
        # Event and periodic reports first, insider trades after them; newest first within each (a stable sort).
        ranked = sorted(newest, key=lambda pair: is_insider_form(sources.record_meta(pair[1]).get("form")))
        jobs += [(cik, rec) for _filed, rec in ranked[:EARLIER_MOST]]
    # Unpacking and checking the stored files takes most of the time and can be done side by side: a few files ahead
    # of the one that is handled, never all of them (they are megabytes each). The order of handling stays the same.
    with ThreadPoolExecutor(READERS) as pool:
        ahead: deque[Future[bytes]] = deque()
        for i, (cik, rec) in enumerate(jobs):
            while len(ahead) < READ_AHEAD and i + len(ahead) < len(jobs):
                ahead.append(pool.submit(archive.read, jobs[i + len(ahead)][1]))
            added = add_filing(rec, cik, True, ahead.popleft().result)
            if added is None:  # noted by add_filing
                continue
            n, head, holder = added
            today_n[cik][head.accession] = n
            about = f"; items: {'; '.join(head.items)}" if head.items else ""
            mark = ": filed by this company as a holder of another" if holder else about
            earlier_lines[cik].append(f"[{n}] {head.form} filed {head.filed.isoformat()}{mark}")
    for cik in sorted(may_be_analysed):
        earlier_lines[cik].sort(key=lambda text: text.split(" filed ")[1][:10], reverse=True)
    done.counts["earlier_filings"] = sum(map(len, earlier_lines.values()))

    # 5. the files
    with_facts = (may_be_analysed | {cik for cik, path in report_of.items() if path is not None}) & wanted
    facts_shown = facts_left_out = 0
    trial_n: dict[tuple[int, str, str], int] = {}  # (company, trial, copy) -> its number in the list of inputs

    def trial_reference(cik: int, e: dict[str, Any]) -> int | None:
        """The number of the trial record copy a calendar date was read from: the copy shown in trials.md when it is
        the same one, else a line of its own. None when that copy was not saved before the cut-off."""
        key = (cik, str(e["nct"]), str(e.get("sha256")))
        if key in trial_n:
            return trial_n[key]
        stored = first_stored.get(str(e.get("archive_path")))
        if stored is None or stored >= upper:
            return None
        n = inputs.add(
            kind="trial record copy",
            cik=cik,
            nct=e["nct"],
            date=e.get("record_posted") or None,
            link=trial_link(e["nct"]),
            source="ClinicalTrials.gov record " + str(e["nct"]),
            archive_path=e.get("archive_path"),
            sha256=e.get("sha256"),
            stored=stored,
        )
        trial_n[key] = n
        return n

    def reference(cik: int, line: dict[str, Any]) -> int | None:
        """The number of a filing behind a figure or a date: its own number when it is in the folder today, or
        a line of its own. None when the stored file was not saved before the cut-off."""
        accession = str(line["accession"])
        if accession in today_n[cik]:
            return today_n[cik][accession]
        stored = first_stored.get(str(line.get("archive_path")))
        if stored is None or stored >= upper:
            return None
        n = inputs.add(
            kind="sec filing (figures)",
            cik=cik,
            accession=accession,
            form=line.get("form"),
            date=line.get("filed"),
            link=filing_link(cik, accession),
            source=f"SEC filing {line.get('form')} (figures and sentences shown by our script)",
            archive_path=line.get("archive_path"),
            sha256=line.get("sha256"),
            stored=stored,
            in_folder=f"not as a file: what is used is in companies/{cik}/cash.md or calendar.md",
        )
        today_n[cik][accession] = n
        return n

    def cash_text(cik: int) -> str:
        found = reports_of.get(cik, [])
        if not found:
            return "No quarterly or yearly report with tagged figures is stored for this company yet.\n"
        head = [
            "# Cash and burn",
            "Worked out by script from the tagged figures of the company's own reports (stream 4). Our own numbers: "
            "they may be used in a forecast or a thesis, with the report's number.",
            "",
        ]
        n = reference(cik, found[0])
        if n is None:
            return "No quarterly or yearly report with tagged figures may be used for this company today.\n"
        before = found[1] if len(found) > 1 else None
        before_n = reference(cik, before) if before is not None else None
        head.append(quarterly.block(found[0], n, cutoff.date(), before if before_n is not None else None, before_n))
        return "\n".join(head) + "\n"

    def calendar_text(cik: int) -> str:
        today = cutoff.date()
        mine = [e for e in calendar_now if int(e["cik"]) == cik and e["last"] >= today.isoformat()]
        out = [
            "# Our catalyst calendar",
            "Dates taken by script from the company's filings and from the trial registry (stream 5), as the source "
            "said them: not a forecast of ours. A period is shown as its first and last day. For each kind only the "
            "newest filing that names such dates counts; an older one is replaced.",
            "",
        ]
        if not mine:
            return "\n".join([*out, "No date on our calendar for this company.", ""])
        for e in sorted(mine, key=lambda e: (e["first"], e["kind"])):
            when = e["first"] if e["first"] == e["last"] else f"{e['first']} to {e['last']}"
            if e["kind"] == "final-phase trial":
                n = trial_reference(cik, e)
                if n is None:
                    continue
                cite = f" [{n}]"
                size = f", {e['patients']} patients" if e.get("patients") else ""
                kind_of_date = f" ({e['date_type']})" if e.get("date_type") else ""
                out.append(
                    f"- {when}{kind_of_date}: main completion of the final-phase trial {e['nct']}{cite} "
                    f"(registry{size}): {e.get('title', '')}"
                )
                continue
            n = reference(cik, e)
            if n is None:
                continue
            label = "FDA decision date" if e["kind"] == "fda decision" else "data expected (company guidance)"
            out.append(f'- {when}: {label}, from the {e["form"]} filed {e["filed"]} [{n}]: "{e["sentence"]}"')
        return "\n".join(out) + "\n"

    def facts_text(cik: int) -> str:
        """The key facts of the company's trials that can still give news, each a source of its own."""
        nonlocal facts_shown, facts_left_out
        numbers_of = [nct for row in linked_rows.get(cik, []) for nct in row["trial_numbers"].split()]
        found = []
        for nct in dict.fromkeys(numbers_of):
            rec = trial_facts.get(nct)
            if rec is None or not trial_records.is_current(rec, cutoff.date().isoformat()):
                continue
            # The file's own time is not taken on trust: the page must be in the saved-files list, before the
            # cut-off.
            stored = first_stored.get(str(rec.get("archive_path")))
            if stored is None or stored >= upper or (str(rec.get("archive_path")), str(rec.get("sha256"))) not in times:
                facts_left_out += 1
                continue
            found.append((rec, stored))
        found.sort(key=lambda pair: trial_records.rank(pair[0]))
        if not found:
            return ""
        out = [
            "",
            "## Key facts of its trials that can still give news",
            "Running trials, and trials whose main completion date lies in the last two years or later. From the "
            "newest copy of each record saved before the data cut-off; source: ClinicalTrials.gov (U.S. National "
            "Library of Medicine), as posted on the date given. The headings and the order are ours; the titles, "
            "goals and summaries are the registry's own words, cut to length.",
        ]
        for rec, stored in found[:TRIAL_FACTS_MOST]:
            n = inputs.add(
                kind="trial record copy",
                cik=cik,
                nct=rec["nct"],
                date=rec.get("last_update_posted") or None,
                link=trial_link(rec["nct"]),
                source="ClinicalTrials.gov record " + rec["nct"],
                archive_path=rec["archive_path"],
                sha256=rec["sha256"],
                stored=stored,
            )
            out += ["", trial_records.block(rec, n)]
            trial_n[(cik, rec["nct"], rec["sha256"])] = n
            facts_shown += 1
        if len(found) > TRIAL_FACTS_MOST:
            rest = [rec["nct"] for rec, _ in found[TRIAL_FACTS_MOST:]]
            out += ["", f"{len(rest)} more such trial(s), not shown here (in the list below): {', '.join(rest)}"]
        return "\n".join(out) + "\n"

    for cik in companies:
        company = universe.companies[cik]
        base = folder / "companies" / str(cik)
        new = items[cik]
        lines = [
            f"# {company.name}",
            f"Ticker: {company.ticker}    SEC company number: {cik}",
            universe_line(rows_of.get(cik, {}), n_universe),
            "",
            f"## New since the last session ({iso(since)}), saved before the data cut-off ({iso(cutoff)})",
        ]
        lines += [f"- {item.line}" for item in new] or ["- nothing new"]
        if earlier_lines[cik]:
            lines += [
                "",
                f"## Earlier filings, for reference (not news today; filed in the {EARLIER_DAYS} days before the "
                "cut-off, or cited by our last report)",
                *[f"- {line}" for line in earlier_lines[cik]],
            ]
        lines += ["", "The number in square brackets is the source's number in the session's list of inputs."]
        write_new(base / "company.md", veil("\n".join(lines)) + "\n")
        write_new(base / "numbers.md", "\n".join(numbers.get(cik, ["No numbers from prices for this session."])) + "\n")
        trial_items = [item for item in new if item.kind == "trial change"]
        if linking is None:
            trials = "Its trials are not linked yet: the linking table waits for the owner's one-time check.\n"
        elif trial_items:
            listed_changes = "".join(f"- {i.line}\n" for i in trial_items)
            trials = "Changes in its trial records since the last session:\n" + listed_changes
        else:
            trials = "No change in its linked trial records since the last session.\n"
        if linking is not None and cik in with_facts:
            trials += veil(facts_text(cik))
        if linking is not None:
            trials += "\n" + veil(linked_trials_text(linked_rows.get(cik, []), n_linking))
        write_new(base / "trials.md", trials)
        if cik in with_facts:
            write_new(base / "cash.md", veil(cash_text(cik)))
            write_new(base / "calendar.md", veil(calendar_text(cik)))
        for name, text in files[cik]:
            write_new(base / name, text)
        report = report_of[cik]
        if report is not None:
            note = report_note(report.stem, cited.get(cik, {}), today_n[cik])
            write_new(base / "report.md", note + veil(report.read_text(encoding="utf-8")))
    for number, at in enumerate(range(0, len(with_news), BATCH), start=1):
        part = [f"# Screening, batch {number}", ""]
        for cik in with_news[at : at + BATCH]:
            company = universe.companies[cik]
            held_mark = "  (held by a fund)" if cik in (held or set()) else ""
            part.append(f"## {cik} {company.name} ({company.ticker}){held_mark}")
            part += [f"- {item.line}" for item in items[cik]]
            part.append(f"Files: companies/{cik}/")
            part.append("")
        write_new(folder / "screening" / f"batch-{number:02d}.md", "\n".join(part))
    done.counts |= {"trial_facts_shown": facts_shown, "trial_facts_not_confirmed": facts_left_out}
    if facts_left_out:
        done.notes.append(f"{facts_left_out} trial fact(s) name a page the saved-files list does not confirm; left out")
    quiet = [cik for cik in companies if cik not in set(with_news)]
    write_new(folder / "screening" / "no-news.txt", "".join(f"{cik}\n" for cik in quiet))
    text = inputs.text()
    write_new(folder / "inputs.jsonl", text)
    done.inputs_sha256 = sha256_hex(text.encode("utf-8"))
    done.items = items
    done.counts |= {
        "companies": len(companies),
        "left_out_as_private": len(universe.companies) - len(companies),
        "on_the_private_list": listed,
        "private_names_taken_out_of_texts": veiled,
        "companies_with_news": len(with_news),
        "companies_without_news": len(quiet),
        "screening_batches": (len(with_news) + BATCH - 1) // BATCH,
        "inputs": len(inputs.lines),
    }
    session = {
        "session_day": session_day.isoformat(),
        "start_time": iso(start_time),
        "cutoff": iso(cutoff),
        "since": iso(since),
        "universe": {"file": universe.file, "sha256": universe.sha256},
        "inputs_sha256": done.inputs_sha256,
        "with_news": with_news,
        "results_news": sorted(cik for cik in companies if any(item.results_news for item in items[cik])),
        "derived_files": {
            "money": money_path.name if money_path is not None else None,
            "calendar": calendar_path.name if calendar_path is not None else None,
        },
        "catalysts_from_calendar": {
            str(cik): when.isoformat() for cik, when in sorted(from_calendar.items()) if cik in wanted
        },
        "counts": done.counts,
        "notes": done.notes,
    }
    write_new(folder / "session.json", json.dumps(session, indent=1, sort_keys=True) + "\n")  # the last file
    folder.rename(final)  # one step: from here on the session folder exists, and it is complete
    return done


def report_sources(sessions: Path, report: Path, cik: int) -> dict[str, int]:
    """The filings of this company in the list of inputs of the session a report was written in (a report is
    named after its day): accession -> that day's number. Empty when that list cannot be read."""
    path = sessions / report.stem / "inputs.jsonl"
    out: dict[str, int] = {}
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = json.loads(raw)
            if line.get("kind") == "sec filing" and line.get("cik") == cik and line.get("accession"):
                out[str(line["accession"])] = int(line["n"])
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    return out


def report_note(day: str, then: dict[str, int], today: dict[str, int]) -> str:
    """A note above the copy of an earlier report: its numbers are those of its own day, and here are today's."""
    lines = [
        f"> Note from the script: this report was written in the session of {day}. Its numbers in square brackets",
        "> are that session's source numbers, not today's.",
    ]
    pairs = sorted((n_then, today[acc]) for acc, n_then in then.items() if acc in today)
    if pairs:
        lines.append(
            "> The company's filings among them, with today's numbers: "
            + ", ".join(f"[{a}] is today [{b}]" for a, b in pairs)
            + "."
        )
    missing = sorted(n for acc, n in then.items() if acc not in today)
    if missing:
        lines.append("> Not in today's list: " + ", ".join(f"[{n}]" for n in missing) + ".")
    return "\n".join(lines) + "\n\n"


def newest_report(folder: Path, session_day: date) -> Path | None:
    """Our own newest report on a company from an EARLIER session day (a report is named after its day). A link
    is not followed, and a report of today or later is never taken: it could come from a later round."""
    if not folder.is_dir() or folder.is_symlink():
        return None
    found = []
    for path in folder.glob("*.md"):
        try:
            day = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if day < session_day and path.is_file() and not path.is_symlink():
            found.append((day, path))
    return max(found)[1] if found else None
