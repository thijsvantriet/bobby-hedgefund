"""What the day-1 archive downloads. Terms of each source were checked on 2026-11-16 (docs/decisions/0001).

Adding a source: check its terms of use and robots.txt first (project rule), then add it here.
"""

from __future__ import annotations

import io
import json
import math
import time
import zipfile
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from .fetch import Fetcher, FetchError
from .store import Archive, utcnow


class SourceError(Exception):
    """A source answered, but not with what we expect."""


# -- plain files: one address, one file ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FileSource:
    name: str  # file name in the archive
    url: str
    starts_with: tuple[bytes, ...]  # the real file begins with one of these; an error page does not
    min_bytes: int
    compress: bool = True
    last_line: bytes = b""  # the complete file ends with a line that starts like this (guards against cut-off files)


@dataclass(frozen=True)
class FileGroup:
    source: str
    files: tuple[FileSource, ...]
    pause: float  # seconds between two requests to this publisher
    # Waits (seconds) before each extra round for files that could not be downloaded. Empty: one extra round after
    # `pause`. When set, a "too many requests" answer is not retried at once but left for these later rounds.
    later_rounds: tuple[float, ...] = ()
    # No extra round starts when it would begin later than this many seconds after the group started (0: no limit).
    # Keeps a night with a hanging site from running into the job's time limit.
    time_limit: float = 0.0


_EMA = "https://www.ema.europa.eu/en/documents/report/"
_JSON = (b"{", b"[")

FILE_GROUPS: tuple[FileGroup, ...] = (
    # Nasdaq symbol directory: all listed symbols, with the "financial status" flag (deficient, delinquent, bankrupt).
    FileGroup(
        "nasdaq-symdir",
        (
            FileSource(
                "nasdaqlisted.txt",
                "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt",
                (b"Symbol|",),
                50_000,
                last_line=b"File Creation Time:",
            ),
            FileSource(
                "otherlisted.txt",
                "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt",
                (b"ACT Symbol|",),
                50_000,
                last_line=b"File Creation Time:",
            ),
        ),
        pause=2.0,
    ),
    # SPDR S&P Biotech ETF (XBI) daily holdings: the core of the company universe and a benchmark.
    # Kept as a private copy only; State Street's terms do not allow passing the file on.
    FileGroup(
        "ssga-xbi",
        (
            FileSource(
                "holdings-xbi.xlsx",
                "https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-xbi.xlsx",
                (b"PK",),
                5_000,
                compress=False,  # an .xlsx file is already compressed
            ),
        ),
        pause=2.0,
    ),
    # European Medicines Agency data files, made by EMA for automated use. EMA's site is strict about request speed:
    # it answered "too many requests" after three to four files, both at 1 second and at 20 seconds apart
    # (2026-11-16), and stayed closed for minutes. Hence five minutes between files; this group runs last.
    # Even so one file in five was refused on each of the first three runs, and retrying within two minutes did not
    # help (it may keep the block alive). So a refused file is left alone and tried again after 10, 20, 40 and
    # 60 minutes. The files only change at 06:00 and 18:00 Amsterdam time, so the night has room for that.
    FileGroup(
        "ema",
        (
            FileSource("medicines.json", _EMA + "medicines-output-medicines_json-report_en.json", _JSON, 100_000),
            FileSource(
                "post-authorisation.json",
                _EMA + "medicines-output-post_authorisation_json-report_en.json",
                _JSON,
                10_000,
            ),
            FileSource(
                "orphan-designations.json",
                _EMA + "medicines-output-orphan_designations-json-report_en.json",
                _JSON,
                100_000,
            ),
            FileSource("referrals.json", _EMA + "referrals-output-json-report_en.json", _JSON, 10_000),
            FileSource(
                "paediatric-investigation-plans.json",
                _EMA + "medicines-output-paediatric_investigation_plans-output-json-report_en.json",
                _JSON,
                10_000,
            ),
        ),
        pause=300.0,
        later_rounds=(600.0, 1200.0, 2400.0, 3600.0),
        time_limit=4 * 3600.0,
    ),
)


