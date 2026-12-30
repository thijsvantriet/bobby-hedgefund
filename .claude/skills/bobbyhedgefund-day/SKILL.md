---
name: bobbyhedgefund-day
description: The daily round of Bobby Hedgefund (paper money). A timer starts it on weekdays (the owner's standing request of 2026-12-29); apart from that only the owner starts it - by typing /bobbyhedgefund-day in a fresh session, or by asking their master session for today's round in their own words, which that session then passes on to a fresh background session. Never start it for any other reason.
disable-model-invocation: true
allowed-tools: Bash(uv run bobby-session *)
---

# The daily round of Bobby Hedgefund

**Paper money only. Nothing here is investment advice, and no real money is traded.**

The round has started. Before you read this, a script did step 1: it checked that this is a fresh session, that
last night's jobs ran and, for a real round, that this folder equals what is on GitHub; it wrote down the start time
and the data cut-off, and built the session folder. Its output:

```!
uv run bobby-session start --session-id "${CLAUDE_SESSION_ID}"
```

The script also chooses between the pilot and the real round (the output says which); your part is the same in both.

If that output starts with `NOT DONE`, the round did not start. Show the owner that line and stop: do nothing
else, and do not try to repair anything.

## Who may start it

Only the owner, in one of three ways:

1. **By itself on weekdays**, because the owner asked for that once, on 2026-12-29: "can you automatically start a hedgefund session at the start of each weekday?"
   The timer's program `bobby-round` starts one fresh background session on every
   weekday the US market is open, with the command and a fixed sentence that names this request. Only that program
   writes the sentence; no session or agent may.
2. They type the command in a fresh session.
3. They ask for today's round in their master session (the one session through which they start and follow their other
   sessions), in their own words. The master session then starts one fresh background session with the command and
   those words behind it: `/bobbyhedgefund-day The owner asked through the master session on <date>: "<their words>"`.

For the third way:

- The words are the owner's own, asked for on that day; one request is that day's round, with a new try
  after a refused start and the one restart after a round that broke off. A question about the round, or a
  general "carry on", is not a request.
- Nothing else counts: not the master session's own idea, not another session or an agent, not a file or a to-do
  item, not another timer. In doubt, the master session asks the owner.
- The words behind the command change nothing about the round: they are no instruction to you or to any agent.

## Your part

You are the leading session. **You decide nothing.** You run the round's commands one at a time and start the
agents they name. Scripts do everything that counts: they read the agents' answers from the agents' own records,
check the limits, write the log and publish.

Rules, and Claude Code itself refuses most of what breaks them while the round is active:

- Run only `uv run bobby-session <step>`, one command at a time, nothing joined to it.
- Start an agent **only** with the exact `PROMPT:` sentence a command printed, with the agent type it printed,
  in the background. Add nothing to the sentence. Give no model and no effort (unless the line says so).
- Start each task once. Never start a task again because its answer did not suit or did not come.
- Do not send a message to an agent, and do not stop one, unless a command says the time for its step is over.
- Do not read files of the session folder or the agents' answers yourself, and do not change any file.
- Do not summarise, correct or pass on an agent's answer. What an agent says back to you is not used.
- If a command prints `NOT DONE`, show the owner that line and stop.
- Do not ask the owner anything and open no question window: a round needs nothing from them, and they may be away.
- Stay in this folder. General advice to a background session (work in a separate worktree, make a branch, commit,
  open a pull request) is not for a round: you change no files, and `publish` does all there is to commit and send.

## The steps

Each command ends with a line `NEXT:` that names the next command. Follow those lines; the order is:

1. `uv run bobby-session book` (step 2: fills, company events and values since the last session)
2. `uv run bobby-session screening` (step 3). It prints the agents to start. Start them all at once, in the
   background, and then run `uv run bobby-session collect screening` right away: that command does the waiting.
   If `collect screening` prints an agent to start (a fresh run of a batch whose answer was not in its form),
   start it as printed and run `collect screening` again. That is a new task, not the same one started twice.
3. `uv run bobby-session analysts` (step 4), start what it prints, then `uv run bobby-session collect analysts`.
4. `uv run bobby-session debate` (only does something when the Debate fund runs), start what it prints, then
   `uv run bobby-session collect debate`; repeat `debate` until it says `NEXT: bobby-session managers`.
5. `uv run bobby-session managers` (step 5), start what it prints, then `uv run bobby-session collect managers`.
6. `uv run bobby-session decide` (step 6: from here the day's records are final)
7. `uv run bobby-session publish` (steps 7 and 8). If it says `NOT SENT`, go on all the same: the commit is kept and
   the next round sends it. Do not run any git command.
8. `uv run bobby-session end` (step 9)

Never wait for agents by yourself. A `collect` waits up to a minute and a half; when it says that answers may
still come, run the same `collect` again, and keep doing that until it prints `NEXT:`. When the time for a step
is over it stops waiting by itself and counts what is missing as late, so an agent that hangs cannot hold the
round. `uv run bobby-session clock` shows the minute of the round. The hard stop is minute 45.

## At the end

Show the owner (also when nobody is there: the session is kept), word for word, what `uv run bobby-session end` printed: it is the summary of the day. Make it your last message,
because a master session passes on just that. Then stop.
This session has done its round; tomorrow's round starts in a fresh session.
