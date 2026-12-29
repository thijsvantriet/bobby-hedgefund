#!/usr/bin/env bash
# Install the timers (nightly archive, trial changes, morning prices, the weekday round) for the current user. Idempotent: safe to run again after a change.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project="$HOME/projects/bobby-hedgefund"
[ -d "$project/src/bobby_hedgefund" ] || { echo "$project is missing or on a branch without the archive code"; exit 1; }
install -d -m 0700 "$HOME/bobby-hedgefund-data"   # private; holds the archive (docs/decisions/0001)
# Refuse to install work in progress: the nightly job must run reviewed, committed code.
if [ -n "$(git -C "$project" status --porcelain -- src pyproject.toml uv.lock)" ]; then
  echo "uncommitted changes in src/, pyproject.toml or uv.lock: commit or undo them first"; exit 1
fi
(cd "$project" && uv sync --frozen --quiet && uv run --no-sync pytest -q)   # never install code whose tests fail
# A snapshot of the program in its own environment (~/.local/share/uv/tools); the command lands in ~/.local/bin.
uv tool install --quiet --force --reinstall "$project"
echo "installed bobby-archive, bobby-prices, bobby-trials, bobby-filings, bobby-round and bobby-universe from commit $(git -C "$project" rev-parse --short HEAD) ($(git -C "$project" branch --show-current))"
dest="$HOME/.config/systemd/user"
mkdir -p "$dest"
cp "$here"/bobby-archive.service "$here"/bobby-archive.timer "$here"/bobby-archive-alert.service "$dest"/
cp "$here"/bobby-prices.service "$here"/bobby-prices.timer "$here"/bobby-prices-alert.service "$dest"/
cp "$here"/bobby-trials.service "$here"/bobby-trials.timer "$here"/bobby-trials-alert.service "$dest"/
cp "$here"/bobby-round.service "$here"/bobby-round.timer "$here"/bobby-round-boot.timer "$here"/bobby-round-alert.service "$dest"/
# Rounds start on one machine only: this one from now on (docs/decisions/0003, update 2026-12-29).
# After a move this refuses, and says what to do first; the other timers are installed all the same.
"$HOME/.local/bin/bobby-round" here || true
systemctl --user daemon-reload
systemctl --user enable --now bobby-archive.timer bobby-prices.timer bobby-trials.timer bobby-round.timer
systemctl --user enable bobby-round-boot.timer   # not --now: it would run at once instead of after the next start
systemctl --user list-timers bobby-archive.timer bobby-prices.timer bobby-trials.timer bobby-round.timer --no-pager
