#!/usr/bin/env python3
"""Offline tests for ./test, the runner, on a throwaway copy of it with
stand-in test files.

    python3 -I test_runner.py

The runner once could not fail: a failing test file still ended "All tests
passed." with exit status 0.
"""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
PASSES = "print('OK')\n"
FAILS = ("import sys\n"
         "print('AssertionError: the reason it failed')\n"
         "print('more')\nprint('lines')\nprint('FAILED (failures=1)')\n"
         "sys.exit(1)\n")
SCRIPT = "#!/usr/bin/env bash\ntrue\n"


class Runner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.makedirs(os.path.join(self.dir, "board"))
        shutil.copy(os.path.join(ROOT, "test"), self.dir)
        # The scripts the runner syntax-checks, and one passing test file in
        # each place it looks.
        for name in ("install", "check-private", "board/as-bot", "board/app-token"):
            self.write(name, SCRIPT)
        self.write("board/test_one.py", PASSES)
        self.write("test_install.py", PASSES)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
            f.write(text)

    def run_tests(self):
        return subprocess.run(["bash", os.path.join(self.dir, "test")],
                              capture_output=True, text=True)

    def test_passing_files_pass(self):
        r = self.run_tests()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.splitlines()[-1], "All tests passed.")

    def test_a_failing_file_fails_the_run(self):
        # It sorts before the passing files, so they run after it: a later
        # pass must not hide it.
        self.write("board/test_bad.py", FAILS)
        r = self.run_tests()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("All tests passed.", r.stdout)
        self.assertEqual(r.stdout.splitlines()[-1], "FAILED")

    def test_a_failing_file_shows_all_its_output(self):
        self.write("test_bad.py", FAILS)
        r = self.run_tests()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("the reason it failed", r.stdout)

    def test_a_script_that_does_not_parse_fails_the_run(self):
        self.write("install", "#!/usr/bin/env bash\nif then\n")
        r = self.run_tests()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("All tests passed.", r.stdout)


if __name__ == "__main__":
    unittest.main()
