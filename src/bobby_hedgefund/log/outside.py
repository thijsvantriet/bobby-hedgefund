"""The check that git runs on every commit and push of this clone, asked beforehand.

That check (the owner's own tool, outside this repository) refuses a commit that holds something like a key or a
personal detail. A line of the log is final once it is written, so a line it refuses would stop today's publication
and every later one. Therefore the log's writer asks the very same rules first and leaves such a sentence out.
The tool is found through the git hook that runs it; without that hook there is nothing to ask.
"""

from __future__ import annotations

import importlib.util
import re
import shlex
from collections.abc import Callable
from pathlib import Path

from .publish import TRACK, PublishError, _git
from .store import day_path

_CALL = re.compile(r"^exec python3 (.+) --staged ", re.MULTILINE)


def rules(repo: Path, rel: str) -> Callable[[str], bool] | None:
    """A question to ask per text: would the check refuse it in the file `rel` of `track-record/`? None when no
    such hook is installed. Raises PublishError when the check is there but cannot run: then no commit would pass."""
    hook = Path(_git(repo, "rev-parse", "--path-format=absolute", "--git-path", "hooks/commit-msg").strip())
    try:
        call = _CALL.search(hook.read_text(encoding="utf-8"))
        if call is None:
            return None
        spec = importlib.util.spec_from_file_location("commit_check", shlex.split(call.group(1))[0])
        assert spec is not None and spec.loader is not None
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        asked = tool.Rules(repo)
        asked.text_findings("nothing", f"{TRACK}/{rel}")
    except FileNotFoundError:
        if hook.exists():
            raise PublishError("the check on every commit is installed but its program is gone") from None
        return None
    except Exception as exc:
        raise PublishError(f"the check on every commit cannot run ({type(exc).__name__}); see /wrapup") from None
    return lambda text: bool(asked.text_findings(text, f"{TRACK}/{rel}"))


__all__ = ["day_path", "rules"]
