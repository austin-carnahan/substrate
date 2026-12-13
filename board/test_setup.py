#!/usr/bin/env python3
"""Offline tests for board/setup, on a fake GitHub. No network, no gh.

    python3 -I board/test_setup.py

They read policy.toml and temporary folders, never your own user/.
"""
import argparse
import copy
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "setup")
_loader = importlib.machinery.SourceFileLoader("board_setup", PATH)
_spec = importlib.util.spec_from_loader("board_setup", _loader)
setup = importlib.util.module_from_spec(_spec)
_loader.exec_module(setup)
config = setup.config

TOML = '''version = 1
[owner]
login = "octo"
[board]
owner = ""              # blank: owner.login
owner_type = "user"     # or "organization"
number = %d
[[team_boards]]
owner = "some-org"
number = 3
'''


def complete_fields(policy):
    """A project with every field board/setup wants, as GitHub would list it."""
    fields = [{"id": "F-title", "name": "Title", "dataType": "TITLE"}]
    for name, kind, options in setup.required_fields(policy):
        f = {"id": "F-" + name, "name": name, "dataType": kind}
        if options is not None:
            f["options"] = [{"id": "O-" + n, "name": n} for n, _, _ in options]
        fields.append(f)
    return fields


def complete_views():
    return [{"id": "V-" + n, "name": n, "layout": l, "filter": f} for n, l, f, _ in setup.VIEWS]


