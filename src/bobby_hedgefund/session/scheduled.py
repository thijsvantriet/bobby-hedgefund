"""`bobby-round`: the start of the daily round on weekdays, without the owner (docs/decisions/0003, update 2026-12-29).

A timer runs this at 08:30, and another one five minutes after the machine starts. It decides whether today needs a
round, waits for last night's jobs, starts **one fresh Claude Code session** with the round's command, and watches it
until the round is done. It runs no step of the round itself and decides nothing about it: every check of `bobby-session
start` holds as for any other round.

- A round day is a day the US market is open: Monday to Friday, without the exchange's holidays.
- Nothing starts after 13:00 Amsterdam time, so a round is always published before 14:00, in time for that day's
  opening price, also in the weeks in which the US market opens at 14:30 here.
- A day that has a round, or on which somebody else started one, gets no second one. A round that broke off is
  reported, not started again. A day that was lost without anybody hearing it is told on the next round day.
- Whatever goes wrong is told to the owner by a phone message, once. A round that went well sends none.
- It starts rounds only on the machine named in the data folder (`bobby-round here`), so a copy of that folder on
  another machine starts nothing there. It cannot see whether another machine is switched on as well: at a move, the
  timer on the old one must be switched off first (README, "Moving to another machine").
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time as clock
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from .. import paths
from ..archive.store import iso, utcnow
from ..funds import calendar
from . import steps

FIRST = time(8, 30)  # after the price download of 07:30; the same time as in systemd/bobby-round.timer
LAST = time(13, 0)  # a round takes at most 45 minutes, and must be public by 14:00
FIRST_DAY = date(2026, 12, 28)  # the first real round
LAST_DAY = date(2027, 6, 27)  # 26 weeks from 2026-12-28 (docs/SPEC.md section 9): then the owner decides
MODEL, EFFORT = "claude-opus-5-6", "high"
TICKET = "scheduled-start.json"  # the check asked-by-owner accepts the sentence below only right after this is written
NOTES = "scheduled.jsonl"  # what this program did and told, one line each
MACHINE = "scheduled-machine"
UNFINISHED = timedelta(minutes=60)  # a round that is not done this long after its start broke off
WATCH = timedelta(minutes=75)  # up to five minutes of preparation, 45 of the round, and room
QUIET_ENDS = timedelta(minutes=5)  # a session that does nothing for this long has stopped
TRY_AGAIN = timedelta(minutes=30)  # after a refused start, once
PATIENCE = timedelta(minutes=30)  # how long it waits before it tells the owner what for
UNIT = "bobby-round.service"
LONGEST = 400  # letters in a phone message
TITLE = "Bobby round"
RUNNING = "a round of today is running"
STOPPED = "No round today: the STOP file is in the data folder."
NOT_SENT = "Today's round is done, but GitHub did not get it. The next round sends it first."
OVER = "The 26 weeks are over, so no round starts by itself any more. Your decision now."
ASK = "To run it today after all: ask the master session."


def prompt(day: date) -> str:
    """The command and the owner's standing request, word for word as `.claude/hooks/bobby_hooks.py` accepts it."""
    return (
        f"/bobbyhedgefund-day Scheduled weekday start on {day.isoformat()}. The owner asked for this on 2026-12-29: "
        '"can you automatically start a hedgefund session at the start of each weekday?"'
    )


def project_dir() -> Path:
    return Path(os.environ.get("BOBBY_PROJECT_DIR") or Path.home() / "projects" / "bobby-hedgefund")


def machine() -> str:
    """This machine, as a fingerprint (the number itself is meant to stay private)."""
    return hashlib.sha256(b"bobby-round\n" + Path("/etc/machine-id").read_bytes().strip()).hexdigest()[:16]


@dataclass
class Verdict:
    what: str  # "start", "wait", "tell" (nothing starts, and the owner hears why) or "quiet"
    why: str


class BusyError(Exception):
    pass


