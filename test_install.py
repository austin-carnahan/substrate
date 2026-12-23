#!/usr/bin/env python3
"""Offline tests for ./install, in a throwaway clone and a throwaway home.

    python3 -I test_install.py

Nothing outside the temporary folder is read or changed: your own user/
folder and your home are never touched.
"""
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))


class Install(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = os.path.realpath(self.tmp.name)
        self.home = os.path.join(base, "home")
        self.clone = os.path.join(base, "src", "substrate")
        os.makedirs(self.home)
        def skip(folder, names):
            private = {"user", "dist", ".git"} if folder == ROOT else set()
            return [n for n in names if n in private or n in ("__pycache__", ".DS_Store")]
        shutil.copytree(ROOT, self.clone, symlinks=True, ignore=skip)

    def tearDown(self):
        self.tmp.cleanup()

    def install(self, *args):
        env = {"HOME": self.home, "PATH": os.environ["PATH"]}
        return subprocess.run([os.path.join(self.clone, "install"), *args],
                              capture_output=True, text=True, env=env)

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def test_fresh_install(self):
        out = self.install()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        # Your folder, from the template.
        for name in ("USER.md", "board.toml", "skills.txt"):
            self.assertTrue(os.path.isfile(os.path.join(self.clone, "user", name)), name)
        # The stable path, and everything else through it.
        self.assertEqual(os.path.realpath(self.path(".substrate")), self.clone)
        with open(self.path(".claude", "CLAUDE.md"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertIn("@%s/AGENTS.md" % self.path(".substrate"), lines)
        self.assertIn("@%s/user/USER.md" % self.path(".substrate"), lines)
        self.assertEqual(os.readlink(self.path(".codex", "AGENTS.md")),
                         self.path(".substrate", "AGENTS.md"))
        for tool in (".claude", ".agents"):
            for name in ("dispatch", "sprint", "board"):
                skill = self.path(tool, "skills", name)
                self.assertEqual(os.readlink(skill), self.path(".substrate", "skills", name))
                self.assertTrue(os.path.isfile(os.path.join(skill, "SKILL.md")))
        for role in ("planner", "reviewer", "coder", "checker", "manager"):
            self.assertTrue(os.path.isfile(self.path(".claude", "agents", "substrate-%s.md" % role)))

    def test_twice_changes_nothing(self):
        self.install()
        with open(self.path(".claude", "CLAUDE.md"), encoding="utf-8") as f:
            before = f.read()
        out = self.install()
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertNotIn("link ", out.stdout)
        self.assertNotIn("append", out.stdout)
        with open(self.path(".claude", "CLAUDE.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), before)

    def test_dry_run_and_check_change_nothing(self):
        for flag in ("--dry-run", "--check"):
            out = self.install(flag)
            self.assertFalse(os.path.exists(os.path.join(self.clone, "user")), flag)
            self.assertEqual(os.listdir(self.home), [], flag)
        self.assertEqual(out.returncode, 1)  # --check: nothing is installed yet
        self.assertIn("MISSING", out.stdout)

    def test_your_folder_is_never_overwritten(self):
        self.install()
        mine = os.path.join(self.clone, "user", "USER.md")
        with open(mine, "w", encoding="utf-8") as f:
            f.write("# Me\n")
        self.install()
        with open(mine, encoding="utf-8") as f:
            self.assertEqual(f.read(), "# Me\n")

    def test_own_skills_and_listed_skills(self):
        self.install()
        own = os.path.join(self.clone, "user", "skills", "mine")
        elsewhere = os.path.join(self.home, "other-repo", "skills", "theirs")
        for folder in (own, elsewhere):
            os.makedirs(folder)
            with open(os.path.join(folder, "SKILL.md"), "w", encoding="utf-8") as f:
                f.write("---\nname: x\ndescription: x\n---\n")
        with open(os.path.join(self.clone, "user", "skills.txt"), "a", encoding="utf-8") as f:
            f.write("~/other-repo/skills/theirs   # a comment\n~/nowhere/skill\nrelative/skill\n")
        out = self.install()
        self.assertEqual(os.readlink(self.path(".claude", "skills", "mine")),
                         self.path(".substrate", "user", "skills", "mine"))
        self.assertEqual(os.readlink(self.path(".agents", "skills", "theirs")), elsewhere)
        self.assertIn("MISSING  %s/nowhere/skill/SKILL.md" % self.home, out.stdout)
        self.assertIn("SKIP     user/skills.txt: relative/skill", out.stdout)
        self.assertEqual(out.returncode, 1)

    def test_conflicts_are_left_alone(self):
        os.makedirs(self.path(".claude", "skills", "dispatch"))  # someone else's skill
        out = self.install()
        self.assertEqual(out.returncode, 1)
        self.assertIn("CONFLICT %s" % self.path(".claude", "skills", "dispatch"), out.stdout)
        self.assertFalse(os.path.islink(self.path(".claude", "skills", "dispatch")))

    def test_links_from_an_older_layout_are_repointed(self):
        """A link this script made to a path that has since moved, and an
        import of AGENTS.md by the clone's own path."""
        os.makedirs(self.path(".claude", "skills"))
        old = os.path.join(self.clone, "board", "skills", "dispatch")
        os.symlink(old, self.path(".claude", "skills", "dispatch"))
        os.symlink(os.path.join(self.clone, "gone"), self.path(".claude", "skills", "retired"))
        with open(self.path(".claude", "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("# Mine\n@%s/AGENTS.md\n" % self.clone)
        out = self.install()
        self.assertEqual(os.readlink(self.path(".claude", "skills", "dispatch")),
                         self.path(".substrate", "skills", "dispatch"))
        self.assertIn("STALE    %s" % self.path(".claude", "skills", "retired"), out.stdout)
        with open(self.path(".claude", "CLAUDE.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count("AGENTS.md"), 1)  # the old import still counts
        self.assertIn("@%s/user/USER.md" % self.path(".substrate"), text)

    def test_check_reports_index_drift(self):
        self.install()
        user = os.path.join(self.clone, "user")
        with open(os.path.join(user, "notes", "unlisted.md"), "w", encoding="utf-8") as f:
            f.write("# Unlisted\n")
        os.remove(os.path.join(user, "systems", "example-machine.md"))
        out = self.install("--check")
        self.assertEqual(out.returncode, 1)
        self.assertIn("USER.md is still the template", out.stdout)
        self.assertIn("user/notes/unlisted.md has no line in USER.md", out.stdout)
        self.assertIn("USER.md links systems/example-machine.md, which doesn't exist", out.stdout)

    def test_check_passes_once_filled_in(self):
        self.install()
        user = os.path.join(self.clone, "user")
        with open(os.path.join(user, "USER.md"), "a", encoding="utf-8") as f:
            f.write("\nI'm Octo.\n")
        out = self.install("--check")
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("in order", out.stdout)

    def test_your_own_codex_file_is_kept(self):
        os.makedirs(self.path(".codex"))
        with open(self.path(".codex", "AGENTS.md"), "w", encoding="utf-8") as f:
            f.write("# Mine\n")
        out = self.install()
        self.assertIn("Add a line to it", out.stdout)
        with open(self.path(".codex", "AGENTS.md"), "a", encoding="utf-8") as f:
            f.write("Read ~/.substrate/AGENTS.md first.\n")
        out = self.install()
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertFalse(os.path.islink(self.path(".codex", "AGENTS.md")))

    def test_bundle(self):
        self.install()
        out = self.install("--bundle")
        self.assertEqual(out.returncode, 0, out.stdout)
        with open(os.path.join(self.clone, "dist", "substrate-bundle.md"), encoding="utf-8") as f:
            text = f.read()
        for name in ("user/USER.md", "user/systems/example-machine.md", "board/roles.md"):
            self.assertIn("<!-- %s -->" % name, text)


if __name__ == "__main__":
    unittest.main()
