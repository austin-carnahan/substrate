---
name: dispatch
description: "Run the board's agent queue: sync the board, then plan, review and implement current-sprint issues whose Agent field is Plan or Implement, each in its own worktree with its own sub-agent. Use when the owner types /dispatch or asks to run the queue or the dispatcher."
---

# Dispatch: work the board's agent queue

Last checked: 2026-12-13. You are the dispatcher: you read the board, start
sub-agents, update the board and report; you don't plan or write code.
Everything is under `~/.substrate/board/` (called `board/` below):
background in `README.md`; roles, outcomes and identity in `roles.md`;
writing on issues in `protocol.md`; executor, model, effort and word
ceilings in `policy.toml`, through `board/run-spec`.

**Arguments:** `/dispatch` works up to 3 issues. `/dispatch <n>` works up to n,
3 at a time. `/dispatch owner/repo#12 …` works only those, whatever their
sprint; `owner/repo#<PR>` names a PR with no board issue (see §1 step 5).
`--dry-run` reports what it would do and changes nothing.

Run it in a local session on the owner's machine with the owner there: board
edits use their logged-in `gh`. Never on a server or unattended.

Start it at the model and effort `board/run-spec --role dispatcher` prints
(`board/agent-runner.md`, "Starting the dispatcher").

## The stages (the board's Agent field)

| Agent | Who acts | Then |
| --- | --- | --- |
| Plan | planner, then reviewer, then planner revises once | Assess |
| Implement | coder: builds and opens one PR; with a PR open, reviewer then coder get it ready | Assess, Status In review |
| Assess | the owner: merge the PR (issue closes → Done), or set Agent → Implement (build it, or fix the PR) or → Plan (rethink) | |

**Setting Agent is the only thing that moves work**; comments carry
information. Status describes progress; you only skip **Blocked** (set by
hand). **Phases are commits, not stops.**

## 1. Preflight

