"""Role profiles cover spec sections 3 and 6; every protocol says which mechanism enforces it."""
from pathlib import Path
import re
import unittest

BASE = Path(__file__).resolve().parents[1]
WORKERS = ("analyst", "rust", "client", "qa", "release", "redteam")
COMMON = ("## Mission", "## Model", "## Inputs", "## Outputs", "## Never")
REPORT_FIELDS = ("commit", "files", "commands", "exit codes", "test counts", "evidence", "limitations", "follow-ups")


def ordered(test, text, headings):
    positions = [text.find(h) for h in headings]
    test.assertNotIn(-1, positions, f"missing one of {headings}")
    test.assertEqual(positions, sorted(positions), "sections out of order")


class RoleTest(unittest.TestCase):
    def test_director(self):
        text = (BASE / "agents/director.md").read_text(encoding="utf-8")
        ordered(self, text, COMMON + ("## Commands",))
        self.assertIn("migration.py", text)

    def test_workers(self):
        for role in WORKERS:
            with self.subTest(role=role):
                text = (BASE / f"agents/{role}.md").read_text(encoding="utf-8")
                ordered(self, text, COMMON + ("## Temporary specialties", "## Completion report"))
                specialties = text[text.find("## Temporary specialties"):text.find("## Completion report")]
                self.assertGreaterEqual(len(re.findall(r"^- \*\*", specialties, re.M)), 3)
                report = text[text.find("## Completion report"):].lower()
                for field in REPORT_FIELDS:
                    self.assertIn(field, report)


class ProtocolTest(unittest.TestCase):
    def test_protocols_name_their_enforcement(self):
        for path in sorted((BASE / "protocols").glob("*.md")):
            with self.subTest(protocol=path.stem):
                text = path.read_text(encoding="utf-8")
                ordered(self, text, ("## Rules", "## Enforced by"))
                self.assertRegex(text[text.find("## Enforced by"):], r"migration\.py|\.py\b|test_")

    def test_red_team_reports_to_director_and_fixes_through_review(self):
        role = (BASE / "agents/redteam.md").read_text(encoding="utf-8").lower()
        for phrase in ("director", "exploit test", "fix contract", "re-attack", "different session", "does not fix"):
            self.assertIn(phrase, role)
        rules = (BASE / "protocols/red-team.md").read_text(encoding="utf-8").lower()
        for phrase in ("production", "synthetic", "denial of service", "isolated"):
            self.assertIn(phrase, rules)

    def test_precedence_is_defined(self):
        text = (BASE / "protocols/delegation.md").read_text(encoding="utf-8")
        self.assertIn("## Precedence", text)


if __name__ == "__main__":
    unittest.main()