class FakeGitHub:
    """Answers board/setup's queries from `self.project`; records every mutation."""

    def __init__(self, project=None, views_api=True):
        self.project = project
        self.views_api = views_api
        self.mutations = []

    def __call__(self, query, **v):
        q = " ".join(query.split())
        if q.startswith("mutation"):
            self.mutations.append((q, copy.deepcopy(v)))
            return self.mutate(q, v)
        if "__type" in q:
            return {"__type": {"name": "CreateProjectV2ViewInput"} if self.views_api else None}
        if "projectV2(number" in q:
            p = self.project
            if not p or p["number"] != v["number"]:
                raise setup.SetupError("Could not resolve to a ProjectV2")
            return {"user": {"projectV2": dict(
                p, fields={"nodes": copy.deepcopy(p["fields"])},
                views={"nodes": copy.deepcopy(p["views"])})}}
        if "user(login" in q:
            return {"user": {"id": "U-octo"}}
        raise AssertionError("unexpected query: " + q)

    def mutate(self, q, v):
        if "createProjectV2(" in q:
            self.project = {"id": "P-new", "title": v["t"], "number": 9,
                            "url": "https://github.com/users/octo/projects/9",
                            "public": False, "viewerCanUpdate": True, "views": [],
                            "fields": [{"id": "F-title", "name": "Title", "dataType": "TITLE"},
                                       {"id": "F-Status", "name": "Status",
                                        "dataType": "SINGLE_SELECT", "options": [
                                            {"id": "a", "name": "Todo"},
                                            {"id": "b", "name": "In Progress"},
                                            {"id": "c", "name": "Done"}]}]}
            return {"createProjectV2": {"projectV2": dict(self.project)}}
        if "createProjectV2Field" in q:
            i = v["input"]
            f = {"id": "F-" + i["name"], "name": i["name"], "dataType": i["dataType"]}
            if "singleSelectOptions" in i:
                f["options"] = [{"id": "O-" + o["name"], "name": o["name"]}
                                for o in i["singleSelectOptions"]]
            self.project["fields"].append(f)
            return {"createProjectV2Field": {"projectV2Field": f}}
        if "updateProjectV2Field" in q:
            f = next(f for f in self.project["fields"] if f["id"] == v["f"])
            f["options"] = [{"id": "O-" + o["name"], "name": o["name"]} for o in v["o"]]
            return {"updateProjectV2Field": {"projectV2Field": {"options": f["options"]}}}
        if "createProjectV2View" in q:
            view = {"id": "V-" + v["n"], "name": v["n"], "layout": v["l"], "filter": ""}
            self.project["views"].append(view)
            return {"createProjectV2View": {"projectV2View": view}}
        if "updateProjectV2View" in q:
            view = next(x for x in self.project["views"] if x["id"] == v["v"])
            view["filter"] = v["f"]
            return {"updateProjectV2View": {"projectV2View": view}}
        raise AssertionError("unexpected mutation: " + q)

    def named(self, word):
        return [v for q, v in self.mutations if word in q]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.real_gql = setup.gql
        self.lines = []

    def tearDown(self):
        setup.gql = self.real_gql
        self.tmp.cleanup()

    def write(self, text):
        path = os.path.join(self.tmp.name, "board.toml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def run_setup(self, fake, dry_run=False):
        setup.gql = fake
        cfg = config.load(self.tmp.name)
        args = argparse.Namespace(dry_run=dry_run, title="Dashboard",
                                  sprint_start=date(2027, 1, 3))
        return setup.Setup(cfg, args, out=self.lines.append).run()

    def existing(self, **changes):
        policy = config.policy(cfg=config.load(self.tmp.name))
        p = {"id": "P-7", "title": "Board", "number": 7, "viewerCanUpdate": True,
             "url": "https://github.com/users/octo/projects/7",
             "fields": complete_fields(policy), "views": complete_views()}
        p.update(changes)
        return p

    def text(self):
        return "\n".join(self.lines)


class NewProject(Base):
    def test_creates_everything(self):
        path = self.write(TOML % 0)
        fake = FakeGitHub()
        self.assertEqual(self.run_setup(fake), 0, self.text())
        policy = config.policy(cfg=config.load(self.tmp.name))

        created = {v["input"]["name"]: v["input"] for v in fake.named("createProjectV2Field")}
        want = [n for n, _, _ in setup.required_fields(policy) if n != "Status"]
        self.assertEqual(list(created), want)
        self.assertEqual([o["name"] for o in created["Scope"]["singleSelectOptions"]],
                         policy["scopes"])
        self.assertEqual([o["name"] for o in created["Difficulty"]["singleSelectOptions"]],
                         policy["difficulties"])
        self.assertEqual([o["name"] for o in created["Agent"]["singleSelectOptions"]],
                         ["Plan", "Implement", "Assess"])
        for o in created["Priority"]["singleSelectOptions"]:
            self.assertEqual(set(o), {"name", "color", "description"})
        self.assertEqual(created["Carried"]["dataType"], "NUMBER")
        self.assertEqual(created["Target date"]["dataType"], "DATE")

        sprint = created["Sprint"]["iterationConfiguration"]
        self.assertEqual(sprint["startDate"], "2027-01-03")
        self.assertEqual(sprint["duration"], 7)
        self.assertEqual(sprint["iterations"][0],
                         {"title": "Sprint 1", "startDate": "2027-01-03", "duration": 7})
        self.assertEqual(sprint["iterations"][1]["startDate"], "2027-01-10")

        status = fake.named("updateProjectV2Field")
        self.assertEqual(len(status), 1)
        self.assertEqual([o["name"] for o in status[0]["o"]],
                         ["Backlog", "Ready", "In progress", "Blocked", "In review", "Done"])

        self.assertEqual([v["n"] for v in fake.named("createProjectV2View")],
                         [n for n, _, _, _ in setup.VIEWS])
        self.assertIn("agent:Plan,Implement -status:Done,Blocked",
                      [v["f"] for v in fake.named("updateProjectV2View")])

        with open(path, encoding="utf-8") as f:
            self.assertIn("number = 9\n", f.read())
        self.assertEqual(config.load(self.tmp.name)["board"]["number"], 9)
        self.assertIn("https://github.com/users/octo/projects/9", self.text())

        # Run again on what it made: nothing to do.
        self.lines.clear()
        before = len(fake.mutations)
        self.assertEqual(self.run_setup(fake), 0, self.text())
        self.assertEqual(len(fake.mutations), before)
        self.assertIn("Nothing to do", self.text())

    def test_dry_run_mutates_nothing(self):
        path = self.write(TOML % 0)
        fake = FakeGitHub()
        self.assertEqual(self.run_setup(fake, dry_run=True), 0)
        self.assertEqual(fake.mutations, [])
        self.assertIn("would create private project 'Dashboard'", self.text())
        self.assertIn("would create field Sprint", self.text())
        self.assertIn("would set Status options: Backlog", self.text())
        self.assertIn("would create view Agent queue", self.text())
        with open(path, encoding="utf-8") as f:
            self.assertIn("number = 0", f.read())

    def test_no_number_line_prints_it(self):
        self.write('version = 1\n[owner]\nlogin = "octo"\n')
        fake = FakeGitHub()
        self.assertEqual(self.run_setup(fake), 1)
        self.assertIn("Add this under [board]", self.text())
        self.assertIn("number = 9", self.text())
        self.assertEqual(config.load(self.tmp.name)["board"]["number"], 0)


class ExistingProject(Base):
    def test_complete_needs_nothing(self):
        self.write(TOML % 7)
        fake = FakeGitHub(self.existing())
        self.assertEqual(self.run_setup(fake), 0, self.text())
        self.assertEqual(fake.mutations, [])
        self.assertIn("Nothing to do", self.text())

    def test_missing_field_created(self):
        self.write(TOML % 7)
        p = self.existing()
        p["fields"] = [f for f in p["fields"] if f["name"] != "Carried"]
        fake = FakeGitHub(p)
        self.assertEqual(self.run_setup(fake), 0, self.text())
        self.assertEqual(len(fake.mutations), 1)
        made = fake.named("createProjectV2Field")[0]["input"]
        self.assertEqual((made["projectId"], made["name"], made["dataType"]),
                         ("P-7", "Carried", "NUMBER"))

    def test_option_mismatch_reported_not_changed(self):
        self.write(TOML % 7)
        p = self.existing()
        for f in p["fields"]:
            if f["name"] == "Status":
                f["options"] = [{"id": "a", "name": "Todo"}, {"id": "b", "name": "In Progress"},
                                {"id": "c", "name": "Done"}]
            if f["name"] == "Priority":
                f["options"].append({"id": "x", "name": "Someday"})
        fake = FakeGitHub(p)
        self.assertEqual(self.run_setup(fake), 1)
        self.assertEqual(fake.mutations, [])
        out = self.text()
        self.assertIn("Status lacks option(s): Backlog, Ready, In progress, Blocked, In review", out)
        self.assertIn("Status has option(s) board/setup doesn't use: Todo, In Progress", out)
        self.assertIn("Priority has option(s) board/setup doesn't use: Someday", out)

    def test_wrong_type_reported(self):
        self.write(TOML % 7)
        p = self.existing()
        for f in p["fields"]:
            if f["name"] == "Sprint":
                f["dataType"] = "TEXT"
        fake = FakeGitHub(p)
        self.assertEqual(self.run_setup(fake), 1)
        self.assertEqual(fake.mutations, [])
        self.assertIn("Field Sprint is TEXT", self.text())

    def test_dry_run_mutates_nothing(self):
        self.write(TOML % 7)
        p = self.existing(views=[])
        p["fields"] = [f for f in p["fields"] if f["name"] not in ("Agent", "Sprint")]
        fake = FakeGitHub(p)
        self.assertEqual(self.run_setup(fake, dry_run=True), 0)
        self.assertEqual(fake.mutations, [])
        self.assertIn("would create field Agent", self.text())
        self.assertIn("would create view Roadmap", self.text())

    def test_views_by_hand_without_api(self):
        self.write(TOML % 7)
        p = self.existing()
        p["views"] = [v for v in p["views"] if v["name"] != "Waiting on me"]
        fake = FakeGitHub(p, views_api=False)
        self.assertEqual(self.run_setup(fake), 1)
        self.assertEqual(fake.mutations, [])
        self.assertIn("Waiting on me (table): agent:Assess -status:Done", self.text())

    def test_read_only_project_refused(self):
        self.write(TOML % 7)
        fake = FakeGitHub(self.existing(viewerCanUpdate=False))
        with self.assertRaises(setup.SetupError):
            self.run_setup(fake)
        self.assertEqual(fake.mutations, [])


class WriteNumber(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "board.toml")

    def tearDown(self):
        self.tmp.cleanup()

    def write_and_read(self, text, number=12):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)
        done = setup.write_number(self.path, number)
        with open(self.path, encoding="utf-8") as f:
            return done, f.read()

    def test_keeps_comment_and_other_tables(self):
        done, text = self.write_and_read(TOML % 0)
        self.assertTrue(done)
        self.assertIn('owner_type = "user"     # or "organization"\nnumber = 12\n', text)

    def test_only_the_board_table(self):
        before = "[[team_boards]]\nnumber = 0\n[board]\nowner = \"\"\nnumber = 0\n[paths]\nnumber = 0\n"
        done, text = self.write_and_read(before)
        self.assertTrue(done)
        self.assertEqual(text, before.replace("owner = \"\"\nnumber = 0", "owner = \"\"\nnumber = 12"))

    def test_trailing_comment(self):
        done, text = self.write_and_read("[board]\nnumber = 0   # set by setup\n")
        self.assertTrue(done)
        self.assertEqual(text, "[board]\nnumber = 12   # set by setup\n")

    def test_example_template(self):
        with open(os.path.join(config.ROOT, "examples", "user", "board.toml"), encoding="utf-8") as f:
            done, text = self.write_and_read(f.read())
        self.assertTrue(done)
        self.assertEqual(config.load(self.tmp.name)["board"]["number"], 12)

    def test_not_found(self):
        for text in ("[owner]\nlogin = \"octo\"\n", "[board]\nnumber = 3\n",
                     "[[team_boards]]\nnumber = 0\n"):
            done, after = self.write_and_read(text)
            self.assertFalse(done, text)
            self.assertEqual(after, text)
        self.assertFalse(setup.write_number(os.path.join(self.tmp.name, "nope.toml"), 1))


class Gql(unittest.TestCase):
    def test_missing_scope_says_how_to_fix(self):
        reply = ('{"errors":[{"type":"INSUFFICIENT_SCOPES","message":"Your token has not been '
                 'granted the required scopes to execute this query. The \'projectV2\' field '
                 'requires one of the following scopes: [\'read:project\']"}]}')
        real = setup.subprocess.run
        setup.subprocess.run = lambda *a, **k: argparse.Namespace(
            returncode=1, stdout=reply, stderr="gh: Your token has not been granted")
        try:
            with self.assertRaisesRegex(setup.SetupError, "gh auth refresh -s project"):
                setup.gql("{ viewer { login } }")
        finally:
            setup.subprocess.run = real


if __name__ == "__main__":
    unittest.main()