def run_file_group(
    archive: Archive, fetcher: Fetcher, group: FileGroup, run: str, clock: Callable[[], float] = time.monotonic
) -> dict[str, Any]:
    """Download and store every file of a group.

    Each file is tried on its own: one that fails or looks wrong never stops the others. Files that could not be
    downloaded get extra rounds at the end (some sites refuse a file for a while and then serve it again): one
    round after another pause, or the group's own `later_rounds`. At the end a SourceError is raised when any file
    is still missing or looked wrong, so the run is reported.
    """
    wrong: list[str] = []
    counts = {"stored": 0, "unchanged": 0}

    def attempt(item: FileSource) -> str | None:
        """Fetch and store one file. Returns the reason when it could not be downloaded at all."""
        try:
            resp = fetcher.get(item.url, retry_refused=not group.later_rounds)
        except FetchError as exc:
            return str(exc)
        suspect = _looks_wrong(resp.body, item)
        info: dict[str, Any] = {"url": item.url, "status": resp.status, "headers": resp.headers}
        if resp.final_url != item.url:
            info["final_url"] = resp.final_url
        if suspect:
            # Keep what we were given (it is what the publisher showed that day), but flag it and raise the alarm.
            info["suspect"] = suspect
            wrong.append(f"{item.name}: {suspect}")
        rec = archive.store(group.source, item.name, resp.body, run=run, compress=item.compress, info=info)
        counts["stored" if rec["kind"] == "file" else "unchanged"] += 1
        return None

    started = clock()
    missed: list[FileSource] = []
    for index, item in enumerate(group.files):
        if index:
            fetcher.sleep(group.pause)
        if attempt(item) is not None:
            missed.append(item)
    needed_more = len(missed)
    reasons: dict[str, str] = {}
    for wait in group.later_rounds or (group.pause,):  # the extra rounds
        if not missed or (group.time_limit and clock() - started + wait > group.time_limit):
            break
        still: list[FileSource] = []
        for index, item in enumerate(missed):
            fetcher.sleep(group.pause if index else wait)
            reason = attempt(item)
            if reason is not None:
                still.append(item)
                reasons[item.name] = reason
        missed = still
    wrong.extend(f"{item.name}: not downloaded ({reasons[item.name]})" for item in missed)
    if wrong:
        raise SourceError("; ".join(wrong))
    if needed_more:
        counts["second_try"] = needed_more
    return counts


def _looks_wrong(body: bytes, item: FileSource) -> str | None:
    """Cheap checks that the body is the whole, real file: not an error page and not cut off halfway."""
    if len(body) < item.min_bytes:
        return f"only {len(body)} bytes, expected at least {item.min_bytes}"
    if not body.lstrip()[:20].startswith(item.starts_with):
        return "does not start like the expected file (an error page?)"
    if item.name.endswith(".json"):
        try:
            json.loads(body)
        except (ValueError, RecursionError):
            return "is not complete, valid JSON (cut off?)"
    if item.name.endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as book:
                damaged = book.testzip()
        except (
            zipfile.BadZipFile,
            zlib.error,
            EOFError,
            OSError,
            ValueError,
            RuntimeError,
        ):  # incl. NotImplementedError
            return "is not a complete spreadsheet file (cut off?)"
        if damaged:
            return f"spreadsheet file is damaged inside ({damaged})"
    if item.last_line:
        lines = body.rstrip().rsplit(b"\n", 1)
        if not lines[-1].startswith(item.last_line):
            return "does not end like the complete file (cut off?)"
    return None


# -- ClinicalTrials.gov: the trial registry, page by page ----------------------------------------------------------

