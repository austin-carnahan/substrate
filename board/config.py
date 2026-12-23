#!/usr/bin/env python3
"""The one loader for Substrate's settings.

    board/config.py                    print the resolved settings as JSON
    board/config.py --get owner.login  print one value (dotted path)
    board/config.py --check            report problems, unknown keys and the
                                       defaults in effect; exit 1 on a problem

Two files, read here and nowhere else:

  board/policy.toml   committed, nothing private: tiers, executors, word
                      ceilings, limits.
  user/board.toml     yours, gitignored: who you are on GitHub, your board,
                      your repos, which of them are client repos, the
                      optional bot App. Its [policy] table overrides any
                      policy.toml value.

Every setting has a default (DEFAULTS below), so an older board.toml keeps
working when a setting is added. `version` in board.toml is the format's
version: this loader refuses a newer one than it knows.

The user folder is $SUBSTRATE_USER, or user/ beside board/. Without a
board.toml the defaults apply, which is enough for run-spec and the tests;
anything that needs your board says what to fill in.

Stdlib only; Python 3.11+ (tomllib). Offline tests: python3 -I board/test_config.py
"""
import copy
import json
import os
import socket
import subprocess
import sys

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
POLICY = os.path.join(HERE, "policy.toml")
VERSION = 1  # the board.toml format this loader reads
MODES = ("push", "local")
OWNER_TYPES = ("user", "organization")

# Every setting and its default. A blank string means "work it out":
# owner.login from the logged-in gh, owner.machine from the hostname,
# board.owner from owner.login, paths.worktrees from paths.code.
DEFAULTS = {
    "version": VERSION,
    "owner": {"login": "", "machine": ""},
    "board": {"owner": "", "owner_type": "user", "number": 0},
    "team_boards": [],
    "paths": {"code": "~/Code", "worktrees": ""},
    "repos": {},
    "clients": {},
    "bot": {"slug": "", "app_id": 0, "user_id": 0, "keychain_service": "",
            "keychain_account": "private-key", "key_command": ""},
    "policy": {},
}
TEAM_BOARD = {"owner": "", "owner_type": "organization", "number": 0}


class ConfigError(Exception):
    pass


def user_dir():
    return os.path.expanduser(os.environ.get("SUBSTRATE_USER") or os.path.join(ROOT, "user"))


def read_toml(path):
    if sys.version_info < (3, 11) or tomllib is None:
        raise ConfigError("needs Python 3.11 or later (tomllib); this is %d.%d"
                          % sys.version_info[:2])
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError("can't read %s: %s" % (path, e))


def merge(base, over):
    """`over` laid on `base`, table by table; anything else is replaced."""
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def unknown_keys(raw, known=DEFAULTS, prefix=""):
    """Dotted names in a board.toml that this loader doesn't read."""
    found = []
    for k, v in raw.items():
        name = prefix + k
        if k not in known:
            found.append(name)
        elif name in ("repos", "clients", "policy"):
            continue  # free-form tables
        elif name == "team_boards":
            for i, t in enumerate(v if isinstance(v, list) else []):
                found += unknown_keys(t, TEAM_BOARD, "team_boards[%d]." % i)
        elif isinstance(v, dict) and isinstance(known[k], dict):
            found += unknown_keys(v, known[k], name + ".")
    return found


def load(directory=None):
    """The settings: user/board.toml over DEFAULTS, checked and filled in.

    Never touches the network. `_file` is the board.toml read, or None.
    """
    directory = directory or user_dir()
    path = os.path.join(directory, "board.toml")
    raw = read_toml(path) if os.path.exists(path) else {}
    version = raw.get("version", VERSION)
    if not isinstance(version, int) or isinstance(version, bool):
        raise ConfigError("%s: version must be a whole number" % path)
    if version > VERSION:
        raise ConfigError("%s is format version %d; this Substrate reads up to %d. "
                          "Update Substrate (git pull)." % (path, version, VERSION))
    cfg = merge(DEFAULTS, raw)
    cfg["team_boards"] = [merge(TEAM_BOARD, t) for t in cfg["team_boards"]]
    check(cfg, path)

    cfg["_file"] = path if raw else None
    cfg["_unknown"] = unknown_keys(raw)
    cfg["_user_dir"] = directory
    paths = cfg["paths"]
    paths["code"] = os.path.expanduser(paths["code"])
    paths["worktrees"] = (os.path.expanduser(paths["worktrees"]) if paths["worktrees"]
                          else os.path.join(paths["code"], ".worktrees"))
    cfg["owner"]["machine"] = cfg["owner"]["machine"] or socket.gethostname().split(".")[0]
    cfg["board"]["owner"] = cfg["board"]["owner"] or cfg["owner"]["login"]
    bot = cfg["bot"]
    bot["configured"] = bool(bot["slug"] and bot["app_id"])
    if bot["configured"]:
        bot["login"] = bot["slug"] + "[bot]"
        bot["name"] = bot["login"]
        bot["email"] = "%s+%s@users.noreply.github.com" % (bot["user_id"], bot["login"])
    return cfg


