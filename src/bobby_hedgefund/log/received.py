"""When did GitHub receive a day's publication? (docs/decisions/0004, point 4; docs/decisions/0003, point 4)

GitHub keeps a public list of what happened to a branch: per push (or merge) the time it received it and where the
branch stood before and after. The entry that brought a commit is the one whose "after" holds the commit while its
"before" does not. One push can bring the commits of several days: then its time counts for each of them.

Nothing else may stand in for this time: not the clock of this machine and not the date inside a commit, which the
sender sets. When the entry is not found, the books wait and the next round looks again.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from ..archive.fetch import Fetcher, FetchError
from .publish import _git, contains, day_commit

API = "https://api.github.com"
NEWEST = 100  # one page of the list: with two pushes a day and the code's merges, more than a month
WAITS = (3.0, 5.0, 7.0)  # after a push of a moment ago: the list can lag a little
_REMOTE = re.compile(
    r"^(?:https://(?:[^@/]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])([\w.-]+/[\w.-]+?)(?:\.git)?/?$"
)
_ZERO = re.compile(r"^0+$")


def _fetcher() -> Fetcher:
    return Fetcher(allowed_hosts=frozenset({"api.github.com"}), https_only=True, timeout=15, max_bytes=5_000_000,
                   backoff=(2.0,))  # fmt: skip


def repository(repo: Path) -> str | None:
    """'owner/name' of this repository on GitHub, from the address git itself uses."""
    found = _REMOTE.match(_git(repo, "config", "--get", "remote.origin.url", check=False).strip())
    return found.group(1) if found else None


def activity(repo: Path, count: int = NEWEST) -> list[dict[str, Any]]:
    """What happened to `main` on GitHub, newest first. Empty when it cannot be read."""
    name = repository(repo)
    if name is None:
        return []
    try:
        body = _fetcher().get(f"{API}/repos/{name}/activity?ref=refs/heads/main&per_page={count}").body
        found = json.loads(body)
    except (FetchError, ValueError):
        return []
    return [e for e in found if isinstance(e, dict)] if isinstance(found, list) else []


def received(repo: Path, commit: str, entries: list[dict[str, Any]]) -> datetime | None:
    """The time GitHub received this commit on `main`, or None when the list does not say so beyond doubt."""
    for entry in entries:
        before, after, when = (str(entry.get(k) or "") for k in ("before", "after", "timestamp"))
        if entry.get("ref") != "refs/heads/main" or not after or _ZERO.match(after):
            continue
        if contains(repo, after, commit) is not True:
            continue
        if not _ZERO.match(before) and contains(repo, before, commit) is not False:
            continue  # it was there already, or git does not know where the branch stood
        try:
            return datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def times(
    repo: Path, staging: Path, days: list[date], *, just_sent: bool, sleep: Callable[[float], None] = time.sleep
) -> dict[date, datetime]:
    """For each of these session days the time GitHub received its publication; a day that is not published, or
    not in GitHub's list, is left out. `just_sent`: a push was made a moment ago, so look again a few times."""
    commits = {day: commit for day in days if (commit := day_commit(repo, staging, day))}
    out: dict[date, datetime] = {}
    if not commits:
        return out
    for number, wait in enumerate((0.0, *(WAITS if just_sent else ()))):
        if wait:
            sleep(wait)
        # GitHub hands out the same answer for a minute to the same question: each try asks for one entry fewer.
        entries = activity(repo, NEWEST - number)
        for day, commit in commits.items():
            when = received(repo, commit, entries) if day not in out else None
            if when is not None:
                out[day] = when
        if len(out) == len(commits):
            break
    return out
