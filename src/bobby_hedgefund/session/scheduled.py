"""`bobby-round`: the start of the daily round on weekdays, without the owner (docs/decisions/0003, update 2026-12-29).

A timer runs this at 08:30, and once more shortly after the machine starts. It decides whether today needs a round,
waits for last night's jobs, starts **one fresh Claude Code session** with the round's command, and watches it until
the round is done. It runs no step of the round itself and decides nothing about it: every check of `bobby-session
start` holds as for any other round.

- A round day is a day the US market is open: Monday to Friday, without the exchange's holidays.
- Nothing starts after 13:00 Amsterdam time, so a round is always published before 14:00, in time for that day's
  opening price, also in the weeks in which the US market opens at 14:30 here.
- A day that has a round, or on which somebody else started one, gets no second one. A round that broke off is
  reported, not started again.
- Whatever goes wrong is told to the owner by a phone message, once. A round that went well sends none.
- It runs on one machine only: the one `systemd/install.sh` was last run on. A copy of the data folder on another
  machine does not start rounds there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time as clock
from collections.abc import Callable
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
LAST_DAY = date(2027, 6, 27)  # 26 weeks from 2026-12-28 (docs/SPEC.md section 9): then the owner decides
MODEL, EFFORT = "claude-opus-5-6", "high"
TICKET = "scheduled-start.json"  # the check asked-by-owner accepts the sentence below only right after this is written
NOTES = "scheduled.jsonl"  # what this program did and told, one line each
MACHINE = "scheduled-machine"
UNFINISHED = timedelta(minutes=60)  # a round that is not done this long after its start broke off
WATCH = timedelta(minutes=75)  # up to five minutes of preparation, 45 of the round, and room
QUIET_ENDS = timedelta(minutes=5)  # a session that does nothing for this long has stopped
TRY_AGAIN = timedelta(minutes=30)  # after a refused start, once
TITLE = "Bobby round"
STOPPED = "No round today: the STOP file is in the data folder."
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
    """Claude Code's list of the sessions in the project folder; None when it cannot be had right now."""
    try:
        done = subprocess.run(
            ["claude", "agents", "--json", "--all", "--cwd", str(project_dir())],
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


def online() -> bool:
    """Does GitHub answer for this repository? A round that cannot publish would be refused."""
    try:
        done = subprocess.run(
            ["git", "ls-remote", "--quiet", "origin", "refs/heads/main"],
            cwd=project_dir(),
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            check=False,
        )
        return done.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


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
    online: Callable[[], bool] = online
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
    if not calendar.is_trading_day(day):  # a year the list does not hold raises: the owner hears that too
        return Verdict("quiet", "the US market is closed today: no round")
    if day > LAST_DAY:
        if calendar.trading_days(LAST_DAY + timedelta(days=1), day) == [day]:
            return Verdict("tell", "The 26 weeks are over, so no round starts by itself any more. Your decision now.")
        return Verdict("quiet", "the 26 weeks are over")
    if local.time() < FIRST:
        return Verdict("quiet", f"before {FIRST:%H:%M}: the timer comes back then")
    try:
        here = (paths.data_dir() / MACHINE).read_text(encoding="utf-8").strip() == world.machine()
    except OSError:
        here = False
    if not here:
        return Verdict(
            "tell",
            "No round today: the scheduled start was not switched on for this machine. After a move: run "
            "systemd/install.sh in the project folder here, and switch the timer off on the old machine.",
        )
    if (folder / "published.json").exists():
        return Verdict("quiet", "today's round is done")
    state = _json(folder / "state.json")
    if state:
        started = datetime.fromisoformat(str(state["start"]).replace("Z", "+00:00"))
        if now - started < UNFINISHED:
            return Verdict("wait", "a round of today is running")
        return Verdict("tell", f"Today's round started at {_clock(started)} but never finished.")
    if (paths.data_dir() / paths.STOP_FILE).exists():
        return Verdict("tell", STOPPED)
    late = local.time() >= LAST and mode == paths.LIVE  # a try-out may run at any hour
    # Asked before the start, because a refused start is written to the public log and these mend themselves.
    wrong = steps.jobs_state(now)
    if not wrong and mode == paths.LIVE and not world.online():
        wrong = ["GitHub cannot be reached"]
    if late:
        if _told(now):
            return Verdict("quiet", "no round today, and the owner knows why")
        why = "; ".join(wrong) or "the machine was off or busy this morning"
        return Verdict("tell", f"No round started today before {LAST:%H:%M}: {why}. {ASK}")
    if wrong:
        return Verdict("wait", "; ".join(wrong))
    return Verdict("start", "")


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
    """Until the round is done, its session stops, or it takes too long. "wait" means: the start was refused."""
    day = launched.astimezone(calendar.AMSTERDAM).date()
    root = paths.mode_root(mode)
    folder = root / "rounds" / day.isoformat()
    since = launched - timedelta(seconds=5)
    seen_busy = world.now()
    while True:
        now = world.now()
        published = _json(folder / "published.json")
        if (folder / "done.json").exists():
            if mode == paths.LIVE and not published.get("sent"):
                return Verdict(
                    "tell", "Today's round is done, but GitHub did not get it. The next round sends it first."
                )
            return Verdict("quiet", "the round is done")
        listed = world.sessions()
        ours = [s for s in listed or [] if s.get("name") == name and s.get("startedAt", 0) >= since.timestamp() * 1000]
        if listed is None or any(s.get("status") == "busy" for s in ours):
            seen_busy = now
        if now - seen_busy >= QUIET_ENDS:
            if published:
                return Verdict("quiet", "the round is published; only its last step did not run")
            refused = refusal_since(root, since)
            if refused and not (folder / "state.json").exists():
                return Verdict("wait", refused)
            return Verdict("tell", f"Today's round stopped before it was done. {refused or ASK}".strip())
        if now - launched >= WATCH:
            return Verdict("tell", "Today's round is taking far too long: it hangs, or waits for something.")
        world.sleep(30)


def run(mode: str, world: World) -> int:
    """Returns 0 when all is well or the owner was told; anything else makes systemd send its own message."""
    refused = ""
    waited = ""
    while True:
        found = verdict(mode, world)
        if found.what == "wait":
            if found.why != waited:
                print(f"waiting: {found.why}", flush=True)
                waited = found.why
            world.sleep(120)
            continue
        if found.what == "start":
            launched = world.now()
            day = launched.astimezone(calendar.AMSTERDAM).date()
            name = f"bobby-hedgefund: round {day.isoformat()}"
            ticket = paths.data_dir() / TICKET
            temporary = ticket.with_name(f".{TICKET}-{os.getpid()}")
            temporary.write_text(json.dumps({"day": day.isoformat(), "time": launched.timestamp()}) + "\n")
            temporary.replace(ticket)
            _note(launched, "start", name)
            try:
                world.launch(name, prompt(day))
                found = watch(mode, world, name, launched)
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"{type(exc).__name__}: {exc}")
                found = Verdict("tell", f"Claude Code could not start today's round. {ASK}")
            finally:
                ticket.unlink(missing_ok=True)
            if found.what == "wait":
                if refused:
                    found = Verdict("tell", f"Today's round was refused twice: {found.why}")
                else:  # a second try, as record 0003 allows after a refused start
                    refused = found.why
                    print(f"refused: {refused}; once more in {TRY_AGAIN.seconds // 60} minutes", flush=True)
                    world.sleep(TRY_AGAIN.total_seconds())
                    continue
        now = world.now()
        print(f"{found.what}: {found.why}", flush=True)
        if found.why == STOPPED:
            steps.check_stop_file(paths.mode_root(mode), now)  # its coming is noted for the log (record 0003)
        if found.what == "quiet":
            return 0
        if refused and refused not in found.why:
            found.why += f" An earlier start was refused: {refused}"
        text = found.why[:400]
        if _told(now, text):
            print("the owner was told this today already")
            return 0
        if not world.message(text):
            print("the phone message could not be sent")
            return 1
        _note(now, "told", text)
        return 0


