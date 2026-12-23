"""The time GitHub received a publication, and the stored proofs of time."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from livekit import ADDRESS, git
from logkit import DAY1, DAY2, clock, make_log, session_start

from bobby_hedgefund.archive.fetch import Fetcher
from bobby_hedgefund.archive.store import sha256_hex
from bobby_hedgefund.log import publish, received, stamps
from bobby_hedgefund.log.private import PrivateNames

ZERO = "0" * 40
NOBODY = PrivateNames([])


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    made = publish.pilot_repo(tmp_path / "x")
    for n in range(4):
        git(made, "commit", "-q", "--allow-empty", "-m", f"c{n}")
    return made


def ids(repo: Path) -> list[str]:
    return git(repo, "rev-list", "--reverse", "main").split()


def entry(before: str, after: str, hour: int, **more: str) -> dict[str, str]:
    return {
        "before": before,
        "after": after,
        "ref": "refs/heads/main",
        "timestamp": f"2027-02-03T{hour:02}:00:00Z",
    } | more


def test_the_push_that_brought_a_commit_gives_its_time_also_for_several_commits_at_once(repo: Path) -> None:
    c = ids(repo)
    entries = [entry(c[2], c[3], 12), entry(c[0], c[2], 11), entry(ZERO, c[0], 10)]
    hours = [found.hour if (found := received.received(repo, commit, entries)) else None for commit in c]
    assert hours == [10, 11, 11, 12]


def test_in_doubt_there_is_no_time(repo: Path) -> None:
    c = ids(repo)
    unknown = "ab" * 20
    for entries in (
        [],
        [entry(c[0], c[1], 9)],  # the push that brought c[2] is not listed (yet)
        [entry(unknown, c[3], 9)],  # it cannot be said where the branch stood before
        [entry(c[0], unknown, 9)],
        [entry(c[1], c[2], 9, ref="refs/heads/other")],
        [entry(c[1], c[2], 9, timestamp="yesterday")],
        [entry(c[1], ZERO, 9)],
        [{"after": None}],
    ):
        assert received.received(repo, c[2], entries) is None


def test_the_list_is_read_from_github_without_a_login_and_with_a_general_client_name(
    repo: Path, site, monkeypatch
) -> None:
    git(repo, "remote", "add", "origin", ADDRESS)
    path = "/repos/made-up/track/activity"
    site.add(path, {"body": json.dumps([entry(ZERO, ids(repo)[0], 9)]).encode()}, {"status": 404}, {"body": b"[oops"},
             {"body": b'{"message": "no"}'})  # fmt: skip
    monkeypatch.setattr(received, "API", site.base)
    monkeypatch.setattr(received, "_fetcher", lambda: Fetcher(backoff=()))
    assert len(received.activity(repo)) == 1
    assert [received.activity(repo) for _ in range(3)] == [[], [], []]
    assert site.authorizations == [""] * 4 and set(site.user_agents) == {"public-data-archiver/0.1"}


def test_only_githubs_own_address_is_asked(repo: Path) -> None:
    fetcher = received._fetcher()
    assert fetcher.allowed_hosts == {"api.github.com"} and fetcher.https_only
    for address, name in (
        ("https://github.com/a-b/c.d.git", "a-b/c.d"),
        ("git@github.com:a/b.git", "a/b"),
        ("ssh://git@github.com/a/b", "a/b"),
        ("https://github.com.example.org/a/b", None),
        ("/some/folder", None),
    ):
        git(repo, "config", "remote.origin.url", address)
        assert received.repository(repo) == name


def test_a_day_counts_as_published_only_when_its_last_line_is_committed(tmp_path: Path) -> None:
    repo = publish.pilot_repo(tmp_path / "pilot")
    log = make_log(tmp_path)
    with log.writer(DAY1, clock()) as w:
        w.add("session_start", session_start())
    assert publish.day_commit(repo, log.staging, DAY1) is None
    first, _ = publish.publish(log.staging, repo, "pilot", DAY1, private_names=NOBODY)
    assert publish.day_commit(repo, log.staging, DAY1) == first
    with log.writer(DAY1, clock(10)) as w:
        w.add("correction", {"ref": 1, "text": "One more line of the same day."})
    assert publish.day_commit(repo, log.staging, DAY1) is None
    second, _ = publish.publish(log.staging, repo, "pilot", DAY1, private_names=NOBODY)
    with log.writer(DAY2, clock(11)) as w:
        w.add("correction", {"ref": 1, "text": "The next day."})
    publish.publish(log.staging, repo, "pilot", DAY2, private_names=NOBODY)
    assert publish.day_commit(repo, log.staging, DAY1) == second != first
    assert publish.day_commit(repo, log.staging, date(2027, 2, 9)) is None


def test_a_commit_for_the_proof_of_time_may_add_nothing_else(tmp_path: Path) -> None:
    repo = publish.pilot_repo(tmp_path / "pilot")
    log = make_log(tmp_path)
    with log.writer(DAY1, clock()) as w:
        w.add("session_start", session_start())
    with pytest.raises(publish.PublishError, match="may only add files in timestamps/"):
        publish.publish(log.staging, repo, "pilot", DAY1, private_names=NOBODY, only="timestamps/")
    assert not (repo / "track-record").exists()


def test_stored_stamps_are_checked_with_the_log(tmp_path: Path) -> None:
    log = make_log(tmp_path)
    with log.writer(DAY1, clock()) as w:
        w.add("session_start", session_start())
    folder = log.staging / "timestamps" / "2027" / "02"
    folder.mkdir(parents=True)
    head = (log.staging / "HEAD").read_bytes()
    proof = stamps._MARK + bytes.fromhex(sha256_hex(head)) + b"\x00the rest"
    (folder / "2027-02-03.head").write_bytes(head)
    (folder / "2027-02-03.head.ots").write_bytes(proof)
    (folder / "2027-02-03.complete.ots").write_bytes(proof)
    with log.writer(DAY2, clock(10)) as w:
        w.add("correction", {"ref": 1, "text": "The log grows; the stamp of yesterday stays right."})
    assert log.verify().problems == []
    (folder / "2027-02-03.head").write_bytes(head.replace(b'"records":1', b'"records":2'))
    said = "\n".join(log.verify().problems)
    assert "is not part of this log" in said and said.count("does not belong to the stamped text") == 2
    (folder / "2027-02-03.head").write_bytes(head)
    (folder / "notes.txt").write_text("x")
    assert log.verify().problems == ["timestamps/2027/02/notes.txt does not belong in the folder of stamps"]


def test_a_stamp_that_is_not_about_our_fingerprint_is_not_kept(tmp_path: Path, monkeypatch) -> None:
    log = make_log(tmp_path)
    with log.writer(DAY1, clock()) as w:
        w.add("session_start", session_start())

    def wrong(folder: Path, *args: str) -> bool:
        (folder / "head.ots").write_bytes(stamps._MARK + b"\x01" * 40)
        return True

    monkeypatch.setattr(stamps, "_ots", wrong)
    assert stamps.make(log.staging, DAY1) is False and not (log.staging / "timestamps").exists()