CTGOV_API = "https://clinicaltrials.gov/api/v2"
CTGOV_UPDATES = "ctgov-updates"
CTGOV_BASELINE = "ctgov-baseline"
CTGOV_VERSION = "ctgov-version"
# Trials with a company as lead sponsor or as collaborator. Chosen to limit volume (decision 0001); the records of
# purely academic trials are not saved.
CTGOV_INDUSTRY = "(AREA[LeadSponsorClass]INDUSTRY OR AREA[CollaboratorClass]INDUSTRY)"
# Some companies' own trials are classed as OTHER by the registry, not as INDUSTRY (2026-12-12: Rezolute, whose
# trials were therefore never saved). Their sponsor names are listed by hand in a private file of the linking
# folder (NAMED_FILE); their trials are saved as well, whatever their class. A name that is new in that file gets
# a one-time full copy of its trials first.
NAMED_FILE = "sponsor-names-not-industry.txt"
CTGOV_NAMED_MOST = 40  # names in one query; the address must stay short
CTGOV_NAMED_CHARS = 4000  # the names' part of the query, so the whole address stays well under 8 KB
CTGOV_PAGE_SIZE = 1000  # the largest page the API gives
CTGOV_PAUSE = 2.0  # robots.txt of the site asks for at least 1 second between requests
CTGOV_LOOKBACK_DAYS = 1
CTGOV_FIRST_RUN_DAYS = 7
# The registry refreshes on working days. This many days without a refresh is not a long weekend any more.
CTGOV_STALE_DAYS = 5


def read_named(path: Path) -> list[str]:
    """The sponsor names of NAMED_FILE: one per line; empty lines and lines starting with # are skipped. A name with
    a character that would change the query is refused rather than guessed at."""
    if not path.exists():
        return []
    names: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        name = " ".join(raw.split())
        if not name or name.startswith("#"):
            continue
        if any(c in name for c in '"[]()\\') or len(name) > 80:
            raise SourceError(f"{path.name}: a name that cannot be put in a query: {name[:60]!r}")
        if name not in names:
            names.append(name)
    if len(names) > CTGOV_NAMED_MOST or len(ctgov_named(names)) > CTGOV_NAMED_CHARS:
        raise SourceError(f"{path.name}: too many or too long names; the query would get too long")
    return names


def ctgov_named(names: Sequence[str]) -> str:
    return " OR ".join(f'AREA[LeadSponsorName]"{n}" OR AREA[CollaboratorName]"{n}"' for n in names)


def ctgov_expr(names: Sequence[str]) -> str:
    """What the archive saves: trials with a company as lead sponsor or collaborator, and those of the named
    sponsors whatever their class."""
    return f"({CTGOV_INDUSTRY} OR {ctgov_named(names)})" if names else CTGOV_INDUSTRY


