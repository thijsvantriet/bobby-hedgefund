"""The rehearsal of publishing for real (docs/plans/PUBLISHING-FOR-REAL.md, step 9): whole real rounds with recorded
answers, against a stand-in for GitHub and for the timestamp servers on this machine."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fundkit import store_day
from livekit import GitHub, TimestampServer, git
from roundkit import FLAT, THU_8, WED_8, began, buy, decisions, fresh_jobs, make_data
from test_round import run_day, three

from bobby_hedgefund import paths
from bobby_hedgefund.funds import cli as funds_cli
from bobby_hedgefund.funds.book import replay
from bobby_hedgefund.log import cli as log_cli
from bobby_hedgefund.log import private, publish, received, stamps
from bobby_hedgefund.log.store import Log
from bobby_hedgefund.session import cli as session_cli
from bobby_hedgefund.session import decide, golive, marker, prepare, steps
from bobby_hedgefund.session import round as rounds
from bobby_hedgefund.session.round import RoundError

WED, THU, FRI = date(2027, 2, 3), date(2027, 2, 4), date(2027, 2, 5)
FRI_8 = datetime(2027, 2, 5, 8, tzinfo=UTC)
BUY = three(*[decisions("careful", buy(101))] * 3)
WAIT = three(*[decisions("careful")] * 3)


@pytest.fixture
def server():
    made = TimestampServer()
    yield made
    made.close()


@pytest.fixture
def live(tmp_path: Path, monkeypatch, server: TimestampServer) -> dict:
    data, cwd, records = make_data(tmp_path)
    monkeypatch.setenv("BOBBY_DATA_DIR", str(data))
    pilot = data / "pilot"
    (pilot / "reports" / "101").mkdir(parents=True)
    (pilot / "reports" / "101" / "2027-01-20.md").write_text("# Our report of the pilot [2]\n")
    (pilot / "sessions" / "2027-01-20").mkdir(parents=True)
    (pilot / "sessions" / "2027-01-20" / "inputs.jsonl").write_text(
        '{"n": 2, "kind": "sec filing", "cik": 101, "accession": "0000000101-27-000001"}\n'
    )
    # A company that has left the XBI fund: only the pilot's list still knows it.
    (pilot / private.FILE).write_text("7654321\tZZQX\tZzyzx Biosciences Inc\tZyxmab\n")
    golive.fill(data)
    (data / "LIVE").write_text("go\n")
    assert funds_cli.main(["start", "--live", "--funds", "careful,rules,dice", "--day", "2027-02-01"]) == 0
    github = GitHub(tmp_path, cwd)
    monkeypatch.setattr(received, "_fetcher", lambda: github)
    monkeypatch.setattr(received, "WAITS", (0.01,))
    monkeypatch.setattr(stamps, "CALENDARS", (server.url,))
    return {"data": data, "cwd": cwd, "records": records, "monkeypatch": monkeypatch, "github": github}


def begin(world: dict, session_id: str, now: datetime) -> rounds.Round:
    began(world["data"], session_id)
    world["start_lines"] = steps.start(
        "live", session_id, world["cwd"], now=now, project=world["records"], claude_code="9.9.9"
    )
    return rounds.current("live")


def next_day(world: dict, priced: date, now: datetime) -> None:
    fresh_jobs(world["data"], now)
    store_day(world["data"] / "prices", priced, FLAT, when=now - timedelta(hours=2))


def starts(world: dict) -> dict[str, dict]:
    return {e.record["session_day"]: e.record for e in Log.for_mode("live").entries() if e.kind == "session_start"}


@pytest.fixture
def here(live: dict) -> dict:
    live["monkeypatch"].chdir(live["cwd"])  # as in a real session: the project folder is the working folder
    return live


def test_two_real_days_in_a_row(here: dict, server: TimestampServer, capsys) -> None:
    github, cwd = here["github"], here["cwd"]
    rnd = begin(here, "live-1", WED_8)
    assert rnd.mode == "live" and "previous_publication" not in starts(here)["2027-02-03"]
    github.clock(datetime(2027, 2, 3, 8, 20))
    out = "\n".join(run_day(here, rnd, BUY))
    assert "sent: GitHub has it" in out and "Published: GitHub has the day's record." in out
    assert "proof of time: asked for" in out and len(server.taken) == 1
    # Two commits, both only in track-record/, both on GitHub; the second one only adds the proof.
    assert git(cwd, "log", "--format=%s", "-2").splitlines() == [
        "Track record: 2027-02-03, proof of time",
        "Track record: 2027-02-03",
    ]
    assert github.main() == git(cwd, "rev-parse", "main") and git(cwd, "status", "--porcelain") == ""
    assert git(cwd, "show", "--name-status", "--format=").splitlines() == [
        "A\ttrack-record/timestamps/2027/02/2027-02-03.head",
        "A\ttrack-record/timestamps/2027/02/2027-02-03.head.ots",
    ]
    day_commit = git(cwd, "rev-parse", "main~1")
    assert publish.day_commit(cwd, paths.staging_dir("live"), WED) == day_commit
    (decision,) = [e.record for e in Log.for_mode("live").entries() if e.kind == "decision"]
    assert decision["fill_rule"].startswith("Filled at the opening price") and decision["mode"] == "live"

    server.in_bitcoin = True
    next_day(here, WED, THU_8)
    rnd = begin(here, "live-2", THU_8)
    assert starts(here)["2027-02-04"]["previous_publication"] == {
        "session_day": "2027-02-03",
        "received": "2027-02-03T08:20:00Z",
        "source": "github",
    }
    github.clock(datetime(2027, 2, 4, 8, 25))
    out = "\n".join(run_day(here, rnd, WAIT))
    assert "1 fill(s)" in out and "1 earlier one(s) completed" in out
    assert (cwd / "track-record/timestamps/2027/02/2027-02-03.complete.ots").exists()
    fund = replay(Log.for_mode("live")).funds["careful"]
    assert list(fund.positions) == [101] and not fund.orders
    # Anyone can check the public half; the pilot's own folder got nothing.
    assert log_cli.main(["verify", "--dir", str(cwd / "track-record")]) == 0
    assert not (here["data"] / "pilot" / "staging").exists()
    capsys.readouterr()


def test_no_internet_at_the_end_the_round_ends_and_the_next_start_sends_the_same_commit(here: dict) -> None:
    github, cwd = here["github"], here["cwd"]
    before = github.main()
    rnd = begin(here, "live-1", WED_8)
    github.offline()
    out = "\n".join(run_day(here, rnd, BUY))
    assert "NOT SENT" in out and "NOT PUBLISHED YET" in out and marker.read(here["data"]) is None
    commit = publish.day_commit(cwd, paths.staging_dir("live"), WED)
    # Still no internet: no round, and the commit is where it was.
    next_day(here, WED, THU_8)
    with pytest.raises(RoundError, match="GitHub cannot be reached"):
        begin(here, "live-2", THU_8)
    github.offline(False)
    assert github.main() == before
    github.clock(datetime(2027, 2, 4, 8, 1))
    rnd = begin(here, "live-3", THU_8)
    assert any("earlier publication commit(s) sent to GitHub now" in line for line in here["start_lines"])
    assert publish.contains(github.bare, "main", commit) and publish.unsent(cwd) == []
    # The time that counts is Thursday's: the order is filled on Thursday, not on Wednesday.
    assert starts(here)["2027-02-04"]["previous_publication"]["received"] == "2027-02-04T08:01:00Z"
    steps.book(rnd)
    (order,) = replay(Log.for_mode("live")).funds["careful"].orders.values()
    assert order.due == THU


def test_typing_the_command_again_on_the_same_day_only_sends(here: dict) -> None:
    github = here["github"]
    rnd = begin(here, "live-1", WED_8)
    github.offline()
    run_day(here, rnd, BUY)
    github.offline(False)
    with pytest.raises(RoundError, match=r"is done: .*sent to GitHub now"):
        begin(here, "live-2", WED_8 + timedelta(hours=1))
    assert github.main() == git(here["cwd"], "rev-parse", "main")


@pytest.mark.parametrize("same_day", [True, False])
def test_a_crash_between_commit_and_push(here: dict, same_day: bool) -> None:
    github, cwd = here["github"], here["cwd"]
    rnd = begin(here, "live-1", WED_8)

    class PowerCut(BaseException):
        pass

    def cut(*args: object, **more: object) -> None:
        raise PowerCut

    with here["monkeypatch"].context() as patch:
        patch.setattr(publish, "send", cut)
        with pytest.raises(PowerCut):
            run_day(here, rnd, BUY)
    assert len(publish.unsent(cwd)) == 1 and not (rnd.round_dir / "published.json").exists()
    github.clock(datetime(2027, 2, 3, 9, 0))
    if same_day:
        here["monkeypatch"].setattr(steps, "LIVE_SECONDS", -1)  # more than two minutes later
        with pytest.raises(RoundError, match="is done"):  # it was published: no second round, no restart
            begin(here, "live-2", WED_8 + timedelta(hours=1))
    marker.clear(here["data"])
    next_day(here, WED, THU_8)
    begin(here, "live-3", THU_8)
    assert publish.unsent(cwd) == [] and json.loads((rnd.round_dir / "published.json").read_text())["sent"]
    assert starts(here)["2027-02-04"]["previous_publication"]["received"] == "2027-02-03T09:00:00Z"


def test_a_crash_before_the_commit_the_next_days_commit_brings_both_days(here: dict) -> None:
    github, cwd = here["github"], here["cwd"]
    rnd = begin(here, "live-1", WED_8)
    here["monkeypatch"].setattr(decide, "publish_day", lambda *a: [])
    run_day(here, rnd, BUY, end=False)
    here["monkeypatch"].undo()
    here["monkeypatch"].setenv("BOBBY_DATA_DIR", str(here["data"]))
    here["monkeypatch"].chdir(cwd)
    here["monkeypatch"].setattr(received, "_fetcher", lambda: github)
    here["monkeypatch"].setattr(stamps, "CALENDARS", ("http://127.0.0.1:9",))  # nobody answers there
    marker.clear(here["data"])
    next_day(here, WED, THU_8)
    rnd = begin(here, "live-2", THU_8)
    assert "previous_publication" not in starts(here)["2027-02-04"]
    assert any("the books wait" in line for line in here["start_lines"])
    github.clock(datetime(2027, 2, 4, 8, 30))
    out = "\n".join(run_day(here, rnd, WAIT))
    assert "waiting for the time the publication of 2027-02-03 was received" in out
    assert "no server answered" in out and "sent: GitHub has it" in out  # no proof of time, and no harm done
    next_day(here, THU, FRI_8)
    begin(here, "live-3", FRI_8)
    first = starts(here)["2027-02-05"]
    assert first["previous_publication"]["session_day"] == "2027-02-04"
    assert first["earlier_publications"] == [
        {"session_day": "2027-02-03", "received": "2027-02-04T08:30:00Z", "source": "github"}
    ]
    (order,) = replay(Log.for_mode("live")).funds["careful"].orders.values()
    assert order.due == THU


def test_a_time_github_does_not_show_is_never_made_up(here: dict) -> None:
    github = here["github"]
    here["monkeypatch"].setattr(stamps, "make", lambda *a: False)  # one push a day keeps this test simple
    run_day(here, begin(here, "live-1", WED_8), BUY)
    github.listed = False
    next_day(here, WED, THU_8)
    rnd = begin(here, "live-2", THU_8)
    assert "previous_publication" not in starts(here)["2027-02-04"]
    out = "\n".join(run_day(here, rnd, WAIT))
    assert "0 fill(s)" in out and "waiting for the time the publication of 2027-02-03 was received" in out


@pytest.mark.parametrize(
    ("what", "said"),
    [
        ("commit", "not a publication"),
        ("branch", "not on the main branch"),
        ("changes", "changes that are not committed"),
        ("behind", "behind main on GitHub"),
        ("by hand", "no copy of a prepared file"),
        ("offline", "cannot be reached"),
        ("added", "no copy of a prepared file"),
        ("git cut off", "index.lock"),
        ("list gone", "fill-live"),
    ],
)
def test_a_real_round_refuses_unless_the_folder_is_the_published_main(here: dict, what: str, said: str) -> None:
    github, cwd = here["github"], here["cwd"]
    before = github.main()
    if what == "commit":
        git(cwd, "commit", "-q", "--allow-empty", "-m", "Track record: 2027-02-02")
    elif what == "branch":
        git(cwd, "switch", "-q", "-c", "work")
    elif what == "changes":
        (cwd / "README.md").write_text("changed\n")
    elif what == "behind":
        (cwd / "README.md").write_text("newer\n")
        git(cwd, "commit", "-qam", "code")
        git(cwd, "push", "-q", "origin", "main")
        git(cwd, "reset", "-q", "--hard", "HEAD~1")
        before = github.main()
    elif what == "by hand":
        (cwd / "track-record").mkdir()
        (cwd / "track-record" / "letter.md").write_text("The owner's own draft\n")
    elif what == "offline":
        github.offline()
    elif what == "added":
        (cwd / "track-record").mkdir()
        (cwd / "track-record" / "letter.md").write_text("The owner's own draft\n")
        git(cwd, "add", "-A")
    elif what == "git cut off":
        (cwd / ".git" / "index.lock").write_text("")
    else:
        (here["data"] / private.FILE).unlink()
    with pytest.raises(RoundError, match=said) as refused:
        begin(here, "live-1", WED_8)
    assert str(cwd) not in str(refused.value) and marker.read(here["data"]) is None
    assert not (here["data"] / "sessions" / "2027-02-03").exists()
    if what in ("by hand", "added"):
        assert (cwd / "track-record" / "letter.md").exists()
    if what != "offline":
        assert github.main() == before


def test_leftovers_are_removed_and_an_unsent_day_with_newer_code_on_github_waits_for_a_person(here: dict) -> None:
    github, cwd = here["github"], here["cwd"]
    rnd = begin(here, "live-1", WED_8)
    github.offline()
    run_day(here, rnd, WAIT)
    github.offline(False)
    copy = cwd / "track-record" / "log" / "2027" / "02" / "2027-02-03.jsonl"
    whole = copy.read_bytes()
    copy.write_bytes(whole[: len(whole) // 2])
    (cwd / "track-record" / ".HEAD-123").write_text("half")
    other = here["data"].parent / "other"
    git(here["data"].parent, "clone", "-q", str(github.bare), str(other))
    (other / "code.py").write_text("x = 1\n")
    git(other, "add", "-A")
    git(other, "-c", "user.name=t", "-c", "user.email=", "commit", "-qm", "code")
    git(other, "push", "-q", "origin", "main")
    moved = github.main()
    next_day(here, WED, THU_8)
    with pytest.raises(RoundError, match="pull --rebase"):
        begin(here, "live-2", THU_8)
    assert git(cwd, "status", "--porcelain") == "" and github.main() == moved  # tidied; nothing forced
    git(cwd, "pull", "-q", "--rebase", "origin", "main")  # what the message says to do
    github.clock(datetime(2027, 2, 4, 8, 5))
    begin(here, "live-3", THU_8)
    assert publish.unsent(cwd) == []
    assert starts(here)["2027-02-04"]["previous_publication"]["received"] == "2027-02-04T08:05:00Z"


def test_the_command_chooses_the_real_round_once_the_go_is_there(here: dict, capsys) -> None:
    assert paths.current_mode() == "live"
    began(here["data"], "s-1")
    here["monkeypatch"].setattr(steps, "start", lambda mode, *a, **k: [f"mode {mode}"])
    assert session_cli.main(["start", "--session-id", "s-1"]) == 0
    assert session_cli.main(["start", "--session-id", "s-1", "--dry-run", "try-out"]) == 0
    assert session_cli.main(["start", "--session-id", "s-1", "--pilot"]) == 0
    # A round that runs keeps its own mode, also when the go comes or goes meanwhile.
    folder = here["data"] / "pilot" / "sessions" / "2027-02-03"
    marker.write(here["data"], session_id="s-1", session_dir=folder, round_dir=folder, mode="pilot")
    here["monkeypatch"].setattr(rounds, "load", lambda mode, day: (_ for _ in ()).throw(RoundError(f"asked {mode}")))
    assert session_cli.main(["clock"]) == 1
    (here["data"] / "LIVE").unlink()
    marker.clear(here["data"])
    assert session_cli.main(["start", "--session-id", "s-1"]) == 0
    assert session_cli.main(["start", "--session-id", "s-1", "--live"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[:4] == ["mode live", "mode pilot", "mode pilot", "NOT DONE: asked pilot"] and said[4] == "mode pilot"
    assert "live mode is switched off" in said[5]


def test_the_live_folder_is_filled_once_from_the_pilot(live: dict) -> None:
    data = live["data"]
    (company,) = private.load(data / private.FILE)
    assert company.cik == 7654321 and company.aliases == ("Zyxmab",)  # with the names added by hand
    assert (data / "reports/101/2027-01-20.md").read_bytes() == (data / "pilot/reports/101/2027-01-20.md").read_bytes()
    assert (data / "sessions/2027-01-20/inputs.jsonl").exists()
    # The funds were started: too late for reports, but names may always be added.
    (data / "pilot" / private.FILE).write_text("7654322\tQQZX\tNewcomer Example Inc\n")
    assert "has records already" in golive.fill(data)[1]
    assert {c.cik for c in private.load(data / private.FILE)} == {7654321, 7654322}


def test_filling_again_changes_nothing_and_a_company_that_may_not_be_named_gets_no_report(tmp_path: Path) -> None:
    pilot = tmp_path / "pilot"
    for cik in ("101", "102"):
        (pilot / "reports" / cik).mkdir(parents=True)
        (pilot / "reports" / cik / "2027-01-20.md").write_text("report\n")
    (pilot / private.FILE).write_text("102\tBBB\tBeta Example Inc\n")
    assert "covered companies: 1 (1 report file(s) copied now)" in golive.fill(tmp_path)
    assert "covered companies: 1 (0 report file(s) copied now)" in golive.fill(tmp_path)
    assert not (tmp_path / "reports" / "102").exists()
    target = tmp_path / "reports" / "101" / "2027-01-20.md"
    target.chmod(0o600)
    target.write_text("another\n")
    with pytest.raises(RoundError, match="other content"):
        golive.fill(tmp_path)
    assert target.read_text() == "another\n"


def test_a_hand_edit_of_a_published_file_is_not_undone(here: dict) -> None:
    run_day(here, begin(here, "live-1", WED_8), WAIT)
    page = here["cwd"] / "track-record" / "days" / "2027" / "02" / "2027-02-03.md"
    page.write_text(page.read_text() + "A note of the owner\n")
    next_day(here, WED, THU_8)
    with pytest.raises(RoundError, match="no copy of a prepared file"):
        begin(here, "live-2", THU_8)
    assert "A note of the owner" in page.read_text()


def test_a_try_out_that_adds_a_name_to_the_pilots_list_does_not_lock_the_real_round(here: dict) -> None:
    (here["data"] / "pilot" / private.FILE).write_text("7654322\tQQZX\tNewcomer Example Inc\n")
    begin(here, "live-1", WED_8)
    assert {7654321, 7654322} <= {c.cik for c in private.load(here["data"] / private.FILE)}


def test_nothing_is_added_to_a_real_day_that_has_decided(here: dict, capsys) -> None:
    run_day(here, begin(here, "live-1", WED_8), BUY)
    before = Log.for_mode("live").entries()
    assert funds_cli.main(["start", "--live", "--funds", "bold", "--day", "2027-02-03"]) == 1
    assert "has decided" in capsys.readouterr().out and len(Log.for_mode("live").entries()) == len(before)


TOOL = """import re
class Rules:
    def __init__(self, repo): pass
    def text_findings(self, text, path=None):
        assert path.startswith("track-record/log/")
        return ["key-like string"] if re.search(r"secret\\w*: \\S{12,}", text) else []