@contextlib.contextmanager
def alone() -> Iterator[None]:
    """One copy of this program at a time."""
    with open(paths.data_dir() / ".scheduled.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise BusyError("bobby-round is running already") from None
        yield


def run_by_the_timer() -> bool:
    """Is this the timer's service? So nobody starts a real round by trying this command in a terminal."""
    try:
        text = Path("/proc/self/cgroup").read_text(encoding="utf-8")
    except OSError:
        return False
    return any(line.endswith("/" + UNIT) for line in text.splitlines())


# ---------------------------------------------------------------- the world outside


def launch(name: str, text: str) -> None:
    """Start the round's session in the background. In a scope of its own: Claude Code's background program may be
    started by this very command, hosts other sessions too, and must not end when this service does."""
    done = subprocess.run(
        [
            *("systemd-run", "--user", "--scope", "--collect", "--quiet", "--"),
            *("claude", "--bg", "--name", name, "--model", MODEL, "--effort", EFFORT),
            *("--permission-mode", "auto", text),
        ],
        cwd=project_dir(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    print((done.stdout + done.stderr).strip()[:2000])
    if done.returncode:
        raise OSError("Claude Code did not start the session")


def sessions() -> list[dict[str, Any]] | None:
    """Claude Code's list of all sessions; None when it cannot be had right now. Not narrowed with `--cwd`: that gave an
    empty list for a session in a worktree (2.1.358, seen 2026-12-29), and the round's session is found by its name."""
    try:
        done = subprocess.run(
            ["claude", "agents", "--json", "--all"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        found = json.loads(done.stdout)
        return [s for s in found if isinstance(s, dict)] if isinstance(found, list) else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _works(*command: str) -> bool:
    """Run a command in the project folder without keeping or showing anything it prints."""
    nothing = subprocess.DEVNULL
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        done = subprocess.run(
            command, cwd=project_dir(), env=environment, stdin=nothing, stdout=nothing, stderr=nothing, timeout=60
        )
        return done.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def unreachable() -> str:
    """Why a round could not publish now; empty when it could. The login is tried as well: reading a public repository
    needs none, and on a machine with a desktop it is locked away after a restart until somebody logs in there."""
    if not _works("gh", "auth", "token"):
        return "the GitHub login cannot be read (log in on the machine's own screen after a restart, or: gh auth login)"
    if not _works("git", "ls-remote", "--quiet", "origin", "refs/heads/main"):
        return "GitHub cannot be reached"
    return ""


def message(text: str) -> bool:
    """A phone message through Home Assistant, which may still be starting: try for up to ten minutes."""
    for attempt in range(20):
        if attempt:
            clock.sleep(30)
        try:
            script = Path.home() / "server" / "tools" / "send_ha_message.sh"
            done = subprocess.run([str(script), TITLE, text], capture_output=True, timeout=60, check=False)
            if done.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    return False


@dataclass
class World:
    """The clock and everything outside this program, so that the tests can replace it."""

    now: Callable[[], datetime] = utcnow
    sleep: Callable[[float], None] = clock.sleep
    launch: Callable[[str, str], None] = launch
    sessions: Callable[[], list[dict[str, Any]] | None] = sessions
    unreachable: Callable[[], str] = unreachable
    message: Callable[[str], bool] = message
    machine: Callable[[], str] = machine


# ---------------------------------------------------------------- does today need a round?


def _json(path: Path) -> dict[str, Any]:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def verdict(mode: str, world: World) -> Verdict:
    now = world.now()
    local = now.astimezone(calendar.AMSTERDAM)
    day, root = local.date(), paths.mode_root(mode)
    folder = root / "rounds" / day.isoformat()
    if day > LAST_DAY:
        return Verdict("quiet", "the 26 weeks are over") if _told(None, OVER) else Verdict("tell", OVER)
    if not calendar.is_trading_day(day):
        return Verdict("quiet", "the US market is closed today: no round")
    if local.time() < FIRST:
        return Verdict("quiet", f"before {FIRST:%H:%M}: the timer comes back then")
    try:
        here = (paths.data_dir() / MACHINE).read_text(encoding="utf-8").strip() == world.machine()
    except OSError:
        here = False
    if not here:
        return Verdict(
            "tell",
            "No round today: the scheduled start was not switched on for this machine. After a move: switch the timer "
            "off on the old machine, then run here: bobby-round here --moved",
        )
    published = _json(folder / "published.json")
    if published:
        return _done(mode, published, "today's round is done")
    state = _json(folder / "state.json")
    if state:
        started = datetime.fromisoformat(str(state["start"]))
        # The one restart keeps the first start time, so after an hour its session decides: does it still write?
        project, session = Path(str(state.get("project"))), str(state.get("session_id"))
        if now - started < UNFINISHED or steps.session_is_live(project, session, now.timestamp()):
            return Verdict("wait", RUNNING)
        return Verdict("tell", f"Today's round started at {_clock(started)} but never finished. {ASK}")
    if (paths.data_dir() / paths.STOP_FILE).exists():
        return Verdict("tell", STOPPED)
    # Asked before the start, because a refused start is written to the public log and these mend themselves.
    wrong = "; ".join(steps.jobs_state(now))
    if not wrong and mode == paths.LIVE:
        wrong = world.unreachable()
    if local.time() >= LAST and mode == paths.LIVE:  # a try-out may run at any hour
        why = wrong or "nothing ran this morning (the machine or the timer was off)"
        return Verdict("tell", f"No round started today before {LAST:%H:%M}: {why}. {ASK}")
    return Verdict("wait", wrong) if wrong else Verdict("start", "")


def _done(mode: str, published: dict[str, Any], why: str) -> Verdict:
    unsent = mode == paths.LIVE and not published.get("sent")
    return Verdict("tell", NOT_SENT) if unsent else Verdict("quiet", why)


def lost_day(world: World) -> str:
    """A sentence about the round day before today, when it has no published round and the owner heard nothing then."""
    day = _day(world.now()) - timedelta(days=1)
    while day >= FIRST_DAY and not calendar.is_trading_day(day):
        day -= timedelta(days=1)
    folder = paths.mode_root(paths.LIVE) / "rounds" / day.isoformat()
    if day < FIRST_DAY or (folder / "published.json").exists() or _told(day, final=True):
        return ""
    return f"There was no finished round on {day:%A} {day.day} {day:%B}: that day is skipped."


def _clock(when: datetime) -> str:
    return f"{when.astimezone(calendar.AMSTERDAM):%H:%M}"


# ---------------------------------------------------------------- start it and watch it


def refusal_since(root: Path, since: datetime) -> str:
    """Why `bobby-session start` refused, when it did after `since`."""
    try:
        lines = (root / "rounds" / "pending.jsonl").read_text(encoding="utf-8").splitlines()
        found = [json.loads(line) for line in lines if line.strip()]
    except (OSError, ValueError):
        return ""
    said = [f["body"] for f in found if f.get("kind") == "refusal" and f["body"].get("when", "") >= iso(since)]
    return str(said[-1].get("reason") or "no reason given") if said else ""


def watch(mode: str, world: World, name: str, launched: datetime) -> Verdict:
    """Until the round is done, its session stops, or it takes too long. "wait": the start was refused. "start": look
    again from the beginning, because somebody else's round got in first."""
    root = paths.mode_root(mode)
    folder = root / "rounds" / _day(launched).isoformat()
    since = launched - timedelta(seconds=5)
    seen_busy = world.now()
    while True:
        now = world.now()
        published = _json(folder / "published.json")
        if (folder / "done.json").exists():
            return _done(mode, published, "the round is done")
        listed = world.sessions()
        ours = [s for s in listed or [] if s.get("name") == name and s.get("startedAt", 0) >= since.timestamp() * 1000]
        if listed is None or any(s.get("status") == "busy" for s in ours):
            seen_busy = now
        if now - seen_busy >= QUIET_ENDS:
            if published:
                return _done(mode, published, "the round is published; only its last step did not run")
            refused, state = refusal_since(root, since), _json(folder / "state.json")
            if refused and not state:
                return Verdict("wait", refused)
            if refused and state.get("session_id") not in [s.get("sessionId") for s in ours]:
                return Verdict("start", "somebody else started today's round")
            return Verdict("tell", f"Today's round stopped before it was done. {refused or ASK}")
        if now - launched >= WATCH:
            return Verdict("tell", "Today's round is taking far too long: it hangs, or waits for something.")
        world.sleep(30)


def start(mode: str, world: World) -> Verdict:
    """Announce the start to the check asked-by-owner, open the session, and watch it."""
    launched = world.now()
    day = _day(launched)
    name = f"bobby-hedgefund: round {day.isoformat()}"
    ticket = paths.data_dir() / TICKET
    temporary = ticket.with_name(f".{TICKET}-{os.getpid()}")
    temporary.write_text(json.dumps({"day": day.isoformat(), "time": launched.timestamp()}) + "\n", encoding="utf-8")
    temporary.replace(ticket)
    _note(launched, "start", name)
    try:
        world.launch(name, prompt(day))
        return watch(mode, world, name, launched)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"{type(exc).__name__}: {exc}")
        return Verdict("tell", f"Claude Code could not start today's round. {ASK}")
    finally:
        ticket.unlink(missing_ok=True)


def run(mode: str, world: World) -> int:
    """Returns 0 when all is well or the owner was told; anything else makes systemd send its own message."""
    refused = waited = ""
    began = world.now()
    found = verdict(mode, world)
    if mode == paths.LIVE and found.what in ("start", "wait") and (lost := lost_day(world)):
        _tell(world, lost, final=False)
    while True:
        if found.what == "wait":
            if found.why != waited:
                print(f"waiting: {found.why}", flush=True)
                waited = found.why
            text = (
                f"Today's round is waiting: {found.why}. It starts by itself when that is solved before {LAST:%H:%M}."
            )
            late = world.now() - began >= PATIENCE
            if late and found.why != RUNNING and not _told(_day(world.now()), text[:LONGEST]):
                _tell(world, text, final=False)
            world.sleep(120)
        elif found.what == "start":
            found = start(mode, world)
            if found.what == "wait":
                if refused:
                    found = Verdict("tell", f"Today's round was refused twice: {found.why}")
                    continue
                refused = found.why  # one more try, as record 0003 allows after a refused start
                print(f"refused: {refused}; once more in {TRY_AGAIN.seconds // 60} minutes", flush=True)
                world.sleep(TRY_AGAIN.total_seconds())
            elif found.what != "start":
                continue
        else:
            break
        found = verdict(mode, world)
    print(f"{found.what}: {found.why}", flush=True)
    if found.what == "quiet":
        return 0
    if found.why == STOPPED:
        steps.check_stop_file(paths.mode_root(mode), world.now())  # its coming is noted for the log (record 0003)
    text = found.why
    if refused and refused not in text:
        text = f"Today's round was refused: {refused}. It did not start after that either. {ASK}"
    if _told(_day(world.now()), text[:LONGEST]):
        print("the owner was told this today already")
        return 0
    return 0 if _tell(world, text) else 1


# ---------------------------------------------------------------- what was done and told


def _day(when: datetime) -> date:
    return when.astimezone(calendar.AMSTERDAM).date()


def _tell(world: World, text: str, final: bool = True) -> bool:
    """`final`: this message is how the day ended. The others (it waits; yesterday was lost) say nothing about that."""
    if not world.message(text[:LONGEST]):
        print("the phone message could not be sent", flush=True)
        return False
    _note(world.now(), "told" if final else "told-so-far", text[:LONGEST])
    return True


def _note(now: datetime, what: str, why: str) -> None:
    with open(paths.data_dir() / NOTES, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": iso(now), "what": what, "why": why}) + "\n")


def _told(day: date | None, text: str | None = None, final: bool = False) -> bool:
    """Was the owner told this (without a text: anything; `final`: how the day ended) on this day (or ever)?"""
    try:
        lines = [
            json.loads(x) for x in (paths.data_dir() / NOTES).read_text(encoding="utf-8").splitlines() if x.strip()
        ]
    except (OSError, ValueError):
        return False
    return any(
        x.get("what") in (("told",) if final else ("told", "told-so-far"))
        and (text is None or x.get("why") == text)
        and (day is None or _day(datetime.fromisoformat(x["time"])) == day)
        for x in lines
    )


def here(moved: bool) -> int:
    """Name this machine as the one that starts the rounds."""
    path = paths.data_dir() / MACHINE
    named = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    if named and named != machine() and not moved:
        print(
            "NOT DONE: another machine starts the daily round, and two may never do that together. First switch the "
            "timer off there (systemctl --user disable --now bobby-round.timer bobby-round-boot.timer), then run here: "
            "bobby-round here --moved"
        )
        return 1
    path.write_text(machine() + "\n", encoding="utf-8")
    print("this machine starts the daily round")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bobby-round", description="The start of the daily round on weekdays.")
    parser.add_argument("command", choices=("run", "check", "here"), help=(
        "run: what the timer does; check: say what it would do now, and do nothing; "
        "here: from now on this is the machine that starts the rounds (systemd/install.sh runs this)"
    ))  # fmt: skip
    parser.add_argument("--pilot", action="store_true", help="a try-out in a data folder without the file LIVE")
    parser.add_argument(
        "--moved", action="store_true", help="with here: the timer on the other machine is switched off"
    )
    args = parser.parse_args(argv)
    if args.command == "here":
        return here(args.moved)
    try:
        mode = paths.check_mode(paths.PILOT if args.pilot else paths.LIVE)
        if args.command == "check":
            found = verdict(mode, World())
            print(f"{found.what}: {found.why or 'a round would start now'}")
            return 0
        if mode == paths.PILOT and paths.current_mode() == paths.LIVE:
            print(
                "NOT DONE: the file LIVE is there, so the session would run a real round; try it in another data folder"
            )
            return 1
        if mode == paths.LIVE and not run_by_the_timer():
            print(f"NOT DONE: a real round starts this way only from the timer's service ({UNIT})")
            return 1
        with alone():
            return run(mode, World())
    except (paths.ModeError, calendar.CalendarError, BusyError) as exc:
        print(f"NOT DONE: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
