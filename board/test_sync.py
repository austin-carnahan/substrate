#!/usr/bin/env python3
"""Offline tests for board/sync, on fake board data. No network, no gh.

    python3 -I board/test_sync.py
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import unittest
from datetime import date

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sync")
_loader = importlib.machinery.SourceFileLoader("sync", PATH)
_spec = importlib.util.spec_from_loader("sync", _loader)
sync = importlib.util.module_from_spec(_spec)
_loader.exec_module(sync)


def it(id, n, start):
    return {"id": id, "title": "Sprint %d" % n, "startDate": start, "duration": 7}


def dashboard_config():
    """The real dashboard's Sprint field as GitHub created it (2026-12-11)."""
    return {"duration": 7, "completedIterations": [], "iterations": [
        it("s0", 0, "2026-12-06"), it("s1", 1, "2026-12-13"),
        it("s2", 2, "2026-12-20"), it("s3", 3, "2026-12-27")]}


def later_config():
    """The same field two weeks on: GitHub lists ended sprints separately."""
    return {"duration": 7,
            "completedIterations": [it("s1", 1, "2026-12-13"), it("s0", 0, "2026-12-06")],
            "iterations": [it("s2", 2, "2026-12-20"), it("s3", 3, "2026-12-27"),
                           it("s4", 4, "2027-01-03"), it("s5", 5, "2027-01-10")]}


class Iterations(unittest.TestCase):
    def test_current_and_ended(self):
        config = dashboard_config()
        self.assertEqual(sync.current_iteration(config, date(2026, 12, 11))["id"], "s0")
        self.assertEqual(sync.ended_ids(config, date(2026, 12, 11)), set())
        # Sprint 0 is Sunday 6 Dec to Saturday 12 Dec.
        self.assertEqual(sync.current_iteration(config, date(2026, 12, 12))["id"], "s0")
        self.assertEqual(sync.current_iteration(config, date(2026, 12, 13))["id"], "s1")
        self.assertEqual(sync.ended_ids(config, date(2026, 12, 13)), {"s0"})

    def test_completed_list_counts(self):
        config = later_config()
        self.assertEqual(sync.current_iteration(config, date(2026, 12, 21))["id"], "s2")
        self.assertEqual(sync.ended_ids(config, date(2026, 12, 21)), {"s0", "s1"})

    def test_sprint_list(self):
        got = sync.sprint_list(later_config(), date(2026, 12, 22))
        self.assertEqual(got["current"], "Sprint 2")
        self.assertEqual([s["title"] for s in got["sprints"]],
                         ["Sprint %d" % n for n in range(6)])
        self.assertEqual([s["title"] for s in got["sprints"] if s["ended"]],
                         ["Sprint 0", "Sprint 1"])
        self.assertEqual([s["id"] for s in got["sprints"] if s["current"]], ["s2"])
        self.assertIsNone(sync.sprint_list(dashboard_config(), date(2027, 3, 1))["current"])

    def test_no_current(self):
        self.assertIsNone(sync.current_iteration(dashboard_config(), date(2027, 2, 1)))


class SprintsToAdd(unittest.TestCase):
    def test_today(self):
        # Sprint 0 is current; 1-3 follow, so one more is needed.
        new = sync.sprints_to_add(dashboard_config(), date(2026, 12, 11))
        self.assertEqual(new, [{"title": "Sprint 4", "startDate": "2027-01-03", "duration": 7}])

    def test_next_week(self):
        new = sync.sprints_to_add(dashboard_config(), date(2026, 12, 13))
        self.assertEqual([n["title"] for n in new], ["Sprint 4", "Sprint 5"])
        self.assertEqual([n["startDate"] for n in new], ["2027-01-03", "2027-01-10"])

    def test_enough_already(self):
        # On 20 Dec Sprint 2 is current and 3-5 follow: one short.
        self.assertEqual(len(sync.sprints_to_add(later_config(), date(2026, 12, 20))), 1)
        config = later_config()
        config["iterations"].append(it("s6", 6, "2027-01-17"))
        self.assertEqual(sync.sprints_to_add(config, date(2026, 12, 20)), [])

    def test_calendar_ran_out(self):
        # Last sprint (3) ended 2 Jan; on Mon 1 Feb the sprint covering today
        # starts Sun 31 Jan, four weeks later, so it's Sprint 8.
        new = sync.sprints_to_add(dashboard_config(), date(2027, 2, 1))
        self.assertEqual(new[0], {"title": "Sprint 8", "startDate": "2027-01-31", "duration": 7})
        self.assertEqual(len(new), 5)
        config = dict(dashboard_config())
        config["iterations"] = config["iterations"] + [dict(n, id="x%d" % i) for i, n in enumerate(new)]
        self.assertEqual(sync.current_iteration(config, date(2027, 2, 1))["title"], "Sprint 8")
        self.assertEqual(sync.sprints_to_add(config, date(2027, 2, 1)), [])

    def test_payload_keeps_every_id(self):
        config = later_config()
        new = sync.sprints_to_add(config, date(2026, 12, 27))
        payload = sync.iteration_config(config, new)
        sent = payload["iterations"]
        self.assertEqual([s.get("id") for s in sent], ["s0", "s1", "s2", "s3", "s4", "s5", None, None])
        self.assertEqual(sent[-2], {"title": "Sprint 6", "startDate": "2027-01-17", "duration": 7})
        self.assertEqual(payload["startDate"], "2026-12-06")
        self.assertEqual(payload["duration"], 7)


