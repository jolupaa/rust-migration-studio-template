"""Templates stay aligned with the versioned schemas, and unfilled placeholders never validate."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import record_schema  # noqa: E402

TEMPLATES = ROOT / "templates"
REQUIRED = {"brief.md", "task-contract.json", "feature-spec.md", "parity-matrix.json",
            "verification-report.md", "decision-record.md", "release-checklist.md"}
SHA = "a" * 40


def filled(value):
    if isinstance(value, dict):
        return {k: filled(v) for k, v in value.items()}
    if isinstance(value, list):
        return [filled(v) for v in value]
    return SHA if isinstance(value, str) and value.startswith("REPLACE_WITH_") else value


class TemplateTest(unittest.TestCase):
    def test_all_templates_present(self):
        self.assertLessEqual(REQUIRED, {p.name for p in TEMPLATES.iterdir()})

    def test_json_templates_validate_only_when_filled(self):
        for name, schema in (("task-contract.json", "task-contract"), ("parity-matrix.json", "parity-matrix")):
            data = json.loads((TEMPLATES / name).read_text())
            with self.assertRaises(ValueError, msg=f"unfilled {name} must not validate"):
                record_schema.check(schema, data)
            record_schema.check(schema, filled(data))

    def test_every_worker_role_can_hold_a_contract(self):
        data = filled(json.loads((TEMPLATES / "task-contract.json").read_text()))
        for role in ("analyst", "rust", "client", "qa", "release", "redteam"):
            record_schema.check("task-contract", dict(data, role=role))

    def test_parity_template_is_not_a_pass(self):
        entries = json.loads((TEMPLATES / "parity-matrix.json").read_text())["entries"]
        self.assertTrue(all(e["status"] != "verified" or e["evidence"] for e in entries))


if __name__ == "__main__":
    unittest.main()
