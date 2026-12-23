# Sprints

Last checked: 2026-12-22. How the owner and the agents run a week of work.
Board mechanics (fields, the sync, `/dispatch`) live in
[README.md](README.md); this file says what they mean for planning and the
meetings, and links there rather than repeating them. What's particular to
you (your calendar, your capacity, your retro log) goes in your own notes,
`user/notes/`.

## The sprint

One week: the board's Sprint field, with the Sprint board view showing the
current one. Start it on the day that suits you; the day your weekly usage
limit resets is a good choice, since a sprint then gets a full week's
allowance.

**The Agent field says who does the work; the sprint says when:**

- `/dispatch` works only items in the current sprint whose Agent is Plan or
  Implement, ordered by Priority, then Implement before Plan.
- Naming an issue (`/dispatch owner/repo#12`) bypasses the gate.
- Agent set on an item in a later sprint waits for that sprint. Agent set on
  an item with **no Sprint** waits until it's planned into one, or until
  someone names it.
- A blank Agent keeps an issue away from agents, named or not.
- Status describes progress for people (the Sprint board's columns) and
  drives nothing, except that `/dispatch` skips **Blocked**. Planning doesn't
  set it; `/dispatch` moves an item to In progress when it starts work.

## What the sync looks after

[The sync](README.md#sync) runs at the start of every `/dispatch`
(or by hand). It keeps at least 4 sprints scheduled ahead, so work can be
planned weeks out. It moves open items from an ended sprint into the current
one and adds 1 to **Carried**; closed items keep the sprint they finished in.
So missing a meeting means no new work gets chosen, not a stale board.

**Carried counts rollovers, not weeks:** an item that sat through two ended
sprints with no sync in between gets +1, not +2.

## Sizing

Planning sets **Scope** (size, in 5-hour agent sessions) and
**Difficulty** (how hard) on every item it takes; definitions in the
[Fields table](README.md#fields). With each agent's role, they set
its model, thinking effort and how much it writes, through
[policy.toml](policy.toml). Sprint rules on top:

- Split L items before they enter a sprint.
- Only Moonshot items reach the top tiers, which usually have their own
  weekly limit: plan few of them.

## Capacity

- Plan against your usage limits (the 5-hour and weekly ones).
- Issues assigned to the owner are fair game for agents once they're in the
  sprint with Agent set.
- `/dispatch` runs up to 3 agents at a time, 2 when the machine has less
  than 20% of its memory free.

## The review limit

Review is the bottleneck: **at most two items waiting for the owner's review
per repo** (the policy's `preflight.review_limit`; a client repo has its own,
`client.review_limit`). `/dispatch` counts the repo's items with Status In review (an
open PR in `push` mode, a finished local branch in `local` mode) plus new PRs
already taken in the same run, and skips an Implement item that would open a
third. Fixing an existing PR and Plan items don't count (the
[dispatch skill](../skills/dispatch/SKILL.md), preflight step 7).

## Delegation

The Agent field (Plan, Implement, Assess) moves work, and setting it is the
only thing that does; see [README.md](README.md) for the stages. Everything
waiting on the owner is Agent Assess (the Waiting on me view).

**Dependencies:** link them with GitHub's "blocked by". A blocked item still
gets planned (in a client repo it waits), but isn't implemented until its
blocker closes; a plan can say what merges first. **Status Blocked** is for waiting on someone or something
else (a teammate, a vendor, access), set and cleared by hand.

## Meetings

Five, with review and retro kept separate. Planning, standup and
refinement happen **in a local agent session with the owner there**:
`board/sync`, `/dispatch` and board edits need their logged-in `gh`. Other
contexts (cloud sessions, other tools) can still use the sizing rules, the
review limit and the Agent stages. In a **client repo** the agents run the
standup and the review, on a schedule if you like, and you come to planning:
[client.md](client.md) and the [sprint skill](../skills/sprint/SKILL.md).
Either way, show the work: a review leads with what can be run or looked at
([protocol.md](protocol.md#demos-not-memos)).

1. **Sprint planning** (Backlog and Sprint board views). Choose what goes in
   this sprint and later ones; on each, set Sprint, Agent (Plan, or
   Implement if small and clear), Scope and Difficulty. Look at items with
   Carried 2 or more: split or drop them. Link blockers.
2. **Standup**: `board/sync` (or `/dispatch --dry-run`), the Waiting on me
   view, your usage, then `/dispatch`.
3. **Backlog refinement**: split L items, clarify issues until an agent can
   take them, and act on Assess items: answer questions, then set Agent to
   Implement (approve a plan, or fix a PR) or Plan (rethink).
4. **Sprint review**: what shipped, the sprint's merged PRs and closed issues.
5. **Retro**: what slipped (Carried) and what to change in the process,
   recorded in your notes (`user/notes/`). It's also the time to go through
   those notes: promote what has settled, delete what hasn't held up.

**Skipping a meeting** means nothing new gets chosen; the sync still rolls
work over and keeps the calendar going whenever it runs.

## Away for a week

The sync and `/dispatch` run only when someone starts them (or a schedule
does, for a client repo). On every run that does happen while the owner is
away:

- nothing starts that wasn't planned into the current sprint;
- unfinished work rolls forward and Carried goes up;
- every path ends at Assess (a plan, a question or a PR), and the two-PR
  limit caps the review pile.

The queue fills up, then idles.
