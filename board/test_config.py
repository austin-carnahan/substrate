#!/usr/bin/env python3
"""Offline tests for board/config.py. No network, no gh.

    python3 -I board/test_config.py

They read only examples/user/ and temporary folders, never your own user/.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import config  # noqa: E402

EXAMPLE = os.path.join(config.ROOT, "examples", "user")

FULL = '''
version = 1
[owner]
login = "octo"
machine = "Octo's laptop"
[board]
number = 7
[[team_boards]]
owner = "some-org"
number = 3
[paths]
code = "~/src"
[repos]
"octo/one" = "push"
"some-org/two" = "local"
[clients]
"octo/one" = 12
[bot]
slug = "octo-bots"
app_id = 42
user_id = 99
keychain_service = "octo-key"
[policy.preflight]
min_free_gb = 5
'''


# For --check, which wants paths.code to exist.
REAL = FULL.replace('code = "~/src"', 'code = "%s"' % HERE)


def folder(text=None):
    tmp = tempfile.TemporaryDirectory()
    if text is not None:
        with open(os.path.join(tmp.name, "board.toml"), "w", encoding="utf-8") as f:
            f.write(text)
    return tmp


class Defaults(unittest.TestCase):
    def test_no_file(self):
        with folder() as d:
            cfg = config.load(d)
        self.assertIsNone(cfg["_file"])
        self.assertEqual(cfg["repos"], {})
        self.assertEqual(cfg["team_boards"], [])
        self.assertEqual(cfg["paths"]["code"], os.path.expanduser("~/Code"))
        self.assertEqual(cfg["paths"]["worktrees"],
                         os.path.join(os.path.expanduser("~/Code"), ".worktrees"))
        self.assertFalse(cfg["bot"]["configured"])
        self.assertTrue(cfg["owner"]["machine"])

    def test_example_is_valid_and_all_defaults(self):
        """The template loads, names no unknown setting, and changes nothing."""
        cfg = config.load(EXAMPLE)
        self.assertEqual(cfg["_unknown"], [])
        with folder() as d:
            bare = config.load(d)
        for key in config.DEFAULTS:
            self.assertEqual(cfg[key], bare[key], key)

    def test_example_names_every_setting(self):
        """A setting added to DEFAULTS must be shown in the template."""
        with open(os.path.join(EXAMPLE, "board.toml"), encoding="utf-8") as f:
            text = f.read()
        for table, value in config.DEFAULTS.items():
            if isinstance(value, dict) and value:
                for key in value:
                    self.assertIn(key, text, "%s.%s" % (table, key))
            self.assertIn(table, text, table)

    def test_board_needs_a_number(self):
        with folder() as d:
            with self.assertRaises(config.ConfigError) as e:
                config.board(config.load(d))
        self.assertIn("board/setup", str(e.exception))


class Full(unittest.TestCase):
    def setUp(self):
        self.tmp = folder(FULL)
        self.cfg = config.load(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_values(self):
        cfg = self.cfg
        self.assertEqual(config.board(cfg), ("user", "octo", 7))
        self.assertEqual(cfg["team_boards"],
                         [{"owner": "some-org", "owner_type": "organization", "number": 3}])
        self.assertEqual(cfg["repos"], {"octo/one": "push", "some-org/two": "local"})
        self.assertEqual(cfg["paths"]["code"], os.path.expanduser("~/src"))
        self.assertEqual(cfg["paths"]["worktrees"], os.path.expanduser("~/src/.worktrees"))
        self.assertEqual(cfg["owner"]["machine"], "Octo's laptop")
        self.assertEqual(config.owner_login(cfg), "octo")  # no gh call when set

    def test_bot_identity(self):
        bot = self.cfg["bot"]
        self.assertTrue(bot["configured"])
        self.assertEqual(bot["login"], "octo-bots[bot]")
        self.assertEqual(bot["email"], "99+octo-bots[bot]@users.noreply.github.com")
        self.assertEqual(bot["keychain_account"], "private-key")

    def test_policy_override(self):
        merged = config.policy(cfg=self.cfg)
        self.assertEqual(merged["preflight"]["min_free_gb"], 5)
        self.assertIn("executors", merged)  # the rest of policy.toml is intact
        self.assertEqual(config.policy(config.POLICY)["preflight"]["min_free_gb"], 25)

    def test_resolved_hides_internals(self):
        out = config.resolved(self.cfg)
        self.assertFalse([k for k in out if k.startswith("_")])
        self.assertNotIn("policy", out)
        self.assertEqual(out["board"]["owner"], "octo")
        self.assertEqual(out["substrate"], config.ROOT)


class Invalid(unittest.TestCase):
    def rejects(self, text, needle):
        with folder(text) as d:
            with self.assertRaises(config.ConfigError) as e:
                config.load(d)
        self.assertIn(needle, str(e.exception))

    def test_newer_version(self):
        self.rejects("version = %d" % (config.VERSION + 1), "Update Substrate")

    def test_bad_values(self):
        self.rejects('[repos]\n"octo/one" = "shove"', "octo/one")
        self.rejects('[repos]\n"one" = "local"', "owner/name")
        self.rejects('[board]\nowner_type = "team"', "owner_type")
        self.rejects('[board]\nnumber = "2"', "board.number")
        self.rejects('[[team_boards]]\nowner = "x"', "team_boards[0]")
        self.rejects("owner = 3", "[owner]")
        self.rejects("not toml =", "can't read")

    def test_push_needs_a_bot(self):
        self.rejects('[repos]\n"octo/one" = "push"', "need a [bot]")

    def test_clients(self):
        bot = '[bot]\nslug = "b"\napp_id = 1\nuser_id = 2\nkeychain_service = "k"\n'
        self.rejects('[clients]\n"octo/one" = 1', "isn't in [repos]")
        self.rejects('[repos]\n"octo/one" = "local"\n[clients]\n"octo/one" = 1', "push mode")
        self.rejects('[repos]\n"octo/one" = "push"\n[clients]\n"octo/one" = 0\n' + bot, "brief")
        self.rejects('[repos]\n"octo/one" = "push"\n[clients]\n"octo/one" = "1"\n' + bot, "brief")
        self.rejects('clients = "octo/one"', "[clients]")
        with folder('[repos]\n"octo/one" = "push"\n[clients]\n"octo/one" = 3\n' + bot) as d:
            self.assertEqual(config.load(d)["clients"], {"octo/one": 3})

    def test_half_a_bot(self):
        self.rejects('[bot]\nslug = "octo-bots"', "slug, app_id and user_id")
        self.rejects('[bot]\nslug = "b"\napp_id = 1\nuser_id = 2', "keychain_service or key_command")

    def test_unknown_keys_are_reported_not_fatal(self):
        with folder('colour = "red"\n[owner]\nnickname = "o"\n[repos]\n"a/b" = "local"') as d:
            cfg = config.load(d)
        self.assertEqual(sorted(cfg["_unknown"]), ["colour", "owner.nickname"])


class CommandLine(unittest.TestCase):
    def run_cli(self, directory, *args):
        env = dict(os.environ, SUBSTRATE_USER=directory)
        return subprocess.run([sys.executable, "-I", os.path.join(HERE, "config.py"), *args],
                              capture_output=True, text=True, env=env)

    def test_get_and_json(self):
        with folder(FULL) as d:
            out = self.run_cli(d, "--get", "owner.login")
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "octo"), out.stderr)
            self.assertEqual(self.run_cli(d, "--get", "board.number").stdout.strip(), "7")
            self.assertEqual(json.loads(self.run_cli(d, "--get", "repos").stdout)["octo/one"], "push")
            self.assertEqual(json.loads(self.run_cli(d, "--get", "clients").stdout), {"octo/one": 12})
            self.assertEqual(json.loads(self.run_cli(d).stdout)["bot"]["login"], "octo-bots[bot]")
            self.assertEqual(self.run_cli(d, "--get", "owner.shoe").returncode, 1)
            self.assertEqual(self.run_cli(d, "--frobnicate").returncode, 2)

    def test_check(self):
        with folder(REAL) as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        with folder() as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 1)
            self.assertIn("./install", out.stdout)
        with folder('version = 1\n[owner]\nlogin = "octo"\n') as d:
            out = self.run_cli(d, "--check")  # no board and no repos: not using the board
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertIn("optional", out.stdout)
        with folder('[owner]\nlogin = "octo"\n[repos]\n"octo/one" = "local"\n') as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 1)
            self.assertIn("board.number", out.stdout)
        with folder(FULL.replace("~/src", "/nonexistent/src")) as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 1)
            self.assertIn("paths.code", out.stdout)

    def test_check_validates_policy_overrides(self):
        with folder(REAL.replace("min_free_gb = 5", 'min_free_gb = "ten"')) as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 1)
            self.assertIn("min_free_gb must be a number", out.stdout)
        with folder(REAL + "[policy.roles.coder.tier]\nHard = 9\n") as d:
            out = self.run_cli(d, "--check")
            self.assertEqual(out.returncode, 1)
            self.assertIn("no such tier", out.stdout)

    def test_unknown_owner_says_what_to_do(self):
        with folder() as d:
            env = dict(os.environ, SUBSTRATE_USER=d, PATH="/nonexistent")
            out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "config.py"),
                                  "--get", "owner.login"], capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 1)
        self.assertIn("./install", out.stderr)
        self.assertNotIn("Traceback", out.stderr)

    def test_report_lists_unknown(self):
        with folder(REAL + '\n[owner.extra]\nx = 1\n') as d:
            cfg = config.load(d)
            lines, bad = config.report(cfg)
        self.assertFalse(bad)
        self.assertTrue(any("owner.extra" in l for l in lines))


if __name__ == "__main__":
    unittest.main()