def check(cfg, path):
    def need(ok, what):
        if not ok:
            raise ConfigError("%s: %s" % (path, what))

    def number(v):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0

    for table in ("owner", "board", "paths", "repos", "clients", "bot", "policy"):
        need(isinstance(cfg[table], dict), "[%s] must be a table" % table)
    need(isinstance(cfg["team_boards"], list), "team_boards must be a list of tables")
    for name in ("login", "machine"):
        need(isinstance(cfg["owner"][name], str), "owner.%s must be text" % name)
    for name in ("code", "worktrees"):
        need(isinstance(cfg["paths"][name], str), "paths.%s must be text" % name)
    for where, b in [("board", cfg["board"])] + [
            ("team_boards[%d]" % i, t) for i, t in enumerate(cfg["team_boards"])]:
        need(isinstance(b, dict), "%s must be a table" % where)
        need(isinstance(b["owner"], str), "%s.owner must be text" % where)
        need(b["owner_type"] in OWNER_TYPES,
             "%s.owner_type must be one of: %s" % (where, ", ".join(OWNER_TYPES)))
        need(number(b["number"]), "%s.number must be a whole number" % where)
    for i, t in enumerate(cfg["team_boards"]):
        need(t["owner"] and t["number"], "team_boards[%d] needs owner and number" % i)
    for repo, mode in cfg["repos"].items():
        need(repo.count("/") == 1 and all(repo.split("/")),
             "repos: %r isn't owner/name" % repo)
        need(mode in MODES, "repos: %s is %r; it must be one of: %s"
             % (repo, mode, ", ".join(MODES)))
    for repo, brief in cfg["clients"].items():
        need(repo in cfg["repos"], "clients: %s isn't in [repos] (spell it the same way "
             "in both)" % repo)
        need(cfg["repos"][repo] == "push", "clients: %s must be in push mode (in local "
             "mode every PR waits for you to push it)" % repo)
        need(number(brief) and brief > 0, "clients: %s needs the number of its brief "
             "issue (board/client.md, The brief)" % repo)
    bot = cfg["bot"]
    for name in ("slug", "keychain_service", "keychain_account", "key_command"):
        need(isinstance(bot[name], str), "bot.%s must be text" % name)
    for name in ("app_id", "user_id"):
        need(number(bot[name]), "bot.%s must be a whole number" % name)
    if bot["slug"] or bot["app_id"]:
        need(bot["slug"] and bot["app_id"] and bot["user_id"],
             "[bot] needs slug, app_id and user_id together")
        need(bot["key_command"] or bot["keychain_service"],
             "[bot] needs keychain_service or key_command, to find its private key")
    if not bot["slug"]:
        pushing = sorted(r for r, m in cfg["repos"].items() if m == "push")
        need(not pushing, "repos in push mode need a [bot]: %s. Set them to \"local\", or "
             "add the App (board/README.md, The bot App)" % ", ".join(pushing))


def policy(path=None, cfg=None):
    """policy.toml with the user's [policy] overrides laid on top.

    An explicit path is read alone, with no overrides (tests, trying a draft).
    """
    if path:
        return read_toml(path)
    cfg = cfg if cfg is not None else load()
    return merge(read_toml(POLICY), cfg["policy"])


def owner_login(cfg):
    """owner.login, or whoever gh is logged in as (the only network call here)."""
    if cfg["owner"]["login"]:
        return cfg["owner"]["login"]
    try:
        out = subprocess.run(["gh", "api", "user", "--jq", ".login"],
                             capture_output=True, text=True)
        login = out.stdout.strip() if out.returncode == 0 else ""
    except FileNotFoundError:
        login = ""
    if not login:
        where = ("owner.login is blank in %s" % cfg["_file"] if cfg["_file"] else
                 "there's no %s (run ./install to create it)"
                 % os.path.join(cfg["_user_dir"], "board.toml"))
        raise ConfigError("can't tell who you are: %s, and gh isn't installed or logged in "
                          "(https://cli.github.com, then gh auth login -s project)" % where)
    return login


