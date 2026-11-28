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
        self.assertEqual(summary["skills"], 19)
        self.assertEqual(summary["roles"], 6)
        self.assertIn("rewrite-typescript", summary["optional_packs"])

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
