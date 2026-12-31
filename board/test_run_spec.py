#!/usr/bin/env python3
"""Offline tests for board/run-spec and board/policy.toml. No network.

    python3 -I board/test_run_spec.py

They read examples/user/, never your own user/, so your [policy] overrides
don't change the expected tables.

The expected tables below are written out by hand, not read from the policy:
when the policy changes on purpose, change them too.
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["SUBSTRATE_USER"] = os.path.join(os.path.dirname(HERE), "examples", "user")
PATH = os.path.join(HERE, "run-spec")
_loader = importlib.machinery.SourceFileLoader("run_spec", PATH)
_spec = importlib.util.spec_from_loader("run_spec", _loader)
run_spec = importlib.util.module_from_spec(_spec)
_loader.exec_module(run_spec)

ROLES = ["planner", "reviewer", "coder", "checker", "manager"]
DIFFICULTIES = ["Routine", "Standard", "Hard", "Moonshot"]
SCOPES = ["XS", "S", "M", "L"]

# The ladder and the matrix, as decided 2026-12-11.
LADDER = {1: ("sonnet", "medium"), 2: ("sonnet", "high"), 3: ("opus", "high"),
          4: ("opus", "xhigh"), 5: ("fable", "high"), 6: ("fable", "xhigh")}
MATRIX = {  # Difficulty -> planner, reviewer, coder, checker, manager
    "Routine": (1, 1, 1, 1, 2),
    "Standard": (2, 2, 2, 1, 3),
    "Hard": (3, 3, 3, 1, 3),
    "Moonshot": (5, 5, 4, 1, 3),
}
DEPTH = {  # Difficulty -> XS, S, M, L
    "Routine": ("Brief", "Brief", "Normal", "Normal"),
    "Standard": ("Brief", "Normal", "Normal", "Detailed"),
    "Hard": ("Normal", "Normal", "Detailed", "Detailed"),
    "Moonshot": ("Detailed", "Research", "Research", "Research"),
}
WORDS = {  # plan, review, research, pr, dispatcher, checker, manager, report
    "Brief": (400, 200, 200, 200, 80, 100, 100, 300),
    "Normal": (800, 400, 400, 400, 120, 150, 150, 500),
    "Detailed": (1500, 700, 800, 600, 150, 150, 200, 700),
    "Research": (2500, 1000, 2500, 800, 200, 200, 250, 900),
}
ARTIFACTS = ["plan", "review", "research", "pr", "dispatcher", "checker", "manager", "report"]


def run(*argv):
    """Run main(argv); return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = run_spec.main(list(argv))
        except SystemExit as e:  # argparse
            code = e.code
    return code, out.getvalue(), err.getvalue()


def spec(*argv):
    code, out, err = run(*argv)
    if code != 0:
        raise AssertionError("exit %s: %s" % (code, err))
    return json.loads(out)


class AllCombinations(unittest.TestCase):
    def test_80(self):
        seen = 0
        for r, role in enumerate(ROLES):
            for d in DIFFICULTIES:
                for s, scope in enumerate(SCOPES):
                    with self.subTest(role=role, difficulty=d, scope=scope):
                        got = spec("--role", role, "--difficulty", d, "--scope", scope)
                        tier = MATRIX[d][r]
                        depth = DEPTH[d][s]
                        self.assertEqual(got, {
                            "role": role, "difficulty": d, "scope": scope,
                            "defaults_applied": [],
                            "executor": {"name": "claude", "kind": "subagent"},
                            "tier": tier,
                            "model": LADDER[tier][0], "effort": LADDER[tier][1],
                            "depth": depth, "decompose": scope == "L",
                            "max_words": dict(zip(ARTIFACTS, WORDS[depth])),
                            "skills": [],
                            "policy_version": 4,
                        })
                        seen += 1
        self.assertEqual(seen, 80)

    def test_dispatcher_is_tier_1(self):
        for d in DIFFICULTIES:
            got = spec("--role", "dispatcher", "--difficulty", d)
            self.assertEqual((got["tier"], got["model"], got["effort"]), (1, "sonnet", "medium"))
        got = spec("--role", "dispatcher")
        self.assertEqual(got["tier"], 1)