def board(cfg):
    """(owner_type, owner, number) of your board, or a ConfigError saying what to set."""
    b = cfg["board"]
    if not b["number"]:
        raise ConfigError("no board yet: set [board] number in %s, or run board/setup "
                          "to create one" % os.path.join(cfg["_user_dir"], "board.toml"))
    return b["owner_type"], b["owner"] or owner_login(cfg), b["number"]


def resolved(cfg, ask_gh=True):
    """What --get and the JSON output show: no underscore keys, the policy
    overrides left out (run-spec applies them), blanks worked out. A blank
    owner.login is asked of gh unless ask_gh is False."""
    out = {k: copy.deepcopy(v) for k, v in cfg.items() if not k.startswith("_") and k != "policy"}
    if ask_gh:
        out["owner"]["login"] = owner_login(cfg)
        out["board"]["owner"] = out["board"]["owner"] or out["owner"]["login"]
    out["user_dir"] = cfg["_user_dir"]
    out["substrate"] = ROOT
    return out


def report(cfg):
    """--check: lines to print, and whether anything is wrong."""
    lines, bad = [], False
    if not cfg["_file"]:
        lines.append("no %s: defaults only. Run ./install to create it from examples/user/."
                     % os.path.join(cfg["_user_dir"], "board.toml"))
        bad = True
    for name in cfg["_unknown"]:
        lines.append("unknown setting, ignored: %s" % name)
    if cfg["_file"]:
        raw = read_toml(cfg["_file"])
        if "version" not in raw:
            lines.append("no version line: assuming %d. Add: version = %d" % (VERSION, VERSION))
        if not cfg["board"]["number"] and not cfg["repos"]:
            lines.append("the board isn't set up (optional): board/README.md, Setting it up.")
        elif not cfg["board"]["number"]:
            lines.append("board.number isn't set: board/sync and /dispatch can't find your "
                         "board. Run board/setup, or fill it in.")
            bad = True
        elif not cfg["repos"]:
            lines.append("[repos] is empty: the sync has nothing to add to the board.")
        if cfg["repos"] and not os.path.isdir(cfg["paths"]["code"]):
            lines.append("paths.code is %s, which doesn't exist: /dispatch looks for your "
                         "clones there." % cfg["paths"]["code"])
            bad = True
        if not cfg["bot"]["configured"]:
            lines.append("no [bot]: every repo runs in local mode (agents stop at a local "
                         "branch). That's the intended way to start.")
        unset = [table if not isinstance(value, dict) or not value else "%s.%s" % (table, key)
                 for table, value in DEFAULTS.items()
                 if table not in ("version", "policy", "bot", "team_boards", "repos", "clients")
                 for key in (value if isinstance(value, dict) and value else [None])
                 if (table not in raw if key is None else key not in raw.get(table, {}))]
        if unset:
            lines.append("not in your board.toml, so the default applies: %s. Each is "
                         "explained in examples/user/board.toml." % ", ".join(unset))
    # The policy with your overrides must still be one run-spec accepts.
    out = subprocess.run([sys.executable, os.path.join(HERE, "run-spec"), "--role", "dispatcher"],
                         capture_output=True, text=True,
                         env=dict(os.environ, SUBSTRATE_USER=cfg["_user_dir"]))
    if out.returncode != 0:
        lines.append("the policy doesn't hold together%s: %s"
                     % (" with your [policy] overrides" if cfg["policy"] else "",
                        out.stderr.strip().replace("run-spec: ", "")))
        bad = True
    need = policy(cfg=cfg).get("preflight", {}).get("min_free_gb")
    if not isinstance(need, (int, float)) or isinstance(need, bool):
        lines.append("the policy's preflight.min_free_gb must be a number, not %r" % (need,))
        bad = True
    return lines, bad


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        cfg = load()
        if args == ["--check"]:
            lines, bad = report(cfg)
            print("\n".join(lines) if lines else "board.toml: ok")
            return 1 if bad else 0
        if len(args) == 2 and args[0] == "--get":
            # Only the two settings that can default to the gh login need gh.
            value = resolved(cfg, ask_gh=args[1] in ("owner", "owner.login", "board", "board.owner"))
            for part in args[1].split("."):
                if not isinstance(value, dict) or part not in value:
                    raise ConfigError("no such setting: %s" % args[1])
                value = value[part]
            print(value if isinstance(value, (str, int)) and not isinstance(value, bool)
                  else json.dumps(value))
            return 0
        if args:
            print(__doc__.split("\n\n")[1], file=sys.stderr)
            return 2
        print(json.dumps(resolved(cfg), indent=2))
        return 0
    except ConfigError as e:
        print("config: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
