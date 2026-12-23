# The board

Last checked: 2026-12-22. One planning board across all your projects, and
an agent queue that works it. The board is a GitHub Project; which one is in
your settings (`user/board.toml`, read through `board/config.py`).

Each project keeps its own repo and issues; the board is a view over them.
Team boards you list under `[[team_boards]]` stay as they are; their issues
also appear here.

## Setting it up

Needs `gh` logged in with the `project` scope (`gh auth refresh -s project`).

1. Open `user/board.toml` (`./install` created it from
   [the template](../examples/user/board.toml), where every setting is
   explained). The defaults are enough to start: your board is a project
   under your own account.
2. `board/setup` creates the GitHub Project with the fields and views below
   and writes its number into `board.toml`. For a project you already have,
   set `number` first; it adds what's missing and reports the rest.
   `--dry-run` shows what it would do.
3. In the browser, open the project's **Workflows** and turn on "Item
   closed" and "Pull request merged" (Status → Done) and "Pull request linked
   to issue" (Status → In review). They are off on a project made through
   the API, and setup can't reach them. (The sync marks closed issues Done
   either way.)
4. List your repos under `[repos]`, each in `local` mode to start with.
   `board/config.py --check` says what's missing.
5. `board/sync --dry-run`, then `board/sync`.

## What's on it

