"""Fill the live folder before the first real round (docs/plans/PUBLISHING-FOR-REAL.md, sections 2 and 3).

Two things of the pilot come along, and nothing else (no trade, no forecast, no log):
- its list of companies that may not be named in public: that list only grows, and one made anew would forget a
  company that has left the XBI fund since;
- its company reports, which make those companies the first covered ones (owner, 2026-12-23), with the list of
  inputs of the sessions they were written in, so that the numbers in a report can still be looked up.

It works before the file `LIVE` exists, never replaces a file, and may be run again.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .. import paths
from ..log import private
from ..log.store import day_files
from ..universe.output import write_new_bytes
from .prepare import write_private_names
from .round import RoundError


def _copy(source: Path, target: Path) -> bool:
    """Copy one file that is written once. True when it is new; a different file under that name is refused."""
    data = source.read_bytes()
    if target.exists():
        if target.read_bytes() != data:
            raise RoundError(f"{target.parent.name}/{target.name} exists in the live folder with other content")
        return False
    write_new_bytes(target, data)
    return True


def fill(data_dir: Path) -> list[str]:
    pilot = data_dir / paths.PILOT
    names = private.load(pilot / private.FILE)
    listed = write_private_names(data_dir / private.FILE, names, newer=False)
    hidden = {c.cik for c in private.load(data_dir / private.FILE)}
    if day_files(data_dir / "staging"):
        return [
            f"companies that may not be named: {listed} on the live list",
            "The real log has records already: reports are copied only before the first round, so none were.",
        ]
    companies, reports, days = set(), 0, set()
    for path in sorted((pilot / "reports").glob("*/*.md")):
        if not path.parent.name.isdigit() or path.is_symlink() or int(path.parent.name) in hidden:
            continue
        days.add(date.fromisoformat(path.stem))
        companies.add(path.parent.name)
        reports += _copy(path, data_dir / "reports" / path.parent.name / path.name)
    inputs = 0
    for day in sorted(days):
        source = pilot / "sessions" / day.isoformat() / "inputs.jsonl"
        if source.is_file():
            inputs += _copy(source, data_dir / "sessions" / day.isoformat() / "inputs.jsonl")
    return [
        f"companies that may not be named: {listed} on the live list",
        f"covered companies: {len(companies)} ({reports} report file(s) copied now)",
        f"lists of inputs behind those reports: {len(days)} session day(s) ({inputs} copied now)",
        "Nothing was switched on: that takes the file LIVE and `bobby-funds start --live`.",
    ]