class ScheduleSprints(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.gql, self.dry = sync.gql, sync.DRY
        sync.DRY = False

    def tearDown(self):
        sync.gql, sync.DRY = self.gql, self.dry

    def project(self):
        return {"title": "Test", "sprint": {"id": "F", "config": dashboard_config()}}

    def fake_gql(self, returned):
        def gql(query, **variables):
            self.calls.append(variables)
            return {"updateProjectV2Field": {"projectV2Field": {"configuration": returned}}}
        sync.gql = gql

    def run_quietly(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return sync.schedule_sprints(*args)

    def test_sends_every_id(self):
        returned = dashboard_config()
        returned["iterations"].append(it("s4", 4, "2027-01-03"))
        self.fake_gql(returned)
        self.assertEqual(self.run_quietly(self.project(), date(2026, 12, 11)), returned)
        sent = self.calls[0]["c"]["iterations"]
        self.assertEqual([s.get("id") for s in sent], ["s0", "s1", "s2", "s3", None])

    def test_nothing_to_add_no_call(self):
        project = self.project()
        project["sprint"]["config"]["iterations"].append(it("s4", 4, "2027-01-03"))
        self.fake_gql(None)
        self.run_quietly(project, date(2026, 12, 11))
        self.assertEqual(self.calls, [])

    def test_dry_run_no_call(self):
        sync.DRY = True
        self.fake_gql(None)
        config = self.run_quietly(self.project(), date(2026, 12, 11))
        self.assertEqual(self.calls, [])
        self.assertEqual(config["iterations"][-1]["title"], "Sprint 4")

    def test_lost_id_stops(self):
        returned = dashboard_config()
        returned["iterations"] = [it("s0", 0, "2026-12-06"), it("new", 4, "2027-01-03")]
        self.fake_gql(returned)
        with self.assertRaises(SystemExit):
            self.run_quietly(self.project(), date(2026, 12, 11))


def issue(n, state="OPEN", sprint=None, carried=None):
    return {"number": n, "state": state, "repository": {"nameWithOwner": "o/r"},
            "_mine": {"id": "item%d" % n,
                      "sprint": sprint and {"iterationId": sprint, "title": sprint},
                      "carried": None if carried is None else {"number": carried}}}


class Rollover(unittest.TestCase):
    today = date(2026, 12, 21)  # Sprint 2 current; 0 and 1 ended

    def test_picks_open_items_in_ended_sprints(self):
        issues = [issue(1, sprint="s0"), issue(2, sprint="s1"), issue(3, "CLOSED", sprint="s1"),
                  issue(4, sprint="s2"), issue(5, sprint="s3"), issue(6)]
        moves = sync.rollovers(issues, later_config(), self.today)
        self.assertEqual([i["number"] for i, _ in moves], [1, 2])

    def test_carried_counts_up(self):
        issues = [issue(1, sprint="s1"), issue(2, sprint="s1", carried=2)]
        moves = sync.rollovers(issues, later_config(), self.today)
        self.assertEqual([c for _, c in moves], [1, 3])

    def run_roll_over(self, project, issues):
        writes = []
        set_value, dry = sync.set_value, sync.DRY
        sync.set_value = lambda p, item, field, value: writes.append((item, field, value))
        sync.DRY = False
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                sync.roll_over(project, issues, self.today)
        finally:
            sync.set_value, sync.DRY = set_value, dry
        return writes, out.getvalue()

    def project(self, carried=True):
        project = {"title": "Test", "sprint": {"id": "F", "config": later_config()}}
        if carried:
            project["carried_field"] = "C"
        return project

    def test_sets_sprint_and_carried(self):
        writes, _ = self.run_roll_over(self.project(), [issue(1, sprint="s1", carried=1)])
        self.assertEqual(writes, [("item1", "F", {"iterationId": "s2"}),
                                  ("item1", "C", {"number": 2})])

    def test_without_carried_field(self):
        writes, out = self.run_roll_over(self.project(carried=False), [issue(1, sprint="s1")])
        self.assertEqual(writes, [("item1", "F", {"iterationId": "s2"})])
        self.assertIn("No Carried number field", out)

    def test_nothing_to_roll(self):
        writes, out = self.run_roll_over(self.project(), [issue(1, sprint="s2")])
        self.assertEqual((writes, out), ([], ""))


class MatchStatus(unittest.TestCase):
    """Status follows only the team boards: a hand-set Blocked stays."""
    team = {"id": "T", "title": "Team"}

    def run_match(self, status, theirs=None):
        writes = []
        set_status = sync.set_status
        sync.set_status = lambda p, item, name, why: writes.append((p["title"], item, name))
        nodes = [{"id": "t1", "project": {"id": "T"}, "status": theirs}] if theirs else []
        item = {"_mine": {"id": "item1", "status": status}, "projectItems": {"nodes": nodes}}
        try:
            sync.match_status({"title": "Dash"}, [self.team], item, "o/r#1")
        finally:
            sync.set_status = set_status
        return writes

    def test_blocked_left_alone(self):
        blocked = {"name": "Blocked", "updatedAt": "2026-12-11T00:00:00Z"}
        self.assertEqual(self.run_match(blocked), [])
        team = {"name": "In Progress", "updatedAt": "2026-12-12T00:00:00Z"}
        self.assertEqual(self.run_match(blocked, team), [])

    def test_blocked_mirrors_as_in_progress(self):
        blocked = {"name": "Blocked", "updatedAt": "2026-12-12T00:00:00Z"}
        team = {"name": "Todo", "updatedAt": "2026-12-11T00:00:00Z"}
        self.assertEqual(self.run_match(blocked, team), [("Team", "t1", "In Progress")])

    def test_new_item_backlog(self):
        self.assertEqual(self.run_match(None), [("Dash", "item1", "Backlog")])


class BotIssues(unittest.TestCase):
    """Other bots' issues stay off the board; the owner's own bot's don't."""

    def test_foreign_bot(self):
        bot = lambda login: {"__typename": "Bot", "login": login}
        self.assertFalse(sync.foreign_bot({"__typename": "User", "login": "octo"}, "octo-bots"))
        self.assertFalse(sync.foreign_bot(None, "octo-bots"))  # a deleted account
        self.assertTrue(sync.foreign_bot(bot("renovate"), "octo-bots"))
        self.assertTrue(sync.foreign_bot(bot("renovate"), ""))  # no bot of your own
        for login in ("octo-bots", "Octo-Bots", "octo-bots[bot]", "app/octo-bots"):
            self.assertFalse(sync.foreign_bot(bot(login), "octo-bots"), login)


class Arguments(unittest.TestCase):
    """A mistyped flag must never fall through to a live run."""

    def run_script(self, name, *args):
        import subprocess
        import sys
        env = dict(os.environ, PATH="/nonexistent",  # no gh: nothing can reach GitHub
                   SUBSTRATE_USER=os.path.join(os.path.dirname(os.path.dirname(PATH)),
                                               "examples", "user"))
        return subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(PATH), name),
                               *args], capture_output=True, text=True, env=env)

    def test_parse_args(self):
        self.assertEqual(sync.parse_args([]), (False, None))
        self.assertEqual(sync.parse_args(["--dry-run"]), (True, None))
        self.assertEqual(sync.parse_args(["--repo", "o/r"]), (False, "o/r"))
        self.assertEqual(sync.parse_args(["--repo", "o/r", "--dry-run"]), (True, "o/r"))
        for bad in (["--repo"], ["--repo", "--dry-run"], ["--dry-run", "--dry-run"],
                    ["--repo", "a/b", "--repo", "c/d"], ["o/r"]):
            self.assertIsNone(sync.parse_args(bad), bad)

    def test_repo_names_ignore_case(self):
        """A [repos] key spelled differently from GitHub's name is the same repo."""
        self.assertEqual(sync.find_repo(["Octo/Game", "octo/lib"], "octo/game"), "Octo/Game")
        self.assertIsNone(sync.find_repo(["Octo/Game"], "octo/other"))
        item = {"repository": {"nameWithOwner": "octo/game"}}
        self.assertTrue(sync.in_repo(item, "Octo/Game"))
        self.assertFalse(sync.in_repo(item, "octo/lib"))

    def test_only_a_repo_on_the_board(self):
        out = self.run_script("sync", "--dry-run", "--repo", "octo/elsewhere")
        self.assertEqual(out.returncode, 1)
        self.assertIn("[repos]", out.stderr)

    def test_sync_rejects_unknown_arguments(self):
        for args in (["--dryrun"], ["-n"], ["--dry-run", "extra"], ["--repo"],
                     ["--sprints", "--dry-run"], ["--sprints", "extra"]):
            out = self.run_script("sync", *args)
            self.assertNotEqual(out.returncode, 0, args)
            self.assertIn("usage", out.stderr)
        out = self.run_script("sync", "--help")
        self.assertEqual(out.returncode, 0)
        self.assertIn("--dry-run", out.stdout)

    def test_sync_without_a_board_says_what_to_do(self):
        out = self.run_script("sync", "--dry-run")
        self.assertEqual(out.returncode, 1)
        self.assertIn("board/setup", out.stderr)

    def test_leftovers_errors_are_not_low_disk(self):
        self.assertEqual(self.run_script("leftovers", "--bogus").returncode, 2)
        self.assertEqual(self.run_script("leftovers", "--help").returncode, 0)
        self.assertIn(self.run_script("leftovers", "--disk").returncode, (0, 1))


if __name__ == "__main__":
    unittest.main()
