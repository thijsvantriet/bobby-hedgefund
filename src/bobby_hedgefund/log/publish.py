"""Publishing the track record (docs/decisions/0004, point 3; docs/SPEC.md section 5).

The day's files are prepared in the data folder ("staging") and are placed in `track-record/` only at the moment
of the commit. This script is the only thing that writes there, and it refuses:
- anything outside `track-record/`;
- a change to a line that exists: the log's day files and `forecasts.csv` may only grow, `HEAD` is replaced, and
  every other file is written once;
- a file that names a company that may not be named in public (docs/decisions/0006: in the universe through the
  XBI fund only). Those names are read from a private list; a finding is reported by its number in that list, never
  by name.

GitHub cannot enforce the folder limit on this plan; this script and `bobby-log verify` do.

**For real** the commit is made in this repository and sent to GitHub at once, never forced. A commit GitHub did not
receive stays as it is; the next round sends it before anything else (`ready`, docs/decisions/0003 point 1).

In the pilot the commit is made in a git repository inside the pilot folder and nothing is sent anywhere. The time
of that commit then stands in for the time GitHub received the publication.
"""

from __future__ import annotations

import fcntl
import os
import subprocess
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .. import paths
from .private import PrivateNames
from .store import HEAD, LOCK, LOG, Log, day_path

TRACK = "track-record"
GROWS = ("forecasts.csv",)
COMMIT_PREFIX = "Track record: "
PILOT_REPO = "track-record-repo"
NETWORK_SECONDS = 45  # how long git may take to fetch or to send


class PublishError(Exception):
    pass


class CheckRefused(PublishError):
    """The check on every commit and push said no. Sending again will not help; somebody has to look."""


class GitError(PublishError):
    """git itself failed. Its words can hold a path: for the screen, not for the log."""


class NotSent(PublishError):
    """The commit is made and stays, but GitHub did not receive it. Trying again sends the same commit."""

    def __init__(self, message: str, commit: str | None, changes: list[Change]) -> None:
        super().__init__(message)
        self.commit = commit
        self.changes = changes


@dataclass(frozen=True)
class Change:
    path: str  # relative to track-record/
    kind: str  # "new", "grown", "head" or "same"


def _git(repo: Path, *args: str, check: bool = True, timeout: float | None = None) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    command = ["git", "-C", str(repo), *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, env=env, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise GitError(f"git {args[0]} took longer than {timeout:.0f} seconds") from None
    if check and done.returncode != 0:
        if "public check" in done.stdout + done.stderr:  # its findings name places, never values
            raise CheckRefused("the check on every commit and push refused it; ask Claude to look at its findings")
        raise GitError(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def _files(root: Path) -> dict[str, Path]:
    """Every file under `root` by its relative path. Hidden files (a lock, a half-written copy) are left out; a
    link is refused."""
    found: dict[str, Path] = {}
    if not root.exists():
        return found
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_symlink():
            raise PublishError(f"{rel} is a link; nothing was published")
        if path.is_file():
            found[rel.as_posix()] = path
    return found


def _grows(rel: str) -> bool:
    return rel in GROWS or (rel.startswith(LOG + "/") and rel.endswith(".jsonl"))


def plan(staging: Path, target: Path) -> list[Change]:
    """What publishing would do, file by file. Raises PublishError when it would change or remove something that
    is published."""
    new = _files(staging)
    old = _files(target)
    missing = sorted(set(old) - set(new))
    if missing:
        raise PublishError(f"{len(missing)} published file(s) are missing from the prepared files, first: {missing[0]}")
    changes: list[Change] = []
    for rel, path in new.items():
        if rel not in old:
            changes.append(Change(rel, "new"))
            continue
        fresh, published = path.read_bytes(), old[rel].read_bytes()
        if fresh == published:
            changes.append(Change(rel, "same"))
        elif rel == HEAD:
            changes.append(Change(rel, "head"))
        elif _grows(rel) and fresh.startswith(published):
            changes.append(Change(rel, "grown"))
        else:
            raise PublishError(f"{rel}: a published line would change; nothing was published")
    return changes


def _check_private(staging: Path, target: Path, changes: list[Change], companies: PrivateNames) -> None:
    for change in changes:
        if change.kind == "same":
            continue
        fresh = (staging / change.path).read_bytes()
        if change.kind == "grown":
            fresh = fresh[len((target / change.path).read_bytes()) :]
        hits = companies.named(fresh.decode("utf-8", errors="replace"))
        if hits:
            raise PublishError(
                f"{change.path} names a company that may not be named in public (number {hits[0]} of the private "
                "list); nothing was published"
            )


def _copy(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}-{os.getpid()}")
    data = source.read_bytes()
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        done = 0
        while done < len(data):
            done += os.write(fd, data[done:])
        os.fsync(fd)
    finally:
        os.close(fd)
    tmp.replace(dest)


def pilot_repo(mode_root: Path) -> Path:
    """The git repository the pilot commits in: inside the pilot folder, never sent anywhere."""
    repo = mode_root / PILOT_REPO
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True, mode=0o700)
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "bobby pilot")
        _git(repo, "config", "user.email", "")  # no address at all: these commits never leave the machine
        _git(repo, "config", "commit.gpgsign", "false")
        _git(repo, "config", "core.autocrlf", "false")
    return repo


