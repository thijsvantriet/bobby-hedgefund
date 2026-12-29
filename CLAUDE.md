# Bobby Hedgefund - briefing for Claude

Read README.md first: "Status" and "Next step" are this project's log and roadmap. The brainstorm that started it: docs/IDEA.md.
Specs: docs/SPEC.md; decisions: docs/decisions/ (ADR format, use the design-decision skill).

## Rules
- PAPER MONEY ONLY. No broker connection, no real orders, ever, unless the owner explicitly decides otherwise in an ADR.
- No look-ahead: agents are only tested forward in real time. Historical data is for event studies and a case library, never to
  score the agents (the models already know how past cases ended).
- Every agent decision is logged with its thesis, the data it saw and a timestamp; logged decisions are never edited afterwards.
- Usage: hard caps set in the spec (a share of the weekly usage limit and minutes per session, docs/SPEC.md section 7);
  measure in a pilot week before going live. Agents run only in the daily round. It starts by itself on weekdays
  (timer `bobby-round`, 08:30), because the owner asked for that on 2026-12-29: "can you automatically start a hedgefund session at the start of each weekday?"
  (docs/decisions/0003, update 2026-12-29). Apart from that only the owner starts one: by hand, or by asking their master
  session that day in their own words (same record, update 2026-12-24).
- Data sources: open/official APIs first; check terms of use before automating any download (earnings-call webcasts, fund holdings).
- Downloaded data lives in `~/bobby-hedgefund-data/` (outside the repo, ADR 0001) and is never committed. Archived files
  and manifest lines are never changed or deleted. Requests to outside services carry a generic client name: never the
  owner's name, e-mail address or the project name (the SEC contact e-mail, once used, comes from a local file that git ignores).
- Before adding a download: read the source's terms of use and robots.txt, and note the outcome in an ADR.
- Follow every source's rules (owner, 2026-11-16): never publish a source's data when its terms forbid it, and credit
  every source in use in the README ("Data sources and credit"). The repository is meant to be public: no keys, addresses or
  details of the home setup in tracked files or commit messages.
- Public repository: yes. Everything committed, pushed or written in a PR or issue is public; git hooks check commits and pushes, /wrapup checks the rest.
- Long-running services: compose file in ~/server/<name>/compose.yaml (read ~/server/CLAUDE.md first); scheduled jobs as systemd user timers in this repo.
- Python with uv. Work on a branch, open a PR; bigger changes get a `reviewer` subagent review before they count as done.
- Master to-do list: Home Assistant `todo.home_todo`; keep only detail here in the README.
