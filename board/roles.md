# Agent roles

Last checked: 2026-12-22. Who does what in the agent queue: what each role
does, what it may write, its marker and the outcomes it returns. Which
executor, model, effort and word ceilings a role gets is in
[policy.toml](policy.toml), resolved per issue by `board/run-spec`; nothing
here repeats it. How agents
write on an issue: [protocol.md](protocol.md). The stages and the board:
[README.md](README.md#fields).

## Roles

Role, tier and executor are separate. The **role** is what the work is (this
file and protocol.md); the **tier** is how strong, on a provider-neutral
ladder; the **executor** is who runs it, named once per role in the policy.
Today every role's executor is `claude`, a sub-agent started by `/dispatch`;
choosing another executor for a role is the decision to trust it, and
`run-spec` refuses kinds that aren't implemented.

**Dispatcher** (`<!-- agent:dispatcher -->`). Runs the queue: syncs the
board, picks issues, sets up worktrees, starts the other roles and maps their
outcomes to board moves. The [dispatch skill](../skills/dispatch/SKILL.md) is its
instructions. It runs in the owner's session, started at the tier
`run-spec --role dispatcher` gives.
- Writes: the board's Agent and Status fields (the owner's `gh`; no sub-agent
  touches the board), dispatcher comments (each move to Assess gets one,
  mentioning the owner), relayed feedback (see protocol.md),
  worktrees. Never plans or writes code itself.
- In a client repo it also applies the rules in [client.md](client.md)
  (which plans go straight to Implement, the review-and-fix loop,
  escalation, retries). They are rules, not judgment: it counts and
  compares, and still never reads a review for its content.

**Planner** (`substrate-planner`, `<!-- agent:planner -->`). Researches the
issue (reproducing a bug), then writes or revises `## Plan (vN)`; after the
review it revises once.
- Writes: the plan section at the end of the issue body (the owner's text above
  it unchanged), one research-notes comment, short replies to the review.
  Never the repo.
- Outcomes: `complete`, `needs_answer`, `blocked`, `escalation_requested`.

