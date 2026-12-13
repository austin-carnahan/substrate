# Substrate

What every agent on this machine should know, in any project and any agent
tool (Claude Code, Codex, others): who the owner is, what they can reach, how
they like to work, and the notes and skills that hold across projects. It is
installed at `~/.substrate`; paths below start there.

**Read `~/.substrate/user/USER.md` now, unless it's already in your
context.** (Claude Code loads it; other tools may not.) It says who the owner
is and indexes their systems and notes. "The owner" here and in every
Substrate file is the person it describes.

**Precedence:** the owner's request, then the current project's own
`AGENTS.md`/`CLAUDE.md`, then `USER.md`, then this file.

## Where things live

Everything about the owner is in `~/.substrate/user/`, which is private (git
ignores it). Everything else is the tool, shared by everyone who uses it.

| Where | What it holds | It belongs there when… | Read it |
| --- | --- | --- | --- |
| `user/USER.md` | Who the owner is and how to work with them, on one page; the index of the rest | an agent needs it in almost any session | Always |
| `user/systems/` | Facts about things the owner can reach: machines, services, tool setups | it's about a thing, and true whatever the task | When its line in the `USER.md` index matches the task |
| `user/notes/` | What holds across projects but isn't settled: lessons, a process still changing, preferences by topic. One file per topic | another tool, on another project, would want it | When its line in the index matches the task |
| `skills/`, `user/skills/` | Guidance for a kind of task (`SKILL.md` folders). `skills/` is shared; `user/skills/` is the owner's own | it's stable enough to follow without the owner | Your tool loads a skill when the task matches its description |
| `user/board.toml` | Settings the board's scripts read | | Through `board/config.py`, never directly |
| `board/` | The agent queue on a GitHub Project: [board/README.md](board/README.md) | | When planning work or delegating issues to agents |

## What Substrate is not

Not a shared memory for every agent and session. It holds only what is true
across projects. The test: *would this still be true if the owner started an
unrelated project tomorrow?* Everything else stays where it belongs:

- **One project's** knowledge, notes and decisions: that project's
  `AGENTS.md`, docs and design notes.
- **One agent's** memory and skills: with that agent.
- **A tool's own** working memory: stays in the tool. Substrate doesn't
  replace it.

When something learned in a project or kept in a tool's memory turns out to
hold everywhere, move it into a note here and remove the original, so
there's one copy.

## Always

- Never put secrets in files, commits or messages. Note *where* a secret
  lives (a keychain, an ignored `.env`), never its value.
- Ask before anything destructive or outward-facing (deleting data,
  publishing, pushing, messaging people) unless the owner already said to.
- Before building something, check whether it already exists: a published
  version, a script in the repo, a service already running. Test what you
  find before adopting it.
- One copy of everything: link or point to the source instead of copying
  text, skills or settings between places.
- Procedures and tool knowledge for agents are skills (`SKILL.md`), not
  runbook files in an agent's workspace: one pattern, which every agent tool
  discovers by itself. Operator docs written for people stay in a repo's
  `runbooks/`.

## Notes: writing and promoting

- **Write a note** when you learn something that passes the notes test: add a
  dated entry to the topic's file in `user/notes/`, and say in your reply
  that you did. No need to ask first.
- **A new topic file** also needs its line in the `USER.md` index (a link
  and when to read it); otherwise no agent will find it. Keep topics few: add
  to an existing file when one fits.
- **Suggest a promotion** whenever you read or add to a note that now passes
  another row's test: a settled one-liner belongs in `USER.md`, a fact about
  a machine in `user/systems/`, stable task guidance in a skill. Signs it has
  settled: it was followed as written with no correction, or the owner has
  made the same correction twice. Say so at the end of your reply, with the
  wording and where it would go. Don't make the change yourself.
- **`USER.md`, `user/systems/` and skills change only with the owner's
  agreement**: propose the edit, then make it when they say so, and don't
  rewrite guidance they curated unasked. (Index lines for notes you add are
  the exception.)
- **The index gives full paths** (`~/.substrate/user/systems/…`), because
  you'll be reading it from some other project's folder.

## Changing the tool

Everything outside `user/` is shared: change it on a branch, through a pull
request, and never put anything about the owner there. The rules are in
[README.md](README.md#contributing); read them before you edit a shared file.
