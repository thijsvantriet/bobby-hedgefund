"""A stand-in for GitHub and for the timestamp servers, both on this machine: no test sends anything out."""

from __future__ import annotations

import json
import subprocess
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

ADDRESS = "https://github.com/made-up/track.git"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


class GitHub:
    """A bare repository that notes, like GitHub, when it received what. It refuses rewriting, as the ruleset does."""

    def __init__(self, folder: Path, work: Path) -> None:
        self.bare, self.work = folder / "github.git", work
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.bare)], check=True)
        git(self.bare, "config", "receive.denyNonFastForwards", "true")
        git(self.bare, "config", "receive.denyDeletes", "true")
        hook = self.bare / "hooks" / "post-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text('#!/bin/sh\nwhile read old new ref; do echo "$old $new $ref $(cat now)" >> received; done\n')
        hook.chmod(0o755)
        self.clock(datetime(2027, 1, 4, 9, 0))
        # The address git knows is GitHub's; the setting below makes git go to the folder on this machine instead.
        git(work, "remote", "add", "origin", ADDRESS)
        git(work, "config", f"url.{self.bare}.insteadOf", ADDRESS)
        git(work, "push", "-q", "-u", "origin", "main")
        self.listed = True  # False: the list of activity does not show the newest push yet
        self.asked: list[str] = []

    def clock(self, when: datetime) -> None:
        (self.bare / "now").write_text(when.strftime("%Y-%m-%dT%H:%M:%SZ"))

    def offline(self, off: bool = True) -> None:
        away = self.bare.with_name("unplugged.git")
        (self.bare.rename(away) if off else away.rename(self.bare))

    def main(self) -> str:
        return git(self.bare, "rev-parse", "main")

    def entries(self) -> list[dict[str, str]]:
        lines = [line.split() for line in (self.bare / "received").read_text().splitlines()]
        found = [
            {"before": old, "after": new, "ref": ref, "timestamp": when, "activity_type": "push"}
            for old, new, ref, when in lines
        ]
        return list(reversed(found if self.listed else found[:-1]))

    def get(self, url: str) -> SimpleNamespace:
        """What the project's downloader would bring back for the activity list."""
        assert url.startswith("https://api.github.com/repos/made-up/track/activity?ref=refs/heads/main&")
        self.asked.append(url)
        return SimpleNamespace(body=json.dumps(self.entries()).encode())


def _var(data: bytes) -> bytes:
    assert len(data) < 128
    return bytes([len(data)]) + data


class TimestampServer:
    """Speaks the little there is of the OpenTimestamps protocol: take a fingerprint, and later hand out its proof."""

    def __init__(self) -> None:
        self.taken: list[str] = []
        self.in_bitcoin = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: object) -> None:
                pass

            def _answer(self, status: int, body: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                outer.taken.append(self.rfile.read(int(self.headers["Content-Length"])).hex())
                self._answer(200, b"\x00" + bytes.fromhex("83dfe30d2ef90c8e") + _var(_var(outer.url.encode())))

            def do_GET(self) -> None:
                if not outer.in_bitcoin or self.path.rsplit("/", 1)[-1] not in outer.taken:
                    return self._answer(404, b"Pending confirmation in Bitcoin blockchain")
                # One hashing step (08: SHA-256) and then the note "in Bitcoin block 100", as a real server says it.
                return self._answer(200, b"\x08\x00" + bytes.fromhex("0588960d73d71901") + _var(b"\x64"))

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
