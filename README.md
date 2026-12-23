# Substrate

One place for what your AI agents should know in every project, shared by
every agent tool on your machine (Claude Code, Codex, others):

- **who you are and how you like to work**, on one page that's always loaded;
- **your systems**: the machines, services and tools agents can reach;
- **notes** that hold across projects, and **skills** every tool can use;
- **the board**: an agent queue on a GitHub Project. You set a field on an
  issue; agents plan it, review the plan, implement it and open a PR, and
  everything stops for your review. For a project you'd rather steer than
  supervise, **client mode** lets agents run its sprints: you set the
  goals, see what was built and merge.

The tool is this repo. Everything about you lives in one folder, `user/`,
which git ignores, so you can pull updates and contribute changes without
your details ever leaving your machine.

This is an alpha: it works daily for its author, and the setup path for a
second person is new.

## Setup

Needs: `git`, Python 3.11+, and for the board the
[GitHub CLI](https://cli.github.com) logged in with the `project` scope
(`gh auth login -s project`, or `gh auth refresh -s project` if you're
already logged in) and Claude Code, which runs the agents. Built on macOS;
Linux should work.

1. Clone it anywhere and run `./install` (`--dry-run` shows what it would
   do). It creates `user/` from [the template](examples/user/), links
   `~/.substrate` to the clone, and wires the agent tools (table below). It
   never overwrites a file it didn't create.
2. Fill in `user/USER.md`: who you are, how agents should work with you.
3. The board is optional. To use it, follow "Setting it up" in
   [board/README.md](board/README.md): `board/setup` creates the GitHub
   Project, then you list your repos in `user/board.toml`, in `local` mode
   to start with. The bot App is optional too. Or ask an agent: the `board`
   skill explains how it all works and makes settings changes for you.
4. `./install --check` says what's still missing.
5. Open a new agent session in any project and ask what it knows about you.

| Tool | How it reads Substrate |
| --- | --- |
| Claude Code | `~/.claude/CLAUDE.md` imports `AGENTS.md` and `user/USER.md`, so both load in every session |
| Codex | `~/.codex/AGENTS.md` links to `AGENTS.md`, which tells it to read `user/USER.md` |
| Skills, both tools | Each skill is linked into `~/.claude/skills/` and `~/.agents/skills/` |
| Agent definitions, Claude Code | `board/agents/*.md` are linked into `~/.claude/agents/`; start a new session after one is added |
| A tool that can't read files | `./install --bundle` writes `dist/substrate-bundle.md`, one file to paste or upload (it holds your private notes) |

## Layout

```
AGENTS.md          what every agent reads: the rules, and where things live
install            set up, re-link, --check
check-private      look for your details in the shared files before a commit
test               run every offline test
skills/            shared skills (dispatch, sprint, board)
board/             the agent queue: scripts, policy, roles, protocol, sprints
examples/user/     the template for your folder
user/              yours; ignored by git
  USER.md            you, on one page, and the index of the rest
  systems/           machines, services, tool setups
  notes/             working notes, one file per topic
  skills/            your own skills
  skills.txt         pointers to skills in other repos
  board.toml         your board settings
```

What goes where, and when agents read each part, is in
[AGENTS.md](AGENTS.md#where-things-live). The short version: `USER.md` is
always loaded, so keep it to a page; a fact about a machine goes in
`systems/`; anything not yet settled goes in `notes/`, and moves to
`USER.md`, `systems/` or a skill once it is.

## Skills

A skill is a folder with a `SKILL.md`: guidance for a kind of task, which a
tool loads when the task matches the skill's description. `./install` links
skills from three places into every tool:

- `skills/`: shared ones, changed by pull request.
- `user/skills/`: your own. Add a folder, run `./install`.
- `user/skills.txt`: skills that live in another repo, one path per line.

Quote the `description:` value in the frontmatter when it contains ": ".

## Updating, and other machines

- **Update:** `git pull`, then `./install` (it re-links anything that
  moved) and `./install --check` (it lists new settings and anything in your
  folder the index doesn't cover). Your folder is never changed by a pull.
  New settings always have a default, so an older `board.toml` keeps working.
- **Another machine:** clone, copy your `user/` folder across, `./install`.
- **Back up `user/`** like any private folder; git doesn't hold it.

## Contributing

Everything outside `user/` is shared. Work on a branch and open a pull
request.

- Keep yourself out of it: no names, logins, hostnames, repos or
  organizations outside `user/`. `./check-private` looks for the ones in
  your `board.toml`, plus any patterns you list in `user/private-terms.txt`.
- `./test` must pass. The tests are offline and read only `examples/user/`,
  so they pass on a fresh clone.
- A new setting needs a default in `board/config.py` and a line in
  `examples/user/board.toml`, so existing users' files keep working; a test
  checks the template names every setting.
- Keep files short (split past ~150 lines). A doc that records facts which
  go stale starts with `Last checked: YYYY-MM-DD`; refresh the date when
  you verify it.
- Don't run `./install` from a second checkout or worktree: `~/.substrate`
  points at one clone.

## License

[MIT](LICENSE).
