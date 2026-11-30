"""End-to-end checks of the public CLI: clean-checkout install, host commands and upgrade."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

STUDIO = Path(__file__).resolve().parents[2]
IDENTITY = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false"]


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *IDENTITY, *args], text=True,
                                   stderr=subprocess.DEVNULL).strip()


def template_checkout():
    """Only a template checkout carries the root VERSION file; an installed host keeps it under .migration/."""
    return ((STUDIO / "VERSION").is_file() and (STUDIO / ".git").exists()
            and not (STUDIO / ".migration/managed.json").exists())


@unittest.skipUnless(template_checkout(), "Runs from the template checkout only")
class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.source, self.host = base / "studio", base / "existing app"
        listed = subprocess.check_output(["git", "-C", str(STUDIO), "ls-files", "-co", "--exclude-standard", "-z"])
        for name in filter(None, listed.decode().split("\0")):
            if (STUDIO / name).is_file():
                target = self.source / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(STUDIO / name, target)
        git(self.source, "init", "-q")
        git(self.source, "add", ".")
        git(self.source, "commit", "-qm", "release")
        self.host.mkdir()
        git(self.host, "init", "-q")
        (self.host / "AGENTS.md").write_text("Host rule: keep the legacy API stable.\n")
        (self.host / "server.js").write_text("module.exports = {}\n")
        git(self.host, "add", ".")
        git(self.host, "commit", "-qm", "host")

    def cli(self, *args, cwd=None, script=None):
        script = script or self.source / ".migration/scripts/migration.py"
        result = subprocess.run([sys.executable, str(script), *args], cwd=cwd or self.source,
                                capture_output=True, text=True, timeout=120)
        stream = result.stdout if result.returncode == 0 else result.stderr
        return result.returncode, json.loads(stream)

    def test_install_host_commands_and_upgrade(self):
        code, preview = self.cli("install", str(self.host))
        self.assertEqual(code, 0)
        self.assertTrue(preview["result"]["changes"])
        self.assertEqual(git(self.host, "status", "--porcelain"), "", "preview must not write")
        self.assertEqual(self.cli("install", str(self.host), "--apply")[0], 0)
        agents = (self.host / "AGENTS.md").read_text()
        self.assertIn("Host rule: keep the legacy API stable.", agents)
        for client in (".agents", ".claude"):
            self.assertEqual((self.host / client / "skills/express-to-axum/SKILL.md").read_bytes(),
                             (self.source / ".migration/skills/express-to-axum/SKILL.md").read_bytes())
        git(self.host, "add", ".")
        git(self.host, "commit", "-qm", "install studio")

        hosted = self.host / ".migration/scripts/migration.py"
        code, setup = self.cli("setup", "--skip-downloads", cwd=self.host, script=hosted)
        self.assertEqual(code, 0, setup)
        self.assertEqual(setup["result"]["downloads"], "skipped")
        self.assertTrue(setup["result"]["records"]["installed"])
        code, status = self.cli("status", cwd=self.host, script=hosted)
        self.assertEqual(code, 0, status)
        self.assertIsNone(status["result"]["run"]["run_id"])
        code, tested = self.cli("test", cwd=self.host, script=hosted)
        self.assertEqual(code, 0, tested)

        (self.source / ".migration/VERSION").parent.mkdir(exist_ok=True)
        (self.source / "VERSION").write_text("0.1.1\n")
        git(self.source, "commit", "-qam", "next release")
        code, again = self.cli("install", str(self.host), "--apply")
        self.assertEqual(code, 1)
        self.assertIn("update", again["error"])
        code, upgrade = self.cli("update", str(self.host))
        self.assertEqual(code, 0)
        self.assertIn(".migration/VERSION", {c["path"] for c in upgrade["result"]["changes"]})
        self.assertEqual(self.cli("update", str(self.host), "--apply")[0], 0)
        self.assertEqual((self.host / ".migration/VERSION").read_text(), "0.1.1\n")
        self.assertIn("Host rule", (self.host / "AGENTS.md").read_text())

    def test_records_pipeline_on_the_catalog_fixture(self):
        """R-04: discover, baseline, plan, status and release-gate on a real (synthetic) legacy app."""
        legacy = self.source / "evals/fixtures/catalog/legacy"
        app = Path(self.tmp.name) / "catalog app"
        shutil.copytree(legacy, app, ignore=shutil.ignore_patterns("node_modules", ".next"))
        git(app, "init", "-q")
        git(app, "add", ".")
        git(app, "commit", "-qm", "legacy catalog app")
        self.assertEqual(self.cli("install", str(app), "--apply")[0], 0)
        git(app, "add", ".")
        git(app, "commit", "-qm", "install studio")
        hosted = app / ".migration/scripts/migration.py"
        run = lambda *a: self.cli(*a, cwd=app, script=hosted)
        self.assertEqual(run("setup", "--skip-downloads")[0], 0)
        code, found = run("discover")
        self.assertEqual(code, 0, found)
        labels = {f["label"] for f in json.loads((app / "migration-project/inventory/features.json").read_text())["features"]}
        self.assertIn("GET /api/items", labels)
        self.assertTrue(any("pages/index.js" in label for label in labels))
        # The products router is mounted with app.use('/api/products', require(...)): its real URLs are inventoried.
        self.assertLessEqual({"GET /api/products", "POST /api/products", "POST /api/products/batch"}, labels)
        supporting = {s["path"] for s in json.loads((app / "migration-project/inventory/supporting.json").read_text())["supporting"]}
        self.assertIn("domain.cjs", supporting)
        self.assertEqual(found["result"]["supporting"], len(supporting))
        self.assertEqual(run("baseline")[0], 0)
        code, planned = run("plan")
        self.assertEqual(code, 0, planned)
        self.assertEqual(planned["result"]["tasks"], 2 * found["result"]["features"])
        code, status = run("status")
        self.assertEqual((code, status["result"]["progress"]), (0, f"0/{found['result']['pairs']}"))
        code, gate = run("release-gate")
        self.assertEqual(code, 1)
        self.assertIn("Release blocked", gate["error"])

    def test_relay_notes_are_never_distributed(self):
        sys.path.insert(0, str(self.source / ".migration/scripts"))
        import distribution
        for name in ("HANDOFF.md", "relay/TASKS.md", "relay/status.py"):
            self.assertIsNone(distribution.managed_destination(name), name)
        _, files = distribution.release(self.source)
        self.assertFalse([name for name in files if "HANDOFF" in name or "relay/" in name])

    def test_host_eval_selects_its_managed_runner(self):
        self.assertEqual(self.cli("install", str(self.host), "--apply")[0], 0)
        hosted = self.host / ".migration/scripts/migration.py"
        project_runner = self.host / "evals/runner/evaluate.py"
        project_runner.parent.mkdir(parents=True)
        project_runner.write_text('print("{}")')
        code, response = self.cli("eval", "--offline", cwd=self.host, script=hosted)
        self.assertEqual(code, 0, response)
        self.assertEqual(response["result"]["report"]["kind"], "offline-evaluator-self-test")
        managed = self.host / ".migration/evals/runner/evaluate.py"
        managed.write_text('print("{}")')
        code, response = self.cli("eval", "--offline", cwd=self.host, script=hosted)
        self.assertNotEqual(code, 0)
        self.assertFalse(response["ok"])

    def test_failed_evaluator_has_failure_envelope(self):
        code, response = self.cli("eval", "--live")
        self.assertNotEqual(code, 0)
        self.assertFalse(response["ok"])
        self.assertIn("budget", response["result"]["stderr"].lower())

    def test_quick_start_relative_paths_and_json_usage_errors(self):
        """F-9: the README's `install ../existing-app` form works; usage errors are JSON like every other failure."""
        relative = os.path.relpath(self.host, self.source)
        self.assertTrue(relative.startswith(".."))
        code, preview = self.cli("install", relative)
        self.assertEqual(code, 0, preview)
        self.assertEqual(preview["result"]["host"], str(self.host.resolve()))
        link = Path(self.tmp.name) / "linked app"
        link.symlink_to(self.host, target_is_directory=True)
        code, linked = self.cli("install", str(link))
        self.assertEqual(code, 0, linked)  # a symlinked path resolves to the real repository, which the preview names
        self.assertEqual(linked["result"]["host"], str(self.host.resolve()))
        result = subprocess.run([sys.executable, str(self.source / ".migration/scripts/migration.py"), "nosuchcommand"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(json.loads(result.stderr)["ok"])

    def test_failures_return_nonzero_json(self):
        code, error = self.cli("update", str(self.host))
        self.assertEqual(code, 1)
        self.assertFalse(error["ok"])
        code, error = self.cli("install", str(self.source))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