def _note(now: datetime, what: str, why: str) -> None:
    with open(paths.data_dir() / NOTES, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"time": iso(now), "what": what, "why": why}) + "\n")


def _told(now: datetime, text: str | None = None) -> bool:
    """Was the owner told this today (without a text: told anything)? This program runs again after every start of
    the machine, and one message a day about one thing is enough."""
    try:
        lines = [
            json.loads(x) for x in (paths.data_dir() / NOTES).read_text(encoding="utf-8").splitlines() if x.strip()
        ]
    except (OSError, ValueError):
        return False
    today = iso(now)[:10]
    told = [str(x.get("why")) for x in lines if x.get("what") == "told" and str(x.get("time"))[:10] == today]
    return bool(told) if text is None else text in told


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bobby-round", description="The start of the daily round on weekdays.")
    parser.add_argument("command", choices=("run", "check", "here"), help=(
        "run: what the timer does; check: say what it would do now, and do nothing; "
        "here: from now on this is the machine that starts the rounds (systemd/install.sh runs this)"
    ))  # fmt: skip
    parser.add_argument("--pilot", action="store_true", help="a try-out: a pilot round, also without the file LIVE")
    args = parser.parse_args(argv)
    if args.command == "here":
        (paths.data_dir() / MACHINE).write_text(machine() + "\n", encoding="utf-8")
        print("this machine starts the daily round")
        return 0
    try:
        mode = paths.check_mode(paths.PILOT if args.pilot else paths.LIVE)
        if args.command == "check":
            found = verdict(mode, World())
            print(f"{found.what}: {found.why or 'a round would start now'}")
            return 0
        return run(mode, World())
    except (paths.ModeError, calendar.CalendarError) as exc:
        print(f"NOT DONE: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