**Reviewer** (`substrate-reviewer`, `<!-- agent:reviewer -->`). A fresh agent
that hasn't seen the author's reasoning. Reviews the plan against the issue
and the code, and a PR's diff against the issue, plan and repo conventions.
- Writes: one review comment per plan version; one comment-only PR review per
  PR head commit ([protocol.md](protocol.md#pr-reviews)). Never the issue
  body or the repo.
- Outcomes: `approved`, `changes_requested`, `blocked`.

**Coder** (`substrate-coder`, `<!-- agent:coder -->`). Implements the plan
(or the issue body when there's no plan) in its worktree, one commit per
phase, and opens one PR; with a PR open, it fixes it: BLOCKING review
findings and the owner's new feedback, or nothing at all when there are none.
- Writes: its branch; the PR (push mode), or in local mode one comment with
  the PR description for the owner to paste; in the issue body only phase
  ticks, Plan changes entries and, on `plan_changed`, the remaining phases.
- Outcomes: `complete`, `plan_changed`, `needs_answer`, `blocked`,
  `escalation_requested`.

**Checker** (`substrate-checker`, `<!-- agent:checker -->`). Tries to answer
another agent's question before it reaches the owner, only with a cited source
(file and line, or a comment the owner or the bot wrote). Read-only: its
definition has no Edit or Write tools.
- Writes: one comment on the issue with the question, answer and citation,
  only when it can cite one.
- Outcomes: `complete` (answered), `needs_answer` (it can't; the question
  goes to the owner). It always passes on scope, priorities, spending, access
  and anything about other people.

**Manager** (`substrate-manager`, `<!-- agent:manager -->`). Client repos
only ([client.md](client.md)). Decides for the owner where the project's
brief allows it, when the checker couldn't answer a question, a coder
changed the plan, or an item stays blocked; and writes the sprint status and
the weekly review. Read-only like the checker: no Edit or Write tools.
- Writes (it posts through `as-bot` itself; "read-only" is about the repo):
  one comment per decision, naming the line of the brief or the document
  that allows it; an issue for enabling work, linked as blocking; its two
  report comments on the brief. Never the brief's body, the repo, or a
  board field.
- Outcomes: `complete` (decided, with the answer; or
  `complete: filed owner/repo#N scope=… difficulty=…`), `needs_answer` (the
  owner's call), `blocked`.
- Its comments are a record, not feedback: the answer reaches the waiting
  agent through the dispatcher, and a later agent doesn't take instructions
  from them.

**A reviewer somewhere else** (*planned*). A second executor for the reviewer
role, running outside the dispatcher's session (another machine, another
tool). No executor kind but `subagent` is implemented, so `run-spec` rejects
it; its writes, marker and outcomes are decided with it.

## Outcomes

Every sub-agent returns one of these on its first line, then a short
explanation and links. The dispatcher maps them to board moves (dispatch
skill, §5).

| Outcome | Meaning |
| --- | --- |
| `complete` | The role's work is done: plan written or revised, PR opened or fixed, question answered; for the coder also "nothing to do" (a PR with no BLOCKING findings and no new feedback, nothing changed) |
| `approved` | Reviewer: the plan is sound as it stands |
| `changes_requested` | Reviewer: findings the planner should resolve |
| `needs_answer: <question>` | Only someone else can answer it (a decision, access); the checker tries first |
| `plan_changed: <what>` | Coder: a discovery changed a later phase's direction or the scope; work so far is committed |
| `blocked: <reason>` | Can't proceed for a reason that isn't a question (a tool or service down, missing access, a usage limit) |
| `escalation_requested: <reason>` | The work needs a higher tier than the role was started at |

`blocked` and `escalation_requested` go to the owner (Agent → Assess, with
the reason), and nothing escalates or retries automatically, except in a
client repo: there the dispatcher tries a blocked item again on a later run
and escalates one tier within the policy's `[escalation]`
([client.md](client.md)).

## Skills

A role can load skills before it starts: the policy's `skills` list for the
role, which `board/run-spec` prints and the dispatcher puts in the agent's
brief. The lists ship empty; choose your own under `[policy.roles.<role>]`
in `user/board.toml`. Name only skills already installed where your agent
tool finds them. Prefer short ones that add a rule rather than a workflow,
since these agents can't ask questions and already follow a protocol; read a
third-party skill before listing it, keep a copy at a commit you reviewed
(`user/skills.txt`), and don't install whole plugins for it: their hooks run
in every session.

## Identity

All agents write under one identity (the bot App where a repo has one, the
owner's `gh` login where it doesn't), so the marker says which one wrote
what. It is a label for readers, not proof: anyone can type one, so agents
read issues and PRs through `board/thread`, which goes by who GitHub says
wrote each piece ([protocol.md](protocol.md#whose-text-counts)). Every
comment (on an issue or a PR, reviews included) and issue-body
section an agent writes starts with its hidden marker and ends with a
visible line, `— <role> agent (Claude Code)`. It names the role and the
tool and nothing else: no machine, login or person. A comment on a public
repo is public, and `./check-private` reads only the files git tracks.

**Commit messages and PR descriptions carry none of this:** no marker, no
signature, no "prepared by", "co-authored-by" or "generated with" line,
even when the agent tool's default adds one. They become the repo's history
(a PR description is often the squash commit's message), and the issue's
comments already say which agent did the work.

- **`push` repos:** every GitHub write goes through the bot:
  `~/.substrate/board/as-bot <owner/repo> <command>` (git commit, git
  push to the https URL, `gh pr create`, `gh issue comment`, `gh issue edit`).
- **`local` repos** (no bot, or it isn't installed there, so `as-bot`
  fails): comments and issue edits use the owner's `gh`; nothing is pushed.
  With a bot in the settings, commits carry its name without a token
  (`c=~/.substrate/board/config.py; git -c user.name="$($c --get bot.name)" -c user.email="$($c --get bot.email)" commit …`);
  with none, a plain `git commit` under the repo's configured author.
- Never use the owner's credentials to push or open a PR. The owner's `gh`
  is used only in a local session on the owner's own machine, never on a
  server or another machine: with the owner there, or unattended only for
  what [client.md](client.md#unattended-runs) allows. Never merge or approve
  a PR, or push to a default branch.
