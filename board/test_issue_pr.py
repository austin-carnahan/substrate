#!/usr/bin/env python3
"""Offline tests for board/issue-pr, on fake PR data. No network, no gh.

    python3 -I board/test_issue_pr.py
"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import unittest

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "issue-pr")
_loader = importlib.machinery.SourceFileLoader("issue_pr", PATH)
_spec = importlib.util.spec_from_loader("issue_pr", _loader)
issue_pr = importlib.util.module_from_spec(_spec)
_loader.exec_module(issue_pr)


def pr(number, login, kind="User", fork=False, state="OPEN", repo="octo/game"):
    return {"number": number, "url": "https://example.test/pr/%d" % number, "state": state,
            "isCrossRepository": fork, "headRefName": "branch-%d" % number,
            "headRefOid": "sha%d" % number, "repository": {"nameWithOwner": repo},
            "author": None if login is None else {"__typename": kind, "login": login}}


def choose(*prs):
    return issue_pr.choose(list(prs), "octo", "octo-bots", "Octo/Game")


class Choose(unittest.TestCase):
    def test_the_owners_and_the_bots(self):
        for author in (pr(5, "octo"), pr(5, "Octo"), pr(5, "octo-bots", "Bot"),
                       pr(5, "app/octo-bots", "Bot"), pr(5, "octo-bots[bot]", "Bot")):
            got = choose(author)
            self.assertEqual(got["adopt"]["number"], 5, author)
            self.assertEqual(got["adopt"]["branch"], "branch-5")
            self.assertEqual(got["adopt"]["head"], "sha5")
            self.assertEqual(got["skipped"], [])

    def test_a_strangers_pr_is_never_adopted(self):
        got = choose(pr(7, "mallory"))
        self.assertIsNone(got["adopt"])
        self.assertIn("opened by mallory", got["skipped"][0]["why"])

    def test_a_fork_is_never_adopted_even_the_owners(self):
        got = choose(pr(7, "octo", fork=True))
        self.assertIsNone(got["adopt"])
        self.assertIn("fork", got["skipped"][0]["why"])

    def test_a_pr_in_another_repo_is_never_adopted_even_the_owners(self):
        got = choose(pr(7, "octo", repo="octo/elsewhere"))
        self.assertIsNone(got["adopt"])
        self.assertIn("another repo (octo/elsewhere)", got["skipped"][0]["why"])

    def test_names_alone_dont_make_it_yours(self):
        # A person who took the bot's name, a bot that took the owner's, another bot.
        for other in (pr(7, "octo-bots"), pr(7, "octo", "Bot"), pr(7, "renovate", "Bot"),
                      pr(7, None)):
            got = choose(other)
            self.assertIsNone(got["adopt"], other)
            self.assertEqual(len(got["skipped"]), 1)

    def test_the_older_of_two_and_closed_ones_ignored(self):
        got = choose(pr(9, "octo"), pr(4, "octo-bots", "Bot"), pr(2, "octo", state="MERGED"),
                     pr(6, "mallory"))
        self.assertEqual(got["adopt"]["number"], 4)
        self.assertEqual([s["number"] for s in got["skipped"]], [6, 9])
        self.assertIn("second PR", got["skipped"][1]["why"])

    def test_without_a_bot(self):
        got = issue_pr.choose([pr(3, "octo"), pr(4, "octo-bots", "Bot")], "octo", "", "octo/game")
        self.assertEqual(got["adopt"]["number"], 3)
        self.assertEqual([s["number"] for s in got["skipped"]], [4])

    def test_none(self):
        self.assertEqual(choose(), {"adopt": None, "skipped": []})


class CommandLine(unittest.TestCase):
    def test_arguments(self):
        env = dict(os.environ, PATH="/nonexistent")  # no gh: nothing can reach GitHub
        for args in ([], ["octo/game"], ["octo/game", "twelve"], ["game", "12"], ["a/b", "1", "2"]):
            out = subprocess.run([sys.executable, "-I", PATH, *args], capture_output=True,
                                 text=True, env=env)
            self.assertEqual(out.returncode, 2, args)
        out = subprocess.run([sys.executable, "-I", PATH, "--help"], capture_output=True,
                             text=True, env=env)
        self.assertEqual(out.returncode, 0)
        self.assertIn("fork", out.stdout)


if __name__ == "__main__":
    unittest.main()
