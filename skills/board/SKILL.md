---
name: board
description: "Explain how the board, sprints, agent roles, client mode and the queue work, and change the owner's board settings on request: add or drop a repo, switch a repo between local and push, make a repo a client or take it back, give a role skills, change a limit, schedule the meetings. Use when the owner asks how any of this works or how to get started, or asks for one of those changes."
---

# Board: explain it, and change its settings

Last checked: 2026-12-22. Two jobs: teach the owner how the board works, and
carry out a settings change they ask for. Everything is under
`~/.substrate/board/` (called `board/` below).

## Explaining

Answer from the docs, not from memory; read the one that fits and give the
short version first, then offer the next step.

| The question is about | Read |
| --- | --- |
| Getting started; fields; views; the bot App; local or push | `board/README.md` |
| Sprints, sizing, capacity, the meetings | `board/sprints.md` |
| Stepping back so agents run a repo's sprint | `board/client.md` |
| Who does what; skills for a role | `board/roles.md` |
| How agents write plans, reviews and PRs; demos | `board/protocol.md` |
| Which model and effort a role gets; limits | `board/policy.toml`, `board/run-spec --help` |
| Where agents run; scheduled runs | `board/agent-runner.md` |
| Installing, updating, another machine | `~/.substrate/README.md` |

A newcomer's path: pair on an issue (leave Agent blank); then lead (set
Agent to Plan on one issue, run `/dispatch`, read what comes back at
Assess); then, for a project they'd rather steer than supervise, client
mode. Show the current state when it helps: `board/config.py` (settings),
`board/run-spec --role dispatcher --repo <repo>` (a repo's rules),
`board/sync --dry-run`, `/dispatch --dry-run`.

## Changing settings

The owner's settings are `~/.substrate/user/board.toml`. **Never edit
`board/policy.toml` for one person's preference:** put the same table under
`[policy]` in `board.toml`. For every change: say what you'll change, edit,
run `board/config.py --check`, and show the result. Nothing here needs a
commit: `user/` is private and outside git.

- **Add a repo:** a line under `[repos]`, `"owner/name" = "local"`. Then
  `board/sync --dry-run --repo owner/name` shows what would join the board.
- **Drop a repo:** remove its line (and its `[clients]` line). Its issues
  stay on the board; the owner archives them there.
- **local → push:** needs `[bot]` and the App installed on that repo:
  `board/app-token owner/name | wc -c` must print a length. Then change the
  value.
- **A role's skills:** `[policy.roles.<role>]`, `skills = ["name", …]`.
  Each must already be installed where the agent tool finds skills; check
  the folder exists. Read `board/roles.md` ("Skills") to the owner first.
- **A limit** (review limit, fix rounds, free disk, tiers): the same key
  under `[policy.…]`; `board/run-spec` shows the effect.
- **A lock left behind** by a run that died: `board/lock status`, then, on
  the owner's say-so, `board/lock release --force`.
- **An issue agents won't work** because someone outside the repo's team
  wrote its text last (`board/thread owner/name <n> --summary` shows
  `trusted: false`): the owner reads it and edits it, which makes the text
  theirs, or files their own; then sets Agent again.

### Make a repo a client

1. It must be in `[repos]` in `push` mode.
2. It needs a brief: an issue the owner opens (their `gh`, so they are its
   author) with the goal, release targets, what the manager may decide, a
   **Read first** list of the repo's notes and design documents, and
   decisions. Draft it with them from `board/client.md` ("The brief"); make
   sure the documents it lists are committed.
3. The repo's AGENTS.md should say how to build, test and show the project,
   and its default branch should be protected so only the owner merges.
   Say so if either is missing; they are the owner's to do.
4. Add `"owner/name" = <brief number>` under `[clients]`; `--check`; show
   `board/run-spec --role dispatcher --repo owner/name`.
5. Plan the first sprint with them (`/sprint plan owner/name`), then run
   the first `/sprint standup owner/name` with them there.
6. Scheduling is a separate step and the owner's call: go through "Check
   before scheduling" in `board/client.md` with them first. The two prompts
   to schedule are `/sprint standup owner/name --unattended` (daily) and
   `/sprint review owner/name --unattended` (weekly, before their planning).

**Back to lead:** remove the `[clients]` line. Open work carries on; from
then every plan and PR stops at Assess again. Remove any scheduled tasks.

## Never

- Change `[bot]` keys, tokens or anything secret; say where it lives instead.
- Schedule, push, or change GitHub settings without the owner saying so.