- Open issues in your `[repos]` that are assigned to you or unassigned.
  Issues opened by bots (Renovate's Dependency Dashboard) are skipped,
  except your own bot's.
- To add or drop a repo, edit `[repos]` (or ask an agent to). Dropping a repo
  leaves its issues on the board; archive them there.

## Fields

| Field | Values |
| --- | --- |
| Status | Describes progress, doesn't drive agents: Backlog, Ready, In progress, Blocked (waiting on someone or something else: a teammate, a vendor, hardware, access; set and cleared by hand, and `/dispatch` skips it), In review (a PR waiting for review), Done |
| Priority | Urgent, High, Medium, Low |
| Scope | Size, in 5-hour agent sessions: XS a sliver, S up to a quarter, M up to one session (the default when unset), L more than one (split it). With Difficulty, it sets how much detail agents write |
| Difficulty | How hard: **Routine**, **Standard** (the default when unset), **Hard**, or **Moonshot** for research-level or direction-setting questions, the only one that reaches the top tiers; a Moonshot's result is usually a written analysis, as an issue comment or a doc in a PR, rather than code. With each agent's role it picks the model and thinking effort: [policy.toml](policy.toml), resolved by `board/run-spec` |
| Start date, Target date | Target date is the due date |
| Sprint | One-week iterations; the Sprint board view shows the current one. `/dispatch` works only the current sprint |
| Carried | Number: how many times the sync rolled the item over into a new sprint (for the retro) |

The backlog is every open item. [Sprint planning](sprints.md) sets an
item's Sprint, Agent, Scope and Difficulty.

**Delegating to agents uses the board's Agent field**, not repo labels,
so no repo or organization needs these conventions. **Setting Agent is the
only thing that moves work**; comments carry answers, feedback and reasons,
never decisions, and nothing parses them.

- **Plan**: an agent researches the issue (reproducing it if it's a bug)
  and adds a versioned `## Plan (v1)` section to the issue body: approach, phases (one
  commit each), tests, risks. A second agent, which hasn't seen the
  planner's reasoning, reviews the plan in a comment; the planner revises once.
- **Implement**: an agent builds it unattended, whoever it's assigned to,
  and opens one PR. With a PR already open it means "get this PR ready": the
  reviewer reviews the head commit if it hasn't been reviewed (a
  comment-only PR review), then the coder fixes BLOCKING findings and your
  new feedback once, or reports nothing to do
  ([protocol.md](protocol.md#pr-reviews)). In `local` repos you push and
  open the PR, then set Agent → Implement; the PR's description must say
  `Closes #<issue>` (the coder leaves one ready to paste on the issue), or
  the next run won't connect the two. An issue small and clear enough to
  skip planning can start here.
- **Assess**: stopped until the owner acts on a plan, a question or a PR. A
  dispatcher comment mentioning the owner says which (posted as the bot where
  there is one, so the mention notifies). Exits: merge the PR (the issue
  closes → Done), or set Agent → **Implement** (build it, or fix the PR) or →
  **Plan** (rethink), commenting if there's something to say. Before a
  question reaches the owner, a cheap checker agent tries to answer it, only
  with a cited source (file and line, or a comment).
- **Every agent comment is marked** with its role, since all agents write
  under one identity: a hidden `<!-- agent:<role> -->` (e.g.
  `<!-- agent:coder -->`, `<!-- agent:checker -->`) and a visible signature
  line naming the agent and where it runs. The marker is a label, not
  proof: anyone can type one, so agents read issues and PRs through
  `board/thread`, which goes by who GitHub says wrote each piece and sets
  aside an issue whose text an outsider wrote last, until you edit it
  ([protocol.md](protocol.md#whose-text-counts)). Commit messages and PR
  descriptions carry no marker, signature or other agent line: they become
  the repo's history.

**Client repos.** Everything above stops for the owner at each stage. For a
project you would rather steer than supervise, list the repo under
`[clients]`: routine plans then go straight to building, a PR is reviewed
and fixed before you see it, and a manager agent answers what the project's
brief already settles. You still merge every PR. [client.md](client.md).

**One issue, one PR.** Size is a guideline, not a limit: a PR the owner can
review in one sitting, judged by substance rather than GitHub's line count
(which inflates with moved code and reformatting). Prototypes and greenfield
work can be large; split into separate issues when parts could ship alone.
**Phases are commits, not stops:** the implementer makes one commit per phase
and ticks it in the plan. It stops only when a discovery changes the plan's
direction: it records it under the plan's "Plan changes", rewrites the
remaining phases, and the issue goes to Assess. Sub-issues: later, if ever.

**Running agents:** type `/dispatch` in a Claude Code session.
The [dispatch skill](../skills/dispatch/SKILL.md) syncs, then plans, reviews and
implements up to 3 issues of the current sprint at once
(`/dispatch owner/repo#12` works a named issue whatever its sprint, and a PR
with no board issue by number; `--repo owner/repo` keeps a run to one repo), each in
its own worktree, and reports what's waiting on the owner. Each role (planner,
reviewer, coder, checker) is a `substrate-*` sub-agent started at the model
and effort the [policy](policy.toml) gives it for the issue's Difficulty and
Scope, run by the executor it names (today only `claude`, a sub-agent);
[roles.md](roles.md) says who does what, [protocol.md](protocol.md)
how they write on issues. It sets the board fields with the owner's logged-in
`gh`, so it runs only in a local session on the owner's machine: with the
owner there, or unattended for a client repo. Bot actions
go through `board/as-bot owner/repo <command>`. Where agents run and why:
[agent-runner.md](agent-runner.md). One dispatcher runs at a time
(`board/lock`). It picks up an open PR for an issue only when the owner or
the bot opened it from the repo itself (`board/issue-pr`); anyone else's PR
stays hand-managed until the owner names it. Agents read an issue or a PR
through `board/thread`, which sorts what the owner and the bot wrote from
what anyone else did.

## Sync

`board/sync` (add `--dry-run` to preview; `--repo owner/name` to add, match
and roll over only that repo's issues) uses the logged-in `gh` CLI with
the `project` scope (`gh auth refresh -s project`). It:

1. Keeps at least 4 sprints scheduled after the current one.
2. Adds matching issues, with the team board's status if there is one,
   otherwise Backlog.
3. Keeps Status matched both ways with team boards; the newer change wins.
   Backlog/Ready ↔ Todo, In progress/Blocked/In review ↔ In Progress,
   Done ↔ Done.
4. Marks closed issues Done.
5. Moves open items in an ended sprint to the current one, adding 1 to
   Carried. Closed items keep their sprint.
6. Lists items that no longer match (reassigned, repo dropped) without
   removing them.

It never touches the Agent field and never sets Blocked. Issue titles,
assignees, labels and comments need no sync: a board item is the issue itself.

It runs as you: a GitHub App can't edit a personal project, so the sync and
the dispatcher's board edits use your own `gh` login, in a local session.

## Agent modes

Each repo under `[repos]` has a mode:

- **local** (start here): the agent stops at a local branch in a worktree;
  you review the diff, then push and open the PR. Agents comment on issues
  with your `gh` login, and every comment carries its agent marker. Needs
  nothing beyond `gh`. GitHub doesn't notify you of your own comments, so
  here the **Waiting on me** view is how you see what's waiting.
- **push**: the agent pushes a branch and opens a PR (not a draft, so the
  review request notifies) as your bot App, so its work isn't under your
  name and you can be asked to review it. Needs the App below, installed on
  that repo; `board/config.py` refuses `push` without a `[bot]`.

### The bot App (optional)

A GitHub App of your own that agents commit, push, open PRs and comment as.
One App can serve all your automations; tokens are minted per run, last an
hour and cover one repo.

1. GitHub → Settings → Developer settings → GitHub Apps → **New GitHub App**.
   Any name (its URL name is the `slug`) and homepage; turn the webhook off.
   Permissions: contents, pull requests and issues read/write; checks, commit
   statuses and Actions read. Nothing else: no workflow files, no admin.
   Allow installation on any account if you want it on organizations' repos.
2. Note the **App ID**, then generate a **private key** (a `.pem` downloads).
3. Store the key where `board/app-token` can read it, base64-encoded, and
   delete the file. On macOS, the Keychain:
   `security add-generic-password -s github-app-<slug> -a private-key -w "$(base64 -i key.pem)"`.
   Elsewhere, set `bot.key_command` to a command that prints the base64 PEM
   (a password manager's CLI, for instance). Never put the key in a repo.
   Another machine gets its own key from the App's settings, so either can
   be revoked alone.
4. Install the App on the repos agents should push to (the App's page →
   Install). An organization's owner has to approve it there.
5. Fill in `[bot]` in `user/board.toml`: `slug`, `app_id`, `user_id`
   (`gh api 'users/<slug>[bot]' --jq .id`) and where the key is. Set those
   repos to `push`.
6. Check: `board/app-token owner/repo | wc -c` prints a length, not an error.

`board/app-token owner/repo` prints a one-hour token for that repo only;
`board/as-bot owner/repo <command>` runs a command with it. The App can't
edit a personal Project. Adding a permission later makes every
installation's owner accept the change. Revoke: uninstall it per account
(Settings → Applications), or delete the private key in the App's settings.

## Views

Backlog (grouped by Repository), Sprint board, Agent queue (Agent Plan or
Implement, not Done or Blocked), Waiting on me (Agent Assess: everything
waiting on the owner), Roadmap. `board/setup` creates them with their
filters, beside the "View 1" a new project starts with (delete that one).
Names, filters and layouts can be changed through the API
(`updateProjectV2View`). Grouping, sorting and the Roadmap's dates can only
be set in the browser (change the view, then the tab's ▾ → **Save
changes**); setup says which steps remain.

The API can show and hide a view's columns (`visibleFieldIds`) but can't
order them: its order is ignored, and re-adding columns one at a time doesn't
help. Reorder columns in the browser and save the view.

## Disk and leftovers

Preflight runs `board/leftovers --disk` (minimum free GB: the policy's
`[preflight]`; below it, no new Implement items). `board/leftovers` lists, report-only,
prunable worktree entries, finished or dirty entries in the agents' worktree
folder (`paths.worktrees`) and agents' merged local branches (`agent/*`),
with sizes. Only that folder is scanned, so your own long-lived worktree
folders are never listed.

## Settings and tests

- `board/config.py` is the only reader of `policy.toml` and
  `user/board.toml`; `--check` validates yours, and with no argument it
  prints everything resolved.
- To change a policy value for yourself, put it under `[policy]` in
  `user/board.toml`; don't edit `policy.toml`.
- `../test` runs every offline test. They read `examples/user/`, never your
  own folder.