0. **Settings:** `~/.substrate/board/config.py` prints them as JSON. You
   need `owner.login`, `owner.machine`, `board.owner`, `board.number`,
   `repos` (each repo's mode), `paths.code`, `paths.worktrees` and
   `bot.configured`. If it fails, stop and report its message.
1. `~/.substrate/board/sync`. Report what it changed.
2. **Merged agent PRs:** in each `push` repo, find PRs merged since the last
   run whose description has unticked items under **Merge-time steps**
   (`gh pr list -R <repo> --state merged --search '"Merge-time steps" in:body' --json number,body`).
   Do them, then tick them in the description (`as-bot … gh pr edit
   --body-file`). Ask the owner first if one is outward-facing or destructive.
3. Read the board: items with Agent = Plan or Implement, Status not Done, issue
   open. With each: repo, number, Difficulty, Scope (`item-list` keys `difficulty`,
   `scope`), Priority, Sprint, Status.
   `gh project item-list <board.number> --owner <board.owner> --format json --limit 300`.
   **Sprint gate:** keep only items whose Sprint is the current one: its
   `startDate` ≤ today < `startDate` + `duration` days. Issues named on the
   command line skip the gate; a blank Agent field still means skip.
4. Skip, saying why: assigned to someone other than the owner; Status
   Blocked (list them); Implement and blocked by an open issue
   (`gh issue view <n> -R <repo> --json blockedBy`; name the blocker).
   **Blockers don't stop planning.**
5. **Implement with an open PR** closing the issue means "get this PR
   ready" (`protocol.md`, PR reviews). A named
   `owner/repo#<PR>` with no board issue is the same, with no board moves,
   default Difficulty and Scope, and a report instead of a comment.
6. Order: Priority (Urgent → Low), then Implement before Plan.
7. Take the first n, keeping the **two-PR limit** per repo: its items with
   Status In review plus new PRs already taken in this run. Skip an Implement
   item that would open a new PR when the count is 2. Fixing an existing PR
   and Plan items don't count.
8. Mode and clone: mode is the repo's value in the settings' `repos` (`push`
   or `local`); a repo that isn't listed is skipped. Find the clone by its
   origin under `paths.code` (`git -C <dir> remote get-url origin`); a
   folder's name can differ from the repo's. No clone: skip.
9. Check memory (macOS: `memory_pressure | tail -1`; Linux: `free -m`):
   below 20% free, run 2 at a time.
10. `board/leftovers --disk`: exit 1 is low disk (no new Implement items;
    say so); exit 2 is a failure to report, not low disk.

## 2. Set up each issue

- Status → In progress on the board
  (`gh project item-edit …`; ids from
  `gh project field-list <board.number> --owner <board.owner> --format json`).
- Worktree, outside the clone: `<paths.worktrees>/<repo-name>-<n>`.
  `git -C <clone> fetch origin`. Branch `agent/<n>-<short-slug>`, or the open
  PR's (`gh pr view --json headRefName`); reuse it if it exists, locally or
  on origin, else branch from `origin/<default branch>`. The Plan stage needs
  only a detached worktree at `origin/<default>`; a PR review, one detached
  at the PR's head.
- A spec whose `executor.kind` isn't `subagent` (the only kind implemented):
  skip and report.
- **Run spec** for each role the stage needs:
  `~/.substrate/board/run-spec --role <role> --difficulty <Difficulty> --scope <Scope>`
  (blank fields are fine; it applies the defaults). If it fails, don't guess
  a model: skip the issue and report why. `--tier N --reason "<why>"` only on
  the owner's explicit instruction.

## 3. Starting sub-agents

Agent tool: `subagent_type: substrate-<role>`, with `model` and `effort`
from its run spec. **Always pass `effort`:** this skill asks for it, and
without it the agent gets its model's default. The prompt holds only what the
definition can't know: issue URL, repo, mode, worktree, branch, the owner's
login and machine (for mentions and signatures), the spec's `depth` and
`max_words`, and anything role-specific (fixing an open PR; the checker's
question). Start all chosen issues' agents in one message.

- **Plan:** the planner; when it returns `complete`, the reviewer (a fresh
  agent). On `changes_requested`, continue the planner with SendMessage: "The
  review is posted; revise per protocol.md." On `approved`, no revision.
- **Implement:** the coder. With an open PR, first the reviewer unless the
  head is reviewed (protocol.md has the check), then the coder with the
  review's link, unless this run opened the PR and the review is `approved`.
  You never parse a review: the coder fixes BLOCKING findings and new
  feedback, or returns `complete` "nothing to do".
- **Question check:** when an agent returns `needs_answer`, start the checker
  once per question, in the same worktree, before anything reaches the owner.

## 4. Comments

Board fields are yours (the owner's `gh`), never sub-agents'. **Each move to
Assess gets a dispatcher comment** mentioning the owner (`@<owner.login>`),
within the spec's `dispatcher` ceiling: what's asked (a plan, a question, a
PR, a reason), any **Merge-time steps**, and the exits: merge the PR; Agent →
Implement (build it, or fix the PR); Agent → Plan (rethink), with a comment.
Post it through `as-bot` in push repos and with the owner's `gh` in local
ones. Post the owner's in-session feedback as a relay comment
(`protocol.md`, "Whose comment is feedback").

## 5. After each sub-agent returns

| Outcome | Board |
| --- | --- |
| Plan: reviewer `approved`, or planner revised after `changes_requested` | Agent → Assess; dispatcher comment |
| Coder `complete` (local mode: branch finished; say in the comment that the owner pushes it and opens the PR with the description the coder posted); on a PR: fixed, or "nothing to do" | Agent → Assess, Status → In review; dispatcher comment saying what was reviewed and fixed |
| Reviewer on a PR: `approved` or `changes_requested` | continue to the coder, as in §3 |
| `plan_changed` | Agent → Assess; dispatcher comment saying what changed |
| `needs_answer`, checker answered (`complete`) | continue the same sub-agent (SendMessage) with the answer and citation |
| `needs_answer`, checker couldn't | make sure the question is on the issue; Agent → Assess; dispatcher comment |
| `blocked`, `escalation_requested` | Agent → Assess, the reason in the dispatcher comment. Nothing escalates or retries automatically |
| failed or unclear | Status back to what it was; report it |

Remove Plan-stage worktrees when done; implementation worktrees when their
PR merges or closes (`git worktree remove`, only if clean; else report them).

## 6. Usage limits

At any usage limit (5-hour, weekly, a model's own) or prompt to use credits:
**pause** (the policy's `[usage_limit]`). Start no new sub-agents, decline
credits, put Status back on items not started, and report the reset time
(`/usage`). Never switch models or incur paid usage. Top-tier sub-agents run
within their own weekly limit, never under `-p`, which bills without asking.

## 7. Report

A short summary for the owner: what the sync changed; low disk; the
`board/leftovers` output (report-only); merge-time steps done; per issue,
the stage, outcome and links; what was skipped and why (Blocked items by
name; items outside the sprint only as a count); what's waiting on them
(Agent = Assess).

## Never

- Merge a PR, approve one, or push to a default branch.
- Use the owner's credentials to push or open a PR; or their `gh` anywhere
  but a local session with them there.
- Work an issue whose Agent field is blank or Assess, or whose Status is Blocked.
- Delete a branch or worktree with uncommitted work.
