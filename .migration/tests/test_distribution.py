"""Exercise deployment against a committed distribution and an unrelated Git host."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".migration/scripts"))
import distribution


def git(path, *args):
    return subprocess.check_output(
        ["git", "-C", str(path), "-c", "user.name=Fixture", "-c",
         "user.email=fixture@example.invalid", *args], text=True
    ).strip()


class DistributionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.source = base / "release"
        self.host = base / "existing app"
        for path in (self.source, self.host):
            path.mkdir()
            git(path, "init", "-q")
        for name, content in {
            "VERSION": "1.0.0\n", "AGENTS.md": "Studio director instructions\n",
            "orca.yaml": "{}", ".migration/scripts/migration.py": "# entry point\n",
            ".migration/skills/sample/SKILL.md": "---\nname: sample\ndescription: Example.\n---\n",
        }.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        self.commit()
        (self.host / "AGENTS.md").write_bytes(b"host instructions\r\n")
        (self.host / "orca.yaml").write_text("scripts:\n  setup: make configure\n")
        git(self.host, "add", ".")
        git(self.host, "commit", "-qm", "host")

    def commit(self):
        git(self.source, "add", ".")
        git(self.source, "commit", "-qm", "release")

    def run_install(self, command="install", apply=False):
        return distribution.deploy(self.source, self.host, command, apply,
                                   {"migration-project/brief.md": b"Draft\n"})

    def test_install_update_preserves_host_and_overrides(self):
        self.assertIn("create", str(self.run_install()))
        self.assertEqual(git(self.host, "status", "--porcelain"), "")
        self.run_install(apply=True)
        for client in (".agents", ".claude"):
            self.assertEqual((self.host / client / "skills/sample/SKILL.md").read_bytes(),
                             (self.source / ".migration/skills/sample/SKILL.md").read_bytes())
        self.assertEqual((self.host / "orca.yaml").read_text(), "scripts:\n  setup: make configure\n")
        instructions = self.host / "AGENTS.md"
        self.assertTrue(instructions.read_bytes().startswith(b"host instructions\r\n"))
        instructions.write_bytes(b"extra\n" + instructions.read_bytes())
        (self.host / "migration-project/brief.md").write_text("Approved host brief")
        local = self.host / ".migration/local/team.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text("{}")
        (self.source / "VERSION").write_text("1.1.0\n")
        (self.source / "AGENTS.md").write_text("Updated director\n")
        self.commit()
        self.run_install("update", True)
        self.assertTrue(instructions.read_bytes().startswith(b"extra\nhost instructions\r\n"))
        self.assertIn("Updated director", instructions.read_text())
        self.assertEqual((self.host / "migration-project/brief.md").read_text(), "Approved host brief")
        self.assertEqual(local.read_text(), "{}")
        self.assertFalse(self.run_install("update", True)["changes"])

    def test_conflicts_prevent_partial_application(self):
        self.run_install(apply=True)
        edited = self.host / ".claude/skills/sample/SKILL.md"
        edited.write_text("local change")
        (self.source / "VERSION").write_text("2.0.0\n")
        self.commit()
        self.assertIn(str(edited.relative_to(self.host)), str(self.run_install("update")["conflicts"]))
        with self.assertRaises(ValueError):
            self.run_install("update", True)
        self.assertEqual((self.host / ".migration/VERSION").read_text(), "1.0.0\n")

    def test_symlink_and_wrong_root(self):
        (self.host / ".agents").symlink_to(self.source, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.run_install(apply=True)
        self.assertFalse((self.host / ".migration").exists())
        with self.assertRaises(ValueError):
            distribution.deploy(self.source, self.source, "install", True, {})
        sub = self.host / "sub"
        sub.mkdir()
        with self.assertRaises(ValueError):
            distribution.deploy(self.source, sub, "install", False, {})

    def test_preexisting_skill_and_damaged_markers(self):
        collides = self.host / ".agents/skills/sample/SKILL.md"
        collides.parent.mkdir(parents=True)
        shutil.copyfile(self.source / ".migration/skills/sample/SKILL.md", collides)
        with self.assertRaises(ValueError):
            self.run_install(apply=True)
        collides.unlink()
        self.run_install(apply=True)
        agents = self.host / "AGENTS.md"
        agents.write_text(agents.read_text().replace("Studio director instructions", "local edits"))
        with self.assertRaises(ValueError):
            self.run_install("update", True)

    def test_recover_after_interruption(self):
        from unittest.mock import patch
        original = distribution.atomic_write
        def interrupt(path, data):
            if path.name == "migration.py":
                raise OSError("power lost")
            original(path, data)
        with patch.object(distribution, "atomic_write", interrupt):
            with self.assertRaises(OSError):
                self.run_install(apply=True)
        self.run_install(apply=True)
        self.assertFalse(self.run_install("update")["changes"])