"""


def test_what_the_check_on_commits_would_refuse_never_gets_into_the_log(here: dict) -> None:
    # Review of 2026-12-23: a written line is final, so one false alarm would have stopped every later publication.
    tool = here["data"].parent / "a folder" / "tool.py"
    tool.parent.mkdir()
    tool.write_text(TOOL)
    hook = here["cwd"] / ".git" / "hooks" / "commit-msg"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\n#exec python3 '{tool}' --staged \"$1\"\nexit 0\n".replace("#exec", "exec"))
    claim = "The drug works. Insulin secretion" + ": 24-week-data are due."  # in two parts for that same check
    order = buy(101)

    def managers(task):
        return decisions("careful", {**order, "thesis": {**order["thesis"], "claim": claim}})

    rnd = begin(here, "live-1", WED_8)
    hook.chmod(0o644)  # git skips a hook that cannot be run; what counts here is what the log's writer asks
    run_day(here, rnd, managers)
    (decision,) = [e.record for e in Log.for_mode("live").entries() if e.kind == "decision"]
    assert decision["thesis"]["claim"] == "The drug works. [removed]"
    tool.unlink()
    next_day(here, WED, THU_8)
    with pytest.raises(RoundError, match="program is gone"):
        begin(here, "live-2", THU_8)


def test_a_refusal_by_the_check_on_commits_is_named_as_such(here: dict) -> None:
    rnd = begin(here, "live-1", WED_8)
    hook = here["cwd"] / ".git" / "hooks" / "pre-push"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho 'public check: 1 finding(s)'\nexit 1\n")
    hook.chmod(0o755)
    out = "\n".join(run_day(here, rnd, WAIT))
    assert "NOT SENT" in out and "check on every commit and push refused it" in out
    next_day(here, WED, THU_8)
    with pytest.raises(RoundError, match="refused it"):
        begin(here, "live-2", THU_8)


def test_the_pilots_old_name_never_replaces_the_live_lists_newer_one(here: dict) -> None:
    live_list = here["data"] / private.FILE
    prepare.write_private_names(live_list, [private.PrivateCompany(7654321, "ZZQN", "Newname Therapeutics Inc")])
    begin(here, "live-1", WED_8)
    (company,) = [c for c in private.load(live_list) if c.cik == 7654321]
    assert (company.name, company.ticker) == ("Newname Therapeutics Inc", "ZZQN")
    names = private.PrivateNames([company])
    for said in ("Newname reported", "ZZQN", "Zzyzx Biosciences reported", "ZZQX", "Zyxmab works"):
        assert names.named(said) == [1], said
