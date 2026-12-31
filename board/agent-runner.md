# Where agents run

Last checked: 2026-12-22. What `/dispatch` needs from the place it runs,
the options, and how model and effort reach a sub-agent. Your own choice and
its reasons belong in your notes (`user/notes/`).

**What works today: local sessions on the owner's machine**, several in
parallel. The other options below are ways to keep work going with the
laptop closed; none is wired up.

## Local sessions

- One Claude Code session runs `/dispatch`; each issue gets a sub-agent in
  its own git worktree, so several issues move at once, across repos or
  within one.
- `gh` and GraphQL work normally, so the board can be read and updated with
  the owner's login.
- Repos in `push` mode: agents commit as the bot and open the PR with a
  token from `board/app-token` (see [README.md](README.md#agent-modes)).
- Memory sets the ceiling. Claude Code wants roughly 4 GB per session;
  `/dispatch` runs 3 sub-agents at a time, 2 under memory pressure.
- The machine must be awake. The desktop app's Settings → Code has **Keep
  this computer awake for Remote Control**; a closed laptop lid likely still
  sleeps unless it's on power with an external display.

## Starting the dispatcher

At the model and effort `board/run-spec --role dispatcher` prints. VS Code:
`/model`, `/effort`, pressing `s` for this session only. Terminal:
`claude --model … --effort …` (inside VS Code's terminal the binary is
`"$CLAUDE_CODE_EXECPATH"` when `claude` isn't on PATH). Start a new session
after `./install` adds a definition (see below).

## Model and effort

Verified 2026-12-11 on Claude Code 2.1.337. The dispatcher passes `model`
and `effort` from `board/run-spec` to the Agent tool on every spawn; the
per-invocation `effort` parameter needs 2.1.292 or later.

**Method:** "reply ok" probe sub-agents. Each writes
`~/.claude/projects/<project>/<session>/subagents/agent-<id>.meta.json` (the
requested `model`/`effort`) and a `.jsonl` whose assistant records carry
`message.model`, `effort` and `perTurnEffort`. These are internal fields, not
a documented interface: repeat the check after Claude Code updates.

| Spawn | Applied |
| --- | --- |
| general-purpose, `sonnet`/`medium` | claude-sonnet-5-5, medium |
| general-purpose, `opus`/`xhigh` | claude-opus-5-5, xhigh |
| definition with `model: haiku`, `effort: low`, no parameters | claude-haiku-5-5, low |
| the same definition, `sonnet`/`medium` parameters | claude-sonnet-5-5, medium |
| definition without `model`/`effort`, no parameters | the spawner's: sonnet/medium from a sonnet/medium session |

- **Parameters beat frontmatter**, so the `substrate-*` definitions carry no
  `model` or `effort`. A spawn that forgets them inherits the dispatcher's
  session (tier 1): the cheap mistake.
- **Symlinked definitions load:** the probes were symlinks in
  `~/.claude/agents/` to files elsewhere. But a session started before
  `~/.claude/agents/` existed didn't see them; a fresh process did. The docs
  say that directory is watched; until that's confirmed, **start a new
  session after `./install` adds or renames a definition**.
- **What can override them:** `CLAUDE_CODE_EFFORT_LEVEL` beats every effort,
  the parameter included; `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` (2.1.257+)
  ignores the `model` parameter and frontmatter;
  `CLAUDE_CODE_SUBAGENT_MODEL` and `CLAUDE_CODE_SUBAGENT_EFFORT` only fill in
  when neither sets a value; `availableModels`/`deniedModels`,
  `maxEffortLevel` or an organization effort cap in managed settings can swap
  the model or cap the effort; a mod's `agent.spawn` hook replaces the
  per-invocation model. Check that none is set where the dispatcher runs.
- Without an effort set, a sub-agent on a different model from its spawner
  gets that model's default, not the spawner's level; hence always pass both.

## Scheduled runs

A client repo's standup and weekly review can run from a schedule
([client.md](client.md#unattended-runs)): a scheduled task on the owner's
machine whose prompt is `/sprint standup owner/repo --unattended`. The
machine must be awake, and nobody is there to answer. Nothing here has been
verified for any tool's scheduler, so before relying on one, find out:

- what a run does at a permission prompt (does it stall, and until when?);
- what it does at a usage limit and at an offer of paid usage credits: the
  policy says pause and decline, and a scheduler must not accept by default;
- which model, effort and permission mode a scheduled run starts at;
- when a missed run catches up (on wake, at any hour?);
- whether one task is skipped while another is still running.

Run the first standup by hand, then one scheduled run with `--dry-run`.

## The board and agents

A personal board can't trigger anything: `projects_v2_item` events exist only
for organizations, and a GitHub App can't write a user-owned board. So
agents poll the board: its **Agent** field (Plan, Implement, Assess) says
what they may pick up, within the current sprint. A field rather than repo
labels, so no repo or organization has to adopt label conventions.

The board's built-in workflows keep Status in step (PR linked → In review,
closed or merged → Done); `board/sync` mirrors Status with team boards.

## Other places to run

- **Remote Control** steers a session running on your own machine from
  claude.ai or the phone app. It uses that machine's tools, credentials and
  skills, so the bot identity and the board work as they do locally. The
  machine must be awake, and on a Team or Enterprise plan an Owner has to
  enable it. Turned on in the desktop app's Settings → Code.
- **Claude's cloud** (claude.ai/code). Every agent has two costs: the model
  (the seat) and the machine running Claude Code. In the cloud the machine
  comes with the seat. It also gives the most parallel sessions, runs with
  the laptop closed, and resumes threads when a usage limit resets.
  Known limits (docs, 2026-12):
  - GitHub traffic goes through a proxy using the Claude GitHub App; by
    default commits and PRs show as the user. Each private repo needs that
    App installed.
  - The proxy blocks GitHub **GraphQL**, so Projects (the board), `gh pr`
    and `gh issue` don't work; REST (`gh api`) does.
  - A `GH_TOKEN` set in the cloud environment reaches the session unchanged,
    so a bot token *may* let it open PRs as the bot (unverified).
    Environment variables are visible to anyone using that environment.
  - `~/.claude` skills and CLAUDE.md don't load; skills come from the repo,
    or from this repo added to the session.
  - Scheduled cloud tasks: hourly at most, cron in UTC, research preview.
  - Each session is a fresh Ubuntu 24.04 x86_64 VM with roughly 4 vCPUs,
    16 GB RAM and 30 GB disk, no GPU; jobs needing much more memory get
    stopped. Commands time out at 2 min by default
    (up to 10, and 30 more in the background); a setup script is cached only
    if it finishes in ~5 min.
  - Starting many sessions right at a usage reset trips server rate limits:
    stagger batches.
  - Sources: <https://code.claude.com/docs/en/claude-code-on-the-web>,
    <https://code.claude.com/docs/en/cloud-environments>,
    <https://code.claude.com/docs/en/routines>,
    <https://code.claude.com/docs/en/claude-projects>,
    <https://code.claude.com/docs/en/remote-control>.
- **claude-code-action** on GitHub-hosted runners costs Actions minutes; on
  a self-hosted runner it's free and gives bot PRs, if the runner has the
  memory.
- **Local scheduled tasks** (Claude Desktop) need the machine awake.
- **Self-hosted Claude environments** give the cloud experience with your
  own credentials and GraphQL, but are a Team/Enterprise beta that needs an
  Owner and your own runner image.