def tidy(repo: Path) -> list[str]:
    """Remove what an earlier session left in `track-record/` without committing it (a crash in the middle of
    publishing; docs/decisions/0003, point 1). They are copies: the day's files live in the data folder."""
    left = [line[3:] for line in _git(repo, "status", "--porcelain", "--", TRACK).splitlines()]
    if left:
        if _git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False).strip():
            _git(repo, "reset", "-q", "--", TRACK, check=False)
            _git(repo, "checkout", "-q", "--", TRACK, check=False)
        else:  # a repository without a first commit: nothing to go back to, only to take out of the staging area
            _git(repo, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", TRACK, check=False)
        _git(repo, "clean", "-q", "-fd", "--", TRACK)
    return left


def _only_track_record(repo: Path, commit: str) -> bool:
    names = _git(repo, "show", "--name-only", "--format=", commit).split()
    return bool(names) and all(name.startswith(TRACK + "/") for name in names)


def unsent(repo: Path, remote: str = "origin", branch: str = "main") -> list[str]:
    """The commits this script made that the remote has not received yet, oldest first. Raises when there is any
    other unsent commit: then this is not the published main branch."""
    commits = _git(repo, "rev-list", "--reverse", f"{remote}/{branch}..{branch}").split()
    for commit in commits:
        subject = _git(repo, "show", "-s", "--format=%s", commit).strip()
        if not subject.startswith(COMMIT_PREFIX) or not _only_track_record(repo, commit):
            raise PublishError(
                f"the local {branch} branch holds a commit that is not a publication; the session runs the "
                "published main branch only"
            )
    return commits


def send(repo: Path, remote: str = "origin", branch: str = "main") -> None:
    """Send the publication commits. Never forced: history is not rewritten."""
    _git(repo, "push", "-q", remote, f"{branch}:{branch}", timeout=NETWORK_SECONDS)


def _strangers(repo: Path, staging: Path) -> list[str]:
    """Uncommitted changes in `track-record/` that this script cannot have made: somebody's own work, which is never
    undone or deleted. The script's own leftovers are a hidden half-written copy, a whole or shorter copy of a prepared
    file, or an older `HEAD`."""

    def ours(rel: Path, data: bytes) -> bool:
        if rel.as_posix() == HEAD:
            return data.startswith(b'{"records":') and data.count(b"\n") <= 1
        prepared = staging / rel
        return prepared.is_file() and prepared.read_bytes().startswith(data)

    out = []
    # Per file its state, separated by zero bytes; without looking for renames, so that each entry is one path.
    found = _git(repo, "status", "--porcelain", "-z", "-uall", "--no-renames", "--", TRACK).split("\0")
    for state, name in ((entry[:2], entry[3:]) for entry in found if entry):
        rel, path = Path(name).relative_to(TRACK), repo / name
        if state == "??" and rel.name.startswith(".") and rel.name.rsplit("-", 1)[-1].isdigit():
            continue
        versions = [path.read_bytes()] if path.is_file() and not path.is_symlink() else []
        if path.is_symlink():
            out.append(rel.as_posix())
            continue
        if state[0] not in " ?D":  # also what stands ready to be committed, when that differs from the file
            blob = subprocess.run(["git", "-C", str(repo), "show", f":{name}"], capture_output=True, check=False)
            versions.append(blob.stdout)
        if not all(ours(rel, data) for data in versions):
            out.append(rel.as_posix())
    return out


def ready(repo: Path, staging: Path) -> list[str]:
    """Before a real round (docs/decisions/0003, point 1): remove what a crash left in `track-record/`, send the
    publications GitHub has not received, and then refuse unless this folder is on `main`, without changes, and
    equal to `main` on GitHub. Returns what was done. The messages hold no text of git: they reach the public log."""
    notes: list[str] = []
    top = _git(repo, "rev-parse", "--show-toplevel", check=False).strip()
    if not top or Path(top).resolve() != repo.resolve():
        raise PublishError("this is not the top folder of the project's repository")
    if _git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False).strip() != "main":
        raise PublishError("the project folder is not on the main branch; a real round runs the published code only")
    if Path(_git(repo, "rev-parse", "--path-format=absolute", "--git-path", "index.lock").strip()).exists():
        raise PublishError("git is busy in the project folder, or was cut off there (its index.lock is still there)")
    strangers = _strangers(repo, staging)
    if strangers:
        raise PublishError(
            f"{TRACK}/ holds {len(strangers)} change(s) that are no copy of a prepared file; look at them first, the "
            "script does not undo or delete them"
        )
    left = tidy(repo)
    if left:
        notes.append(f"{len(left)} uncommitted leftover(s) of an earlier session removed from {TRACK}/")
    try:
        # The plus sign concerns our own note of where GitHub's main stands, nothing on GitHub.
        _git(repo, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main", timeout=NETWORK_SECONDS)
    except PublishError:
        raise PublishError(
            "GitHub cannot be reached (no internet?); a session that cannot publish does not run"
        ) from None
    waiting = unsent(repo)
    if waiting:
        if not contains(repo, "main", "origin/main"):
            raise PublishError(
                "an earlier publication was never sent and main on GitHub has moved on since; ask Claude to run "
                "`git pull --rebase` here (not a plain `git pull`), then start again"
            )
        try:
            send(repo)
        except CheckRefused:
            raise
        except PublishError:
            raise PublishError(
                "an earlier publication could not be sent to GitHub; no new round before it is"
            ) from None
        notes.append(f"{len(waiting)} earlier publication commit(s) sent to GitHub now")
    if _git(repo, "status", "--porcelain").strip():
        raise PublishError("the project folder has changes that are not committed")
    if _git(repo, "rev-parse", "main").strip() != _git(repo, "rev-parse", "origin/main").strip():
        raise PublishError("the project folder is behind main on GitHub: bring it up to date (git pull) first")
    return notes


def contains(repo: Path, newer: str, commit: str) -> bool | None:
    """Is `commit` part of the history of `newer`? None when git does not know one of the two."""
    done = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", commit, newer], capture_output=True, check=False
    )
    return {0: True, 1: False}.get(done.returncode)