def ctgov_data_timestamp(archive: Archive, fetcher: Fetcher, api: str, run: str) -> str:
    """Ask the registry when its data was last refreshed (it refreshes once per working day)."""
    resp = fetcher.get(f"{api}/version")
    archive.store(
        CTGOV_VERSION,
        "version.json",
        resp.body,
        run=run,
        info={"url": resp.url, "status": resp.status, "headers": resp.headers},
    )
    try:
        stamp = json.loads(resp.body)["dataTimestamp"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError("version answer has no dataTimestamp") from exc
    if not isinstance(stamp, str) or len(stamp) < 10:
        raise SourceError(f"unexpected dataTimestamp: {stamp!r}")
    return stamp


def _stamp_date(stamp: str) -> date:
    try:
        return date.fromisoformat(stamp[:10])
    except ValueError as exc:
        raise SourceError(f"unexpected dataTimestamp: {stamp!r}") from exc


def ctgov_pages(
    archive: Archive,
    fetcher: Fetcher,
    *,
    api: str,
    source: str,
    expr: str,
    run: str,
    batch: str,
    data_timestamp: str,
    page_size: int = CTGOV_PAGE_SIZE,
    start_page: int = 1,
    start_token: str | None = None,
    studies_before: int = 0,
    total_before: int | None = None,
) -> dict[str, Any]:
    """Fetch all result pages for `expr`, store each page exactly as received, and check the count adds up."""
    page = start_page
    token = start_token
    n_studies = studies_before
    total = total_before
    seen_tokens = {token} if token else set()
    while True:
        params = {"filter.advanced": expr, "pageSize": str(page_size)}
        if page == 1:
            params["countTotal"] = "true"
        if token:
            params["pageToken"] = token
        if page > start_page:
            fetcher.sleep(CTGOV_PAUSE)
        url = f"{api}/studies?{urlencode(params)}"
        resp = fetcher.get(url)
        try:
            doc = json.loads(resp.body)
            studies = doc["studies"]
            if not isinstance(studies, list):
                raise TypeError("studies is not a list")
        except (ValueError, KeyError, TypeError) as exc:
            raise SourceError(f"page {page} is not the expected JSON ({type(exc).__name__})") from exc
        token = doc.get("nextPageToken")
        if page == 1:
            total = doc.get("totalCount")
        n_studies += len(studies)
        info_url = {"final_url": resp.final_url} if resp.final_url != url else {}
        archive.store(
            source,
            f"p{page:04d}.json",
            resp.body,
            run=run,
            compress=True,
            dedup=False,
            info={
                "url": url,
                **info_url,
                "status": resp.status,
                "headers": resp.headers,
                "meta": {
                    "batch": batch,
                    "page": page,
                    "n_studies": len(studies),
                    "total_count": total,
                    "data_timestamp": data_timestamp,
                    "next_page_token": token,
                },
            },
        )
        if not token:
            break
        if not studies:
            raise SourceError(f"page {page} is empty but more pages are announced")
        # Guards against a registry that never stops handing out pages.
        if token in seen_tokens:
            raise SourceError(f"page {page} points back to a page we already had")
        seen_tokens.add(token)
        if not isinstance(total, int):
            raise SourceError("the registry did not announce how many records to expect")
        if n_studies >= total or page > math.ceil(total / page_size):
            raise SourceError(f"more pages announced after {n_studies} records, but only {total} were expected")
        page += 1
    if not isinstance(total, int) or total != n_studies:
        raise SourceError(f"received {n_studies} trial records, but the registry announced {total}")
    return {"pages": page, "n_studies": n_studies, "total_count": total}


def run_ctgov_updates(
    archive: Archive,
    fetcher: Fetcher,
    run: str,
    *,
    api: str = CTGOV_API,
    today: date | None = None,
    now: datetime | None = None,
    page_size: int = CTGOV_PAGE_SIZE,
    named: Sequence[str] = (),
) -> dict[str, Any]:
    """Save every company-linked trial record whose latest update was posted since the previous successful run.

    Returns the summary for the run record. A summary with "skipped" means the registry had no new data.
    The starting date only moves forward after a complete, consistent run, so a failed run is redone next time.
    `named`: sponsor names whose trials are saved whatever their class; a name no successful run had yet first
    gets a full copy of its trials (in the baseline source), so that its later changes have a "before".
    """
    stamp = ctgov_data_timestamp(archive, fetcher, api, run)
    previous = archive.last_ok_run(CTGOV_UPDATES)
    had = set((previous or {}).get("meta", {}).get("named") or [])
    new_names = [n for n in named if n not in had]
    first_copy: dict[str, Any] = {}
    if new_names:
        fetcher.sleep(CTGOV_PAUSE)
        first_copy = ctgov_pages(
            archive,
            fetcher,
            api=api,
            source=CTGOV_BASELINE,
            expr=f"({ctgov_named(new_names)})",
            run=run,
            batch=f"named-{run}",
            data_timestamp=stamp,
            page_size=page_size,
        )
        first_copy = {"named_first_copy": {"names": new_names, **first_copy}}
    last_stamp = (previous or {}).get("meta", {}).get("data_timestamp")
    if last_stamp == stamp and not new_names:
        age = _days_since(str((previous or {}).get("ts")), now or utcnow())
        if age is None or age > CTGOV_STALE_DAYS:
            # Skipping is right over a weekend, but not for ever: then nothing is saved and nobody would notice.
            raise SourceError(
                f"the registry reports no data refresh since {stamp}, for more than {CTGOV_STALE_DAYS} days"
            )
        return {
            "skipped": "registry data not refreshed since the last run",
            "data_timestamp": stamp,
            "named": list(named),
        }
    if last_stamp:
        since = _stamp_date(last_stamp) - timedelta(days=CTGOV_LOOKBACK_DAYS)
    else:
        baseline = archive.last_ok_run(CTGOV_BASELINE)
        base_stamp = (baseline or {}).get("meta", {}).get("data_timestamp")
        if base_stamp:
            since = _stamp_date(base_stamp) - timedelta(days=CTGOV_LOOKBACK_DAYS)
        else:
            since = (today or utcnow().date()) - timedelta(days=CTGOV_FIRST_RUN_DAYS)
    expr = f"{ctgov_expr(named)} AND AREA[LastUpdatePostDate]RANGE[{since.isoformat()},MAX]"
    fetcher.sleep(CTGOV_PAUSE)
    summary = ctgov_pages(
        archive,
        fetcher,
        api=api,
        source=CTGOV_UPDATES,
        expr=expr,
        run=run,
        batch=run,
        data_timestamp=stamp,
        page_size=page_size,
    )
    _require_same_stamp(archive, fetcher, api, run, stamp)
    return {
        **summary,
        "since": since.isoformat(),
        "data_timestamp": stamp,
        "expr": expr,
        "named": list(named),
        **first_copy,
    }


def run_ctgov_baseline(
    archive: Archive,
    fetcher: Fetcher,
    run: str,
    *,
    api: str = CTGOV_API,
    resume: bool = False,
    page_size: int = CTGOV_PAGE_SIZE,
) -> dict[str, Any]:
    """One-time full copy of all company-linked trial records, so later changes have a "before" to compare with."""
    stamp = ctgov_data_timestamp(archive, fetcher, api, run)
    kwargs: dict[str, Any] = {}
    batch = run
    if resume:
        last = _last_baseline_page(archive)
        if last is None:
            raise SourceError("nothing to resume: no unfinished baseline found")
        meta = last["meta"]
        if meta["data_timestamp"] != stamp:
            raise SourceError("the registry data was refreshed since that baseline started; start a new one")
        batch = meta["batch"]
        done = [r for r in archive.records if r.get("source") == CTGOV_BASELINE and _batch_of(r) == batch]
        kwargs = {
            "start_page": meta["page"] + 1,
            "start_token": meta["next_page_token"],
            "studies_before": sum(r["meta"]["n_studies"] for r in done),
            "total_before": meta["total_count"],
        }
    fetcher.sleep(CTGOV_PAUSE)
    summary = ctgov_pages(
        archive,
        fetcher,
        api=api,
        source=CTGOV_BASELINE,
        expr=CTGOV_INDUSTRY,
        run=run,
        batch=batch,
        data_timestamp=stamp,
        page_size=page_size,
        **kwargs,
    )
    _require_same_stamp(archive, fetcher, api, run, stamp)
    return {**summary, "data_timestamp": stamp, "expr": CTGOV_INDUSTRY, "batch": batch}


def _days_since(ts: str, now: datetime) -> float | None:
    try:
        then = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=UTC)
    return (now - then).total_seconds() / 86400


def _batch_of(rec: dict[str, Any]) -> str | None:
    meta = rec.get("meta")
    return meta.get("batch") if rec.get("kind") == "file" and isinstance(meta, dict) else None


def _last_baseline_page(archive: Archive) -> dict[str, Any] | None:
    """The last stored page of the newest baseline, if that baseline still has pages to fetch."""
    # A first copy of named sponsors is no baseline to resume: a broken one is simply redone by the next night.
    pages = [
        r
        for r in archive.records
        if r.get("source") == CTGOV_BASELINE and _batch_of(r) and not str(_batch_of(r)).startswith("named-")
    ]
    if not pages:
        return None
    last = pages[-1]
    return last if last["meta"].get("next_page_token") else None


def _require_same_stamp(archive: Archive, fetcher: Fetcher, api: str, run: str, stamp: str) -> None:
    fetcher.sleep(CTGOV_PAUSE)
    after = ctgov_data_timestamp(archive, fetcher, api, run)
    if after != stamp:
        raise SourceError("the registry refreshed its data during the download; the pages may not fit together")
