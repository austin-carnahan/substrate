#!/usr/bin/env python3
"""Offline tests for board/lock, in a temporary folder. No network.

    python3 -I board/test_lock.py
"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lock")
_loader = importlib.machinery.SourceFileLoader("lock", PATH)
_spec = importlib.util.spec_from_loader("lock", _loader)
lock = importlib.util.module_from_spec(_spec)
_loader.exec_module(lock)

HOUR = 3600


class Take(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "worktrees", lock.NAME)

    def take(self, now, note="standup octo/game"):
        return lock.take(self.path, note, "laptop", 6, now=now)

    def test_second_run_is_refused(self):
        self.assertEqual(self.take(1000), (0, "lock: taken"))
        code, message = self.take(1000 + 2 * HOUR)
        self.assertEqual(code, 1)
        self.assertIn("held for 2.0 hours by standup octo/game on laptop", message)
        self.assertEqual(lock.read(self.path)["taken"], 1000)  # the holder's, untouched

    def test_stale_lock_is_taken_over(self):
        self.take(1000)
        code, message = self.take(1000 + 7 * HOUR, note="manual")
        self.assertEqual(code, 0)
        self.assertIn("taken over", message)
        self.assertEqual(lock.read(self.path)["note"], "manual")

    def test_lock_without_details_counts_from_the_folder(self):
        os.makedirs(self.path)  # a run died before writing who it was
        now = os.path.getmtime(self.path)
        self.assertEqual(self.take(now + 60)[0], 1)
        self.assertEqual(self.take(now + 7 * HOUR)[0], 0)


class CommandLine(unittest.TestCase):
    def run_cli(self, directory, *args):
        return subprocess.run([sys.executable, "-I", PATH, *args], capture_output=True, text=True,
                              env=dict(os.environ, SUBSTRATE_USER=directory))

    def test_take_release_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write('[paths]\nworktrees = "%s"\n' % os.path.join(tmp, "wt"))
            self.assertEqual(self.run_cli(tmp, "status").returncode, 0)
            self.assertEqual(self.run_cli(tmp, "take", "by", "hand").returncode, 0)
            held = self.run_cli(tmp, "take")
            self.assertEqual(held.returncode, 1)
            self.assertIn("by hand", held.stdout)
            self.assertEqual(self.run_cli(tmp, "status").returncode, 1)
            self.assertEqual(self.run_cli(tmp, "release").returncode, 0)
            self.assertEqual(self.run_cli(tmp, "release").returncode, 0)
            self.assertEqual(self.run_cli(tmp, "take").returncode, 0)

    def test_usage_and_bad_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_cli(tmp).returncode, 2)
            self.assertEqual(self.run_cli(tmp, "grab").returncode, 2)
            self.assertEqual(self.run_cli(tmp, "release", "extra").returncode, 2)
            self.assertEqual(self.run_cli(tmp, "--help").returncode, 0)
            with open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8") as f:
                f.write('[paths]\nworktrees = "%s"\n[policy.preflight]\nlock_stale_hours = 0\n'
                        % os.path.join(tmp, "wt"))
            out = self.run_cli(tmp, "take")
            self.assertEqual(out.returncode, 2)
            self.assertIn("lock_stale_hours", out.stderr)


if __name__ == "__main__":
    unittest.main()