def day_commit(repo: Path, staging: Path, day: date) -> str | None:
    """The commit that made the last line of this day's log public. None while a line of that day is not committed:
    then the day is not published. A later commit with only a proof of time does not count."""
    rel = day_path(day)
    if not (staging / rel).is_file():
        return None
    committed = _git(repo, "rev-parse", "--verify", "-q", f"main:{TRACK}/{rel}", check=False).strip()
    if committed != _git(repo, "hash-object", "--no-filters", str((staging / rel).resolve())).strip():
        return None
    return _git(repo, "log", "-1", "--format=%H", "main", "--", f"{TRACK}/{rel}").strip() or None


def commit_time(repo: Path, commit: str = "HEAD") -> datetime:
    return datetime.fromisoformat(_git(repo, "show", "-s", "--format=%cI", commit).strip()).astimezone(UTC)


def publish(
    staging: Path,
    repo: Path,
    mode: str,
    day: date,
    *,
    private_names: PrivateNames,
    push: bool = False,
    title: str = "",
    only: str = "",
) -> tuple[str | None, list[Change]]:
    """Place the prepared files in `track-record/` and make the day's one commit. Returns the commit (None when
    there was nothing new) and what changed. On any refusal `track-record/` is left as it was. The log's lock is
    held meanwhile, so nothing can be added between the check and the copy. With `push` the commit is sent, also
    one that an earlier try left unsent; raises NotSent when GitHub did not receive it. `title`: what stands after
    the day in the commit's title; `only`: refuse when a file outside this folder of `track-record/` would change."""
    if push and mode != paths.LIVE:
        raise PublishError("the pilot is never sent to GitHub")
    staging.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = os.open(staging / LOCK, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PublishError("another program is writing the log right now; nothing was published") from None
        return _publish(staging, repo, mode, day, private_names, push, title, only)
    finally:
        os.close(lock)


def _publish(
    staging: Path,
    repo: Path,
    mode: str,
    day: date,
    private_names: PrivateNames,
    push: bool,
    title: str,
    only: str,
) -> tuple[str | None, list[Change]]:
    report = Log(staging, None, mode).verify(check_private=False)
    if report.problems:
        raise PublishError(f"the prepared log does not pass its check ({report.problems[0]}); nothing was published")
    top = _git(repo, "rev-parse", "--show-toplevel").strip()
    if Path(top).resolve() != repo.resolve():
        raise PublishError("the folder to publish in is not the top folder of a git repository")
    if push:
        unsent(repo)  # raises when main holds a commit that is not a publication: that must never be sent along
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False).strip()
    born = _git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False).strip() != ""
    if born and branch != "main":
        raise PublishError(f"the repository is on branch {branch!r}; the track record is published from main only")
    dirty = [line for line in _git(repo, "status", "--porcelain").splitlines() if line.strip()]
    if dirty:
        raise PublishError("the repository has uncommitted changes; nothing was published")
    target = repo / TRACK
    if target.is_symlink():
        raise PublishError(f"{TRACK} is a link; nothing was published")
    changes = plan(staging, target)
    todo = [c for c in changes if c.kind != "same"]
    if only and any(not c.path.startswith(only) or c.kind != "new" for c in todo):
        raise PublishError(f"this commit may only add files in {only}; nothing was published")
    if not todo:
        if push and unsent(repo):
            _send_or_say(repo, None, changes)
        return None, changes
    _check_private(staging, target, todo, private_names)
    try:
        for change in todo:
            _copy(staging / change.path, target / change.path)
        _git(repo, "add", "--", TRACK)
        allowed = {f"{TRACK}/{c.path}": c.kind for c in todo}
        for line in _git(repo, "diff", "--cached", "--name-status").splitlines():
            status, _, name = line.partition("\t")
            kind = allowed.get(name)
            if kind is None or (status == "A") != (kind == "new") or status not in ("A", "M"):
                raise PublishError(f"the commit would touch {name} in a way that is not allowed; nothing was published")
        for line in _git(repo, "diff", "--cached", "--numstat").splitlines():
            _added, removed, name = line.split("\t")
            if allowed.get(name) == "grown" and removed != "0":
                raise PublishError(f"{name}: a published line would be removed; nothing was published")
        _git(repo, "commit", "-q", "-m", f"{COMMIT_PREFIX}{day.isoformat()}{title}")
    except Exception as exc:  # also a full disk in the middle of the copy: track-record/ goes back as it was
        tidy(repo)
        if isinstance(exc, PublishError):
            raise
        raise PublishError(f"publishing failed half-way ({type(exc).__name__}); track-record/ was put back") from exc
    commit = _git(repo, "rev-parse", "HEAD").strip()
    if push:
        _send_or_say(repo, commit, changes)
    return commit, changes


def _send_or_say(repo: Path, commit: str | None, changes: list[Change]) -> None:
    try:
        send(repo)
    except PublishError as exc:
        raise NotSent(f"the commit is made but GitHub did not receive it ({exc})", commit, changes) from None