class Defaults(unittest.TestCase):
    def test_blank_and_omitted(self):
        cases = [
            (["--difficulty", "", "--scope", "S"], "Standard", "S", ["difficulty"]),
            (["--scope", "XS"], "Standard", "XS", ["difficulty"]),
            (["--difficulty", "Hard", "--scope", " "], "Hard", "M", ["scope"]),
            (["--difficulty", "Hard"], "Hard", "M", ["scope"]),
            ([], "Standard", "M", ["difficulty", "scope"]),
            (["--difficulty", "", "--scope", ""], "Standard", "M", ["difficulty", "scope"]),
        ]
        for args, d, s, applied in cases:
            with self.subTest(args=args):
                got = spec("--role", "coder", *args)
                self.assertEqual((got["difficulty"], got["scope"], got["defaults_applied"]),
                                 (d, s, applied))
        self.assertEqual(spec("--role", "coder")["tier"], 2)

    def test_case_insensitive(self):
        got = spec("--role", "Planner", "--difficulty", "moonSHOT", "--scope", "xs")
        self.assertEqual((got["role"], got["difficulty"], got["scope"], got["tier"]),
                         ("planner", "Moonshot", "XS", 5))


class Invalid(unittest.TestCase):
    def assertRejected(self, *argv, code=2):
        got, out, err = run(*argv)
        self.assertEqual(got, code, err)
        self.assertEqual(out, "")
        self.assertTrue(err.strip())

    def test_unknown_values(self):
        self.assertRejected("--role", "implementer")
        self.assertRejected("--role", "remote-reviewer")  # a planned role: no tier yet
        self.assertRejected("--role", "coder", "--difficulty", "Easy")
        self.assertRejected("--role", "coder", "--scope", "XL")

    def test_missing_role(self):
        self.assertRejected("--difficulty", "Hard", "--scope", "M")
        self.assertRejected("--role", "", "--difficulty", "Hard")

    def test_tier_needs_reason(self):
        self.assertRejected("--role", "planner", "--tier", "5")
        self.assertRejected("--role", "planner", "--tier", "5", "--reason", " ")
        self.assertRejected("--role", "planner", "--reason", "no tier")
        self.assertRejected("--role", "planner", "--tier", "7", "--reason", "x")

    def test_tier_override(self):
        got = spec("--role", "planner", "--difficulty", "Hard", "--tier", "5",
                   "--reason", "the owner asked")
        self.assertEqual((got["tier"], got["model"], got["effort"]), (5, "fable", "high"))
        self.assertEqual(got["override"], {"tier": 5, "from_tier": 3, "reason": "the owner asked"})
        self.assertNotIn("override", spec("--role", "planner"))

    def test_old_python(self):
        with mock.patch.object(run_spec.sys, "version_info", (3, 9, 6)):
            self.assertRejected("--role", "coder", code=1)

    def test_malformed_policy(self):
        with open(run_spec.POLICY, encoding="utf-8") as f:
            good = f.read()
        bad = {
            "syntax": good.replace("[defaults]", "[defaults", 1),
            "missing tier": good.replace('5 = { model = "fable", effort = "high" }\n', ""),
            "role without executor": good.replace('executor = "claude"\n', "", 1),
            "unknown executor": good.replace('executor = "claude"', 'executor = "ghost"', 1),
            "dispatcher without executor": good.replace(
                '[dispatcher]\nexecutor = "claude"\n', "[dispatcher]\n"),
            "unimplemented kind": good.replace('kind = "subagent"', 'kind = "github"'),
            "no executors": good.replace("[executors.claude]", "[x.claude]", 1),
            "missing cell": good.replace('L = "Research" }', '}', 1),
            "zero words": good.replace("plan = 400", "plan = 0", 1),
            "bad effort": good.replace('effort = "medium"', 'effort = "extreme"', 1),
            "string version": good.replace("version = 4", 'version = "4"', 1),
            "skills not a list": good.replace("skills = []", 'skills = "simplify"', 1),
            "unknown approves": good.replace('approves = ["Routine", "Standard"]',
                                             'approves = ["Easy"]', 1),
            "negative fix rounds": good.replace("fix_rounds = 2", "fix_rounds = -1", 1),
            "no review limit": good.replace("review_limit = 2\n", "", 1),
            "bad added scope": good.replace('added_max_scope = "M"', 'added_max_scope = "XXL"', 1),
            "no max tier": good.replace("max_tier = 4", 'max_tier = "four"', 1),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in bad.items():
                with self.subTest(name):
                    self.assertNotEqual(text, good)
                    path = os.path.join(tmp, "policy.toml")
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(text)
                    self.assertRejected("--role", "coder", "--policy", path, code=1)
            self.assertRejected("--role", "coder", "--policy",
                                os.path.join(tmp, "missing.toml"), code=1)


class Executors(unittest.TestCase):
    """Executor resolution, on temporary policies edited from the real one."""

    @classmethod
    def setUpClass(cls):
        with open(run_spec.POLICY, encoding="utf-8") as f:
            cls.good = f.read()

    def policy(self, tmp, text):
        path = os.path.join(tmp, "policy.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_second_executor_per_role(self):
        # A role can name another executor; its tier map decides model and effort.
        extra = ('\n[executors.local]\nkind = "subagent"\n\n[executors.local.tiers]\n'
                 '1 = { model = "haiku", effort = "low" }\n'
                 '2 = { model = "haiku", effort = "high" }\n'
                 '3 = { model = "haiku", effort = "max" }\n'
                 '5 = { model = "haiku", effort = "max" }\n')
        text = self.good.replace('[roles.reviewer]\nexecutor = "claude"',
                                 '[roles.reviewer]\nexecutor = "local"') + extra
        with tempfile.TemporaryDirectory() as tmp:
            path = self.policy(tmp, text)
            got = spec("--role", "reviewer", "--difficulty", "Hard", "--policy", path)
            self.assertEqual(got["executor"], {"name": "local", "kind": "subagent"})
            self.assertEqual((got["tier"], got["model"], got["effort"]), (3, "haiku", "max"))
            # --tier must exist in this role's executor, not just on the ladder.
            code, out, err = run("--role", "reviewer", "--tier", "4", "--reason", "x",
                                 "--policy", path)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("'local'", err)
            # The coder still uses claude.
            self.assertEqual(spec("--role", "coder", "--policy", path)["executor"]["name"],
                             "claude")

    def test_role_tier_missing_from_executor(self):
        text = self.good.replace('[executors.claude.tiers]\n1 = { model = "sonnet", effort = "medium" }\n',
                                 '[executors.claude.tiers]\n')
        self.assertNotEqual(text, self.good)
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("--role", "coder", "--policy", self.policy(tmp, text))
            self.assertEqual((code, out), (1, ""))
            self.assertIn("no such tier", err)

    def test_unknown_executor_names_it(self):
        text = self.good.replace('executor = "claude"', 'executor = "ghost"', 1)
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("--role", "planner", "--policy", self.policy(tmp, text))
            self.assertEqual((code, out), (1, ""))
            self.assertIn("ghost", err)

    def test_unimplemented_kind_names_it(self):
        text = self.good.replace('kind = "subagent"', 'kind = "github"')
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run("--role", "planner", "--policy", self.policy(tmp, text))
            self.assertEqual((code, out), (1, ""))
            self.assertIn("isn't implemented", err)


class PolicyInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = run_spec.load_policy(run_spec.POLICY)

    def test_complete(self):
        p = self.policy
        self.assertIsInstance(p["version"], int)
        self.assertEqual(p["difficulties"], DIFFICULTIES)
        self.assertEqual(p["scopes"], SCOPES)
        self.assertEqual(list(p["executors"]), ["claude"])
        self.assertEqual(p["executors"]["claude"]["kind"], "subagent")
        self.assertEqual({int(n): (t["model"], t["effort"])
                          for n, t in p["executors"]["claude"]["tiers"].items()}, LADDER)
        for role in ROLES:
            self.assertEqual(p["roles"][role]["executor"], "claude", role)
        self.assertEqual(p["dispatcher"]["executor"], "claude")
        for d in DIFFICULTIES:
            for s in SCOPES:
                self.assertIn(p["depth"][d][s], p["max_words"])
        for depth, words in p["max_words"].items():
            self.assertEqual(sorted(words), sorted(ARTIFACTS), depth)
            for w in words.values():
                self.assertTrue(isinstance(w, int) and w > 0)

    def test_models_and_efforts(self):
        for t in self.policy["executors"]["claude"]["tiers"].values():
            self.assertIn(t["model"], {"sonnet", "opus", "fable"})
            self.assertIn(t["effort"], {"low", "medium", "high", "xhigh", "max"})

    def test_fable_only_for_moonshot(self):
        p = self.policy
        tiers = p["executors"]["claude"]["tiers"]
        for role, row in p["roles"].items():
            for d, n in row["tier"].items():
                if tiers[str(n)]["model"] == "fable":
                    self.assertEqual(d, "Moonshot", role)
        self.assertNotEqual(tiers[str(p["dispatcher"]["tier"])]["model"], "fable")

    def test_checker_tier_1(self):
        self.assertEqual(set(self.policy["roles"]["checker"]["tier"].values()), {1})

    def test_usage_limit_pauses(self):
        self.assertEqual(self.policy["usage_limit"]["action"], "pause")
        self.assertIs(self.policy["usage_limit"]["accept_usage_credits"], False)

    def test_escalation_never_reaches_fable(self):
        tiers = self.policy["executors"]["claude"]["tiers"]
        top = self.policy["escalation"]["max_tier"]
        for n, t in tiers.items():
            if int(n) <= top:
                self.assertNotEqual(t["model"], "fable", n)

    def test_client_rules_as_decided(self):
        """Decided 2026-12-22; the lead-mode limit stays 2."""
        self.assertEqual(self.policy["preflight"]["review_limit"], 2)
        self.assertEqual(self.policy["client"], {
            "approves": ["Routine", "Standard"], "fix_rounds": 2, "review_limit": 4,
            "blocked_retries": 1, "passes": 2, "added_per_sprint": 2, "added_max_scope": "M"})
        for role in ROLES:
            self.assertEqual(self.policy["roles"][role]["skills"], [], role)


class Escalate(unittest.TestCase):
    def test_one_tier_up(self):
        got = spec("--role", "coder", "--difficulty", "Standard", "--escalate")
        self.assertEqual((got["tier"], got["model"], got["effort"]), (3, "opus", "high"))
        self.assertEqual(got["override"], {"tier": 3, "from_tier": 2,
                                           "reason": "escalation_requested (policy)"})
        self.assertEqual(spec("--role", "planner", "--difficulty", "Hard", "--escalate")["tier"], 4)

    def test_past_the_limit_needs_the_owner(self):
        for role, d in (("coder", "Moonshot"), ("planner", "Moonshot"), ("reviewer", "Moonshot")):
            code, out, err = run("--role", role, "--difficulty", d, "--escalate")
            self.assertEqual((code, out), (3, ""), role)
            self.assertIn("owner", err)

    def test_not_with_tier_or_for_the_dispatcher(self):
        for args in (["--role", "coder", "--escalate", "--tier", "3", "--reason", "x"],
                     ["--role", "dispatcher", "--escalate"]):
            code, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)


class RepoRules(unittest.TestCase):
    """--repo, with a board.toml in a temporary user folder."""
    SETTINGS = ('[repos]\n"octo/game" = "push"\n"octo/lib" = "push"\n"octo/notes" = "local"\n'
                '[clients]\n"octo/game" = 7\n'
                '[bot]\nslug = "octo-bots"\napp_id = 1\nuser_id = 2\nkeychain_service = "k"\n')

    def rules(self, repo, extra="", code=0):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write(self.SETTINGS + extra)
            out = subprocess.run([sys.executable, "-I", PATH, "--role", "dispatcher", "--repo", repo],
                                 capture_output=True, text=True,
                                 env=dict(os.environ, SUBSTRATE_USER=tmp))
        self.assertEqual(out.returncode, code, out.stderr)
        return json.loads(out.stdout)["rules"] if code == 0 else out.stderr

    def test_client_repo(self):
        self.assertEqual(self.rules("octo/game"), {
            "client": True, "mode": "push", "brief": 7, "review_limit": 4, "fix_rounds": 2,
            "approves": ["Routine", "Standard"], "blocked_retries": 1, "passes": 2,
            "added_per_sprint": 2, "added_max_scope": "M", "escalation_max_tier": 4})

    def test_lead_repo(self):
        self.assertEqual(self.rules("octo/lib"),
                         {"client": False, "mode": "push", "review_limit": 2})
        self.assertEqual(self.rules("octo/notes")["mode"], "local")

    def test_user_overrides(self):
        got = self.rules("octo/game", "[policy.client]\nreview_limit = 6\nfix_rounds = 1\n")
        self.assertEqual((got["review_limit"], got["fix_rounds"]), (6, 1))
        self.assertEqual(self.rules("octo/lib", "[policy.preflight]\nreview_limit = 3\n")
                         ["review_limit"], 3)

    def test_repo_names_ignore_case(self):
        self.assertEqual(self.rules("Octo/Game")["brief"], 7)
        self.assertFalse(self.rules("OCTO/lib")["client"])

    def test_unknown_repo(self):
        self.assertIn("[repos]", self.rules("octo/elsewhere", code=2))


DEFINITIONS = ["substrate-planner", "substrate-reviewer", "substrate-coder", "substrate-checker",
               "substrate-manager"]
# Files that link to the policy and must not restate its routing.
NO_ROUTING = ["roles.md", "protocol.md", "client.md", "../skills/dispatch/SKILL.md",
              "../skills/sprint/SKILL.md", "../skills/board/SKILL.md", "README.md",
              "sprints.md"] + ["agents/%s.md" % d for d in DEFINITIONS]
MODEL_EFFORT = re.compile(r"\b(sonnet|opus|fable|haiku)\b\s*[/,]\s*(low|medium|high|xhigh|max)\b",
                          re.I)
MODEL_ROW = re.compile(r"^\s*\|.*\b(sonnet|opus|fable|haiku)\b", re.I)


def frontmatter(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    assert lines[0] == "---", path
    end = lines.index("---", 1)
    return dict(l.split(":", 1) for l in lines[1:end] if l.strip())


class Definitions(unittest.TestCase):
    def test_definitions(self):
        found = sorted(f[:-3] for f in os.listdir(os.path.join(HERE, "agents")))
        self.assertEqual(found, sorted(DEFINITIONS))
        for d in DEFINITIONS:
            with self.subTest(d):
                fm = frontmatter(os.path.join(HERE, "agents", d + ".md"))
                self.assertEqual(fm["name"].strip(), d)
                self.assertTrue(fm["description"].strip())
                self.assertNotIn("model", fm)  # the dispatcher passes them per spawn
                self.assertNotIn("effort", fm)
        for name in ("substrate-checker", "substrate-manager"):  # they never write the repo
            fm = frontmatter(os.path.join(HERE, "agents", name + ".md"))
            self.assertEqual({t.strip() for t in fm["disallowedTools"].split(",")},
                             {"Edit", "Write", "NotebookEdit"}, name)

    def test_routing_not_copied(self):
        for rel in NO_ROUTING:
            with self.subTest(rel):
                with open(os.path.join(HERE, rel), encoding="utf-8") as f:
                    for n, line in enumerate(f, 1):
                        self.assertIsNone(MODEL_EFFORT.search(line), "%s:%d" % (rel, n))
                        self.assertIsNone(MODEL_ROW.search(line), "%s:%d" % (rel, n))


class Script(unittest.TestCase):
    def test_runs_as_a_program(self):
        out = subprocess.run([sys.executable, "-I", PATH, "--role", "coder", "--difficulty",
                              "Hard", "--scope", "M"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["effort"], "high")

    def test_user_overrides(self):
        """[policy] in the user's board.toml changes the result; --policy ignores it."""
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write('[policy.roles.coder.tier]\nHard = 4\n')
            env = dict(os.environ, SUBSTRATE_USER=tmp)
            args = [sys.executable, "-I", PATH, "--role", "coder", "--difficulty", "Hard"]
            out = subprocess.run(args, capture_output=True, text=True, env=env)
            self.assertEqual(json.loads(out.stdout)["tier"], 4, out.stderr)
            out = subprocess.run(args + ["--policy", run_spec.POLICY], capture_output=True,
                                 text=True, env=env)
            self.assertEqual(json.loads(out.stdout)["tier"], 3, out.stderr)
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write('[policy.roles.coder.tier]\nHard = 9\n')  # no such tier
            out = subprocess.run(args, capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 1)
            self.assertIn("no such tier", out.stderr)

    def test_skills_come_from_the_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write('[policy.roles.coder]\nskills = ["simplify", "my-rules"]\n')
            env = dict(os.environ, SUBSTRATE_USER=tmp)
            for role, want in (("coder", ["simplify", "my-rules"]), ("reviewer", [])):
                out = subprocess.run([sys.executable, "-I", PATH, "--role", role],
                                     capture_output=True, text=True, env=env)
                self.assertEqual(json.loads(out.stdout)["skills"], want, out.stderr)


if __name__ == "__main__":
    unittest.main()
