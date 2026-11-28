import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".migration/scripts"))
import catalog


SECTIONS = ("## Required inputs", "## Procedure", "## Constraints", "## Completion", "## Does not apply")


class CatalogTest(unittest.TestCase):
    def test_skills_follow_the_specification_structure(self):
        """Spec section 8: trigger description, inputs, procedure, constraints, completion, and when not to use."""
        import re
        for path in sorted((ROOT / ".migration/skills").glob("*/SKILL.md")):
            with self.subTest(skill=path.parent.name):
                text = path.read_text(encoding="utf-8")
                description = re.search(r"^description: (.+)$", text, re.M).group(1)
                self.assertRegex(description, r"\bUse (for|when)\b", "description must say when to use it")
                self.assertRegex(description, r"[Nn]ot for\b", "description must say when not to use it")
                positions = [text.find(heading) for heading in SECTIONS]
                self.assertNotIn(-1, positions, "missing a required section")
                self.assertEqual(positions, sorted(positions), "sections out of order")
                procedure = text[positions[1]:positions[2]]
                self.assertGreaterEqual(len(re.findall(r"^\d+\. ", procedure, re.M)), 4, "procedure needs numbered steps")
                self.assertLessEqual(len(text.split()), 750, "keep SKILL.md concise; move tables to references/")


    def test_first_party_clients_and_lock(self):
        summary = catalog.validate(ROOT)
        self.assertEqual(summary["skills"], 21)
        self.assertEqual(summary["roles"], 7)
        self.assertIn("rewrite-typescript", summary["optional_packs"])

    def test_pack_files_are_markdown_or_license_only(self):
        """Upstream packs may ship lowercase Markdown and references/*.md, never scripts, nesting or traversal."""
        def manifest_with(name, path="skills/x/file.md"):
            files = [{"name": "SKILL.md", "path": "skills/x/SKILL.md", "sha256": "a" * 64},
                     {"name": "LICENSE", "path": "LICENSE", "sha256": "b" * 64},
                     {"name": name, "path": path, "sha256": "c" * 64}]
            return {"version": 1, "packs": [{"id": "fixture-pack", "repository": "https://github.com/o/r",
                    "revision": "d" * 40, "license": "MIT", "notice": "Keep LICENSE", "clients": ["codex", "claude"],
                    "roles": ["qa"], "skills": [{"id": "fixture-skill", "files": files}]}]}

        def check(name, path="skills/x/file.md"):
            with tempfile.TemporaryDirectory() as temp:
                target = Path(temp) / ".migration/integrations/skill-packs/manifest.json"
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(manifest_with(name, path)))
                return catalog.packs(Path(temp))

        for good in ("testing-anti-patterns.md", "references/accessibility.md", "CODE-REVIEWER.md"):
            self.assertIn("fixture-pack", check(good))
        for bad, path in (("scripts/run.py", "skills/x/run.py"), ("helper.js", "skills/x/helper.js"),
                          ("../escape.md", "skills/x/file.md"), ("references/deep/x.md", "skills/x/file.md"),
                          ("file.md", "skills/../x.md")):
            with self.subTest(name=bad), self.assertRaises(ValueError):
                check(bad, path)

    def test_preview_and_bad_checksum_leave_no_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(catalog, "fetch", return_value=b"other bytes") as fetch:
                report = catalog.prepare_pack(root, ROOT, "rewrite-typescript", False)
                self.assertTrue(report["artifacts"])
                fetch.assert_not_called()
                with self.assertRaisesRegex(ValueError, "checksum"):
                    catalog.prepare_pack(root, ROOT, "rewrite-typescript", True)
            self.assertEqual(list(root.iterdir()), [])
