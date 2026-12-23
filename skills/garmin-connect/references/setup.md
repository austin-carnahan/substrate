# Setting up the Garmin MCP server

Last checked: 2026-12-22. The server is
[Taxuspt/garmin_mcp](https://github.com/Taxuspt/garmin_mcp) (MIT licence),
built on the python-garminconnect library. It runs on the user's own
computer and talks to Garmin with their login. It isn't made or endorsed by
Garmin, and Garmin has broken this kind of access before (March 2026); if
logins suddenly fail for everyone, check the repo's issues.

When guiding someone, give one step at a time, say what each step does,
and wait for them to say it worked. Never ask them to paste their password
or a login code into the chat: those go only into the Terminal.

## 1. Install uv (once)

uv runs the server without a separate Python install.

- **Mac:** open Terminal and run
  `curl -LsSf https://astral.sh/uv/install.sh | sh`, then close and reopen
  Terminal.
- **Windows:** open PowerShell and run
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`.

Check: `uvx --version` prints a version number.

## 2. Log in to Garmin (once, and again about every six months)

In Terminal:

```sh
uvx --python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp garmin-mcp-auth
```

It asks for the Garmin email and password, and a code if the account uses
two-step verification. It saves a login token in `~/.garminconnect` (only
that user can read it); the password itself isn't stored. Check:
`… garmin-mcp-auth --verify` (same command plus `--verify`).

## 3. Connect the app

Use the section for the app they use. Afterwards, fully quit and reopen the
app.

### Claude desktop app (Mac or Windows)

1. Download `garmin-mcp.dxt` from the repo's
   [Releases page](https://github.com/Taxuspt/garmin_mcp/releases).
2. Double-click it (or drag it onto the Claude window) and choose Install.
   Leave the email and password boxes empty: step 2 already logged in.
   Claude warns that the extension can access everything on the computer
   and is unverified. That's true of every local extension: the server
   runs as the user, unsandboxed. Claude itself only gets the server's
   Garmin tools. The extension runs the repo's latest version each time
   it starts; that's deliberate, so fixes arrive without anyone sending
   a new file.
3. Quit Claude (⌘Q) and reopen it. "Garmin Connect" appears under
   Settings → Plugins, as an active connector, and in the chat's tools
   menu.

Claude finds `uvx` through the same settings Terminal uses (tested
2026-12-22), so a fresh uv install works. If the extension still won't
start ("uvx not found", `spawn uvx ENOENT` in the logs), add the server by
hand instead: quit Claude, open
`~/Library/Application Support/Claude/claude_desktop_config.json`, and add
an `mcpServers` entry with the full path to uvx (`which uvx` in Terminal
prints it), keeping whatever else is in the file:

```json
{"mcpServers": {"garmin": {
  "command": "/Users/NAME/.local/bin/uvx",
  "args": ["--python", "3.12", "--from", "git+https://github.com/Taxuspt/garmin_mcp", "garmin-mcp"]
}}}
```

### ChatGPT desktop app

Settings → MCP servers → Add server. Name `garmin`, type STDIO, command
`uvx` (or its full path), arguments
`--python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp garmin-mcp`.
Save, then restart. ChatGPT on the web can't reach a server on the user's
computer; there, this skill can explain but not act.

### Claude Code

```sh
claude mcp add --scope user garmin -- uvx --python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp garmin-mcp
```

### Codex

```sh
codex mcp add garmin -- uvx --python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp garmin-mcp
```

### Anything else that speaks MCP

Run `uvx --python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp
garmin-mcp` as a stdio server. To run it as an HTTP service instead, see
the repo's README; protect it with `GARMIN_MCP_HTTP_TOKEN` and never expose
it to the internet, because it has full access to the account.

## 4. Add this skill

- **Claude app:** check Settings → Capabilities → "Code execution and file
  creation" is on. Then Settings → Plugins → Add plugin (top right) →
  Upload plugin, and drop in `garmin-connect.zip`; quit and reopen Claude
  before it shows up. The zip must hold the `garmin-connect` folder itself,
  not loose files. (Tested 2026-12-22; menu names shift between app
  versions.)
- **ChatGPT:** Skills → Add → Upload from your computer, with the same zip.
- **Claude Code:** copy the folder to `~/.claude/skills/garmin-connect`.
- **Codex:** copy it to `~/.agents/skills/garmin-connect`.

## 5. Check it works

Ask: "What Garmin watch do I have, and how did I sleep last night?" The
agent should call `get_devices` and `get_sleep_summary` and answer with
real numbers.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| No Garmin tools in the app | The app wasn't fully restarted, or the extension/config didn't load. Claude's logs: `~/Library/Logs/Claude` (Mac), `%LOCALAPPDATA%\Claude\logs` (Windows). |
| Every call fails with a login or token error | Run step 2 again (add `--force-reauth` if it says tokens exist), then restart the app. `garmin-mcp-auth --diagnose` shows which token folder each side uses. |
| Worked for months, then stopped | The token expired (about six months): step 2 again. If that fails too, Garmin may have changed something: check the repo's issues. |
| Too many tools for the app | Optional: set `GARMIN_TOOL_PROFILE` (e.g. `health`, `workouts`, `training`) in the server's environment to load only one area. |
