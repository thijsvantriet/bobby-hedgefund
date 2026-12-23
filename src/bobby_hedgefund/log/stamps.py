"""Independent proof of time with OpenTimestamps (docs/decisions/0004, point 4.3).

After the day's commit the newest fingerprint of the log is stamped: volunteers' servers put it, mixed with others,
into the public Bitcoin record. Only a scrambled fingerprint leaves this machine. In `timestamps/<year>/<month>/`:

    <date>.head            a copy of the log's `HEAD` as published that day: the text that is stamped
    <date>.head.ots        the first proof, which still waits for Bitcoin (hours)
    <date>.complete.ots    the completed proof, added by a later session as a new file; needs nobody any more

Anyone can check one with the free program: `ots verify -f <date>.head <date>.complete.ots`.

The program (`ots`, LGPL) is run as a separate program and is not part of our code. A round never waits for it: when
the servers cannot be reached the round goes on, and the next session's stamp covers this day too, because every
fingerprint builds on all the ones before it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from ..archive.store import sha256_hex
from ..universe.output import write_new_bytes
from . import canon

FOLDER = "timestamps"
SECONDS = 25  # one call of the program
BUDGET = 10  # all calls that complete older proofs, together
CALENDARS: tuple[str, ...] = ()  # other servers than the program's own; the tests put a local one here
# How a proof file begins: a fixed mark, version 1, "SHA-256", then the fingerprint of the stamped file.
_MARK = b"\x00OpenTimestamps\x00\x00Proof\x00\xbf\x89\xe2\xe8\x84\xe8\x92\x94" + b"\x01\x08"


def _ots(folder: Path, *args: str) -> bool:
    """Run the program in a folder of its own. True when it says it succeeded."""
    program = Path(sys.executable).with_name("ots")
    if not program.exists():
        return False
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "HTTPS_PROXY", "https_proxy")}
    env["HOME"] = str(folder)  # it keeps nothing between calls and reads no settings of the owner
    try:
        done = subprocess.run(
            [str(program), "--no-cache", *args], cwd=folder, env=env, capture_output=True, timeout=SECONDS, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def stamped(proof: bytes) -> str | None:
    """The fingerprint a proof file is about, or None when it is no proof file."""
    if not proof.startswith(_MARK) or len(proof) < len(_MARK) + 33:
        return None
    return proof[len(_MARK) : len(_MARK) + 32].hex()


def _base(day: date) -> str:
    return f"{FOLDER}/{day:%Y}/{day:%m}/{day.isoformat()}"


def make(staging: Path, day: date) -> bool:
    """Stamp the newest fingerprint and put the proof among the prepared files. False when that did not work."""
    head = (staging / "HEAD").read_bytes()
    text, proof = staging / f"{_base(day)}.head", staging / f"{_base(day)}.head.ots"
    if proof.exists():
        return True  # made once a day; whatever came later is covered by the next one
    if text.exists():
        head = text.read_bytes()  # a crash came between the two files: the text stands, its proof is made now
    with tempfile.TemporaryDirectory(prefix="bobby-stamp-") as tmp:
        folder = Path(tmp)
        (folder / "head").write_bytes(head)
        servers = [part for url in CALENDARS for part in ("-c", url)] + (["-m", "1"] if CALENDARS else [])
        if not _ots(folder, "stamp", *servers, "head") or not (folder / "head.ots").is_file():
            return False
        made = (folder / "head.ots").read_bytes()
    if stamped(made) != sha256_hex(head):
        return False
    if not text.exists():
        write_new_bytes(text, head)
    write_new_bytes(proof, made)
    return True


def complete(staging: Path, today: date) -> int:
    """Complete the proofs of days before `today` that are in the Bitcoin record by now, each as a new file.
    Returns how many."""
    # The newest first: every fingerprint builds on the ones before it, so it vouches for the older days as well.
    count, stop = 0, time.monotonic() + BUDGET
    for proof in sorted((staging / FOLDER).rglob("*.head.ots"), reverse=True):
        target = proof.with_name(proof.name.removesuffix(".head.ots") + ".complete.ots")
        if target.exists() or proof.name.startswith(today.isoformat()):
            continue
        if time.monotonic() > stop:
            break
        with tempfile.TemporaryDirectory(prefix="bobby-stamp-") as tmp:
            copy = Path(tmp) / "head.ots"
            shutil.copyfile(proof, copy)
            servers = [part for url in CALENDARS for part in ("-l", url)]
            if not _ots(Path(tmp), *servers, "upgrade", "head.ots"):
                continue  # not in the Bitcoin record yet, or no server answers: a later session tries again
            made = copy.read_bytes()
        if stamped(made) == stamped(proof.read_bytes()):
            write_new_bytes(target, made)
            count += 1
    return count


def problems(staging: Path, chain: list[str]) -> list[str]:
    """What is wrong with the stored stamps, without asking anybody: every stamped text must be a point of this very
    chain of fingerprints (`chain`: the fingerprint of each record), and every proof must be about its own text.
    Whether Bitcoin holds it is for the program itself (`ots verify`)."""
    out: list[str] = []
    root = staging / FOLDER
    for path in sorted(root.rglob("*")) if root.is_dir() else []:
        if path.is_dir() or path.name.startswith("."):
            continue
        name = path.relative_to(staging).as_posix()
        if path.name.endswith(".head"):
            try:
                said = canon.decode(path.read_bytes().removesuffix(b"\n"))
                at, sha = said["records"], said["sha256"]
                right = isinstance(at, int) and 0 < at <= len(chain) and chain[at - 1] == sha
            except (canon.CanonError, KeyError, TypeError):
                right = False
            if not right:
                out.append(f"{name}: the stamped fingerprint is not part of this log")
        elif path.name.endswith(".ots"):
            stem = path.name.removesuffix(".head.ots").removesuffix(".complete.ots")
            text = path.with_name(stem + ".head")
            if not text.is_file() or stamped(path.read_bytes()) != sha256_hex(text.read_bytes()):
                out.append(f"{name}: the proof does not belong to the stamped text next to it")
        else:
            out.append(f"{name} does not belong in the folder of stamps")
    return out
