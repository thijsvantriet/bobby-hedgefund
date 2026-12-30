"""The scheduled start of the daily round: which days, no second round, and that the owner hears what goes wrong."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from bobby_hedgefund.archive.store import iso
from bobby_hedgefund.session import scheduled, steps
from bobby_hedgefund.session.scheduled import World

WED = datetime(2027, 1, 6, 7, 30, tzinfo=UTC)  # a Wednesday, 08:30 in Amsterdam


class Fake:
    """A clock that only moves when the program sleeps, and a round that behaves as the test says."""

    def __init__(self, data: Path, now: datetime) -> None:
        self.data, self.time = data, now
        self.launched: list[tuple[datetime, str, str]] = []
        self.said: list[str] = []
        self.events: list[tuple[datetime, Any]] = []  # what happens at a later moment
        self.after_launch: Any = lambda: None
        self.busy = False
        self.unreachable = ""
        self.phone = True
        self.ticket_seen: list[bool] = []

    def now(self) -> datetime:
        return self.time

    def sleep(self, seconds: float) -> None:
        self.time += timedelta(seconds=seconds)
        for item in [e for e in self.events if e[0] <= self.time]:
            self.events.remove(item)
            item[1]()

    def after(self, minutes: float, what: Any) -> None:
        self.events.append((self.time + timedelta(minutes=minutes), what))

    def launch(self, name: str, text: str) -> None:
        self.ticket_seen.append((self.data / scheduled.TICKET).exists())
        self.launched.append((self.time, name, text))
        self.busy = True
        self.after_launch()

    def sessions(self) -> list[dict[str, Any]]:
        when = {"startedAt": int(self.launched[-1][0].timestamp() * 1000)} if self.launched else {}
        return [
            {"name": "something else", "status": "busy", "startedAt": 9e15},
            *(
                [{"name": self.launched[-1][1], "sessionId": "ours", "status": "busy" if self.busy else "idle", **when}]
                if when
                else []
            ),
        ]

    def message(self, text: str) -> bool:
        if self.phone:
            self.said.append(text)
        return self.phone

    @property
    def folder(self) -> Path:
        return self.data / "rounds" / self.time.date().isoformat()

    def write(self, name: str, body: dict[str, Any]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_text(json.dumps(body))

    def finish(self, sent: bool = True) -> None:
        self.write("published.json", {"commit": "c", "sent": sent})
        self.write("done.json", {"commit": "c"})
        self.busy = False

    def refuse(self, why: str) -> None:
        line = {"kind": "refusal", "body": {"when": iso(self.time), "reason": why}}
        (self.data / "rounds").mkdir(exist_ok=True)
        with open(self.data / "rounds" / "pending.jsonl", "a") as fh:
            fh.write(json.dumps(line) + "\n")
        self.busy = False

    def run(self) -> int:
        return scheduled.run("live", World(
            now=self.now, sleep=self.sleep, launch=self.launch, sessions=self.sessions,
            unreachable=lambda: self.unreachable, message=self.message, machine=lambda: "this one",
        ))  # fmt: skip


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fake:
    monkeypatch.setenv("BOBBY_DATA_DIR", str(tmp_path))
    (tmp_path / "LIVE").touch()
    (tmp_path / scheduled.MACHINE).write_text("this one\n")
    monkeypatch.setattr(steps, "jobs_state", lambda now: [])
    for day in ("2027-01-05", "2027-01-08", "2027-06-24"):  # the round days before the tests' days
        (tmp_path / "rounds" / day).mkdir(parents=True)
        (tmp_path / "rounds" / day / "published.json").write_text('{"sent": true}')
    return Fake(tmp_path, WED)


def test_a_normal_day_starts_one_round_and_says_nothing(fake: Fake) -> None:
    fake.after_launch = lambda: fake.after(11, fake.finish)
    assert fake.run() == 0
    assert [(w, n) for w, n, _ in fake.launched] == [(WED, "bobby-hedgefund: round 2027-01-06")]
    assert fake.launched[0][2] == scheduled.prompt(date(2027, 1, 6)) and fake.ticket_seen == [True]
    assert not (fake.data / scheduled.TICKET).exists()
    assert fake.said == [] and fake.time - WED < timedelta(minutes=13)
    assert fake.run() == 0 and len(fake.launched) == 1  # the machine restarts later that day


@pytest.mark.parametrize(
    "when",
    [
        datetime(2027, 1, 9, 7, 30, tzinfo=UTC),  # Saturday
        datetime(2027, 1, 10, 7, 30, tzinfo=UTC),  # Sunday
        datetime(2027, 1, 1, 7, 30, tzinfo=UTC),  # New Year's Day, a Friday
        datetime(2027, 1, 18, 7, 30, tzinfo=UTC),  # a Monday on which the US market is closed
        datetime(2027, 1, 6, 5, 0, tzinfo=UTC),  # a start of the machine at 06:00
    ],
)
def test_quiet_days_and_hours(fake: Fake, when: datetime) -> None:
    fake.time = when
    assert fake.run() == 0 and fake.launched == [] and fake.said == []


def test_the_summer_time_and_the_last_day(fake: Fake) -> None:
    fake.time = datetime(2027, 6, 25, 6, 30, tzinfo=UTC)  # the last Friday, 08:30 in summer time
    fake.after_launch = lambda: fake.after(11, fake.finish)
    assert fake.run() == 0 and len(fake.launched) == 1 and fake.said == []
    fake.time = datetime(2027, 6, 28, 6, 30, tzinfo=UTC)
    assert fake.run() == 0 and len(fake.launched) == 1 and "26 weeks are over" in fake.said[0]
    for day in (datetime(2027, 6, 29, 6, 30, tzinfo=UTC), datetime(2028, 1, 4, 7, 30, tzinfo=UTC)):
        fake.time = day
        assert fake.run() == 0 and len(fake.said) == 1  # told once, for good


def test_it_waits_for_a_late_job_and_for_the_internet(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    ready = WED + timedelta(minutes=20)
    monkeypatch.setattr(steps, "jobs_state", lambda now: [] if now >= ready else ["the prices is busy"])
    fake.unreachable = "the GitHub login cannot be read"
    fake.after(150, lambda: setattr(fake, "unreachable", ""))
    fake.after_launch = lambda: fake.after(11, fake.finish)
    assert fake.run() == 0
    # Told after half an hour, once per reason, so that the owner can still do something about it.
    assert len(fake.said) == 1 and "waiting: the GitHub login cannot be read" in fake.said[0]
    assert timedelta(minutes=150) <= fake.launched[0][0] - WED < timedelta(minutes=155)


def test_nothing_starts_after_one_o_clock(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(steps, "jobs_state", lambda now: ["the prices job has no good run in the last 30 hours"])
    assert fake.run() == 0 and fake.launched == []
    assert len(fake.said) == 2 and all("prices job has no good run" in said for said in fake.said)
    assert "is waiting" in fake.said[0] and "No round started today before 13:00" in fake.said[1]


def test_a_machine_that_was_off_until_the_evening(fake: Fake) -> None:
    fake.time = datetime(2027, 1, 6, 18, 0, tzinfo=UTC)
    assert fake.run() == 0 and fake.launched == []
    assert "nothing ran this morning" in fake.said[0] and "ask the master" in fake.said[0]


def test_a_stop_file_and_another_machine(fake: Fake) -> None:
    (fake.data / "STOP").touch()
    assert fake.run() == 0 and fake.launched == [] and "STOP" in fake.said[0]
    assert '"state": "on"' in (fake.data / "rounds" / "pending.jsonl").read_text()  # noted for the log
    (fake.data / "STOP").unlink()
    (fake.data / scheduled.MACHINE).write_text("the old laptop\n")
    assert fake.run() == 0 and fake.launched == [] and "this machine" in fake.said[1]
    (fake.data / scheduled.MACHINE).unlink()
    assert fake.run() == 0 and fake.launched == [] and len(fake.said) == 2  # the same message only once a day


def test_a_round_somebody_else_started(fake: Fake) -> None:
    fake.write("state.json", {"start": iso(WED - timedelta(minutes=2))})
    fake.after(9, fake.finish)
    assert fake.run() == 0 and fake.launched == [] and fake.said == []


def test_a_round_started_by_hand_that_gets_in_first(fake: Fake) -> None:
    def beaten() -> None:
        fake.write("state.json", {"start": iso(fake.time), "session_id": "theirs"})
        fake.refuse("another session is starting a round right now")
        fake.after(10, fake.finish)

    fake.after_launch = lambda: fake.after(1, beaten)
    assert fake.run() == 0 and len(fake.launched) == 1 and fake.said == []


def test_a_restart_that_still_writes_after_an_hour_is_running(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    fake.write("state.json", {"start": iso(WED - timedelta(minutes=70)), "session_id": "s", "project": "/p"})
    monkeypatch.setattr(steps, "session_is_live", lambda project, session, now: True)
    fake.after(9, fake.finish)
    assert fake.run() == 0 and fake.launched == [] and fake.said == []


def test_a_day_that_was_lost_in_silence_is_told_once(fake: Fake) -> None:
    (fake.data / "rounds" / "2027-01-08" / "published.json").unlink()
    fake.time = datetime(2027, 1, 11, 7, 30, tzinfo=UTC)  # Monday; the machine was off all Friday
    fake.after_launch = lambda: fake.after(11, fake.finish)
    assert fake.run() == 0 and len(fake.launched) == 1
    assert fake.said == ["There was no finished round on Friday 8 January: that day is skipped."]
    # Tuesday too is lost, after a message that it was waiting: neither that nor Monday's message counts for it.
    fake.time = datetime(2027, 1, 12, 7, 30, tzinfo=UTC)
    scheduled._note(fake.time, "told-so-far", "Today's round is waiting")
    fake.time = datetime(2027, 1, 13, 7, 30, tzinfo=UTC)
    assert fake.run() == 0 and len(fake.said) == 2 and "Tuesday 12 January" in fake.said[1]


def test_a_round_that_broke_off_before_a_restart_of_the_machine(fake: Fake) -> None:
    fake.write("state.json", {"start": iso(WED)})
    fake.time += timedelta(minutes=20)
    assert fake.run() == 0 and fake.launched == []
    assert len(fake.said) == 1 and fake.said[0].startswith("Today's round started at 08:30 but never finished.")


def test_a_refused_start_is_tried_once_more(fake: Fake) -> None:
    def second() -> None:
        fake.after_launch = lambda: fake.after(11, fake.finish)

    fake.after_launch = lambda: (fake.after(1, lambda: fake.refuse("GitHub is ahead: git pull")), second())
    assert fake.run() == 0 and len(fake.launched) == 2 and fake.said == []


def test_a_start_that_is_refused_twice_is_told(fake: Fake) -> None:
    fake.after_launch = lambda: fake.after(1, lambda: fake.refuse("GitHub is ahead: git pull"))
    assert fake.run() == 0 and len(fake.launched) == 2
    assert fake.said == ["Today's round was refused twice: GitHub is ahead: git pull"]


def test_a_round_that_stops_halfway_or_hangs(fake: Fake) -> None:
    def halfway() -> None:
        fake.write("state.json", {"start": iso(fake.time)})
        fake.busy = False

    fake.after_launch = lambda: fake.after(6, halfway)
    assert fake.run() == 0 and len(fake.launched) == 1 and "stopped before it was done" in fake.said[0]
    (fake.folder / "state.json").unlink()
    fake.after_launch = lambda: None  # busy for ever
    assert fake.run() == 0 and "far too long" in fake.said[1]


def test_a_round_github_did_not_get_and_a_start_that_fails(fake: Fake) -> None:
    fake.after_launch = lambda: fake.after(11, lambda: fake.finish(sent=False))
    assert fake.run() == 0 and "GitHub did not get it" in fake.said[0]
    (fake.folder / "done.json").unlink()  # the same when only the last step did not run, or somebody else started it
    assert fake.run() == 0 and len(fake.said) == 1 and len(fake.launched) == 1  # told already

    def fail() -> None:
        raise OSError("no")

    fake.time += timedelta(days=1)
    fake.time = fake.time.replace(hour=7, minute=30)
    fake.after_launch = fail
    assert fake.run() == 0 and "could not start" in fake.said[1]


def test_without_a_phone_message_the_service_fails(fake: Fake) -> None:
    (fake.data / "STOP").touch()
    fake.phone = False
    assert fake.run() == 1
    fake.phone = True
    assert fake.run() == 0 and len(fake.said) == 1  # what was not sent is sent later


def test_without_the_owners_go_nothing_runs(fake: Fake, capsys: pytest.CaptureFixture[str]) -> None:
    (fake.data / "LIVE").unlink()
    assert scheduled.main(["run"]) == 1 and "live mode is switched off" in capsys.readouterr().out
    (fake.data / "LIVE").touch()
    assert scheduled.main(["run"]) == 1 and "only from the timer's service" in capsys.readouterr().out
    assert scheduled.main(["run", "--pilot"]) == 1 and "would run a real round" in capsys.readouterr().out


def test_only_one_machine_is_named(fake: Fake, capsys: pytest.CaptureFixture[str]) -> None:
    named = fake.data / scheduled.MACHINE
    assert scheduled.main(["here"]) == 1 and named.read_text() == "this one\n"  # another machine is named
    assert "switch the timer off there" in capsys.readouterr().out
    assert scheduled.main(["here", "--moved"]) == 0 and named.read_text().strip() == scheduled.machine()
    assert scheduled.main(["here"]) == 0


def test_one_copy_at_a_time(fake: Fake) -> None:
    with scheduled.alone(), pytest.raises(scheduled.BusyError), scheduled.alone():
        pass


def test_the_timer_and_the_program_agree() -> None:
    folder = Path(__file__).resolve().parents[1] / "systemd"
    assert f"OnCalendar=Mon..Fri *-*-* {scheduled.FIRST:%H:%M:%S}" in (folder / "bobby-round.timer").read_text()
    assert "KillMode=process" in (folder / "bobby-round.service").read_text()
    assert "bobby-round.timer" in (folder / "install.sh").read_text()
