"""Workflows follow spec section 7: inputs, numbered steps naming CLI commands, and the gate they end at."""
from pathlib import Path
import re
import unittest

WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
GATES = {"discover": "A", "baseline": "B", "plan": "C", "foundation": "C", "migrate-backend": "D",
         "migrate-feature": "E", "migrate-web": "F", "migrate-mobile": "G", "review": "H",
         "integrate": "H", "release": "I", "red-team": "R"}
SECTIONS = ("## Roles", "## Inputs", "## Steps", "## Gate")


class WorkflowTest(unittest.TestCase):
    def test_every_workflow_is_mapped(self):
        self.assertEqual({p.stem for p in WORKFLOWS.glob("*.md")}, set(GATES))

    def test_structure_commands_and_gate(self):
        for name, gate in GATES.items():
            with self.subTest(workflow=name):
                text = (WORKFLOWS / f"{name}.md").read_text(encoding="utf-8")
                positions = [text.find(h) for h in SECTIONS]
                self.assertNotIn(-1, positions, "missing a required section")
                self.assertEqual(positions, sorted(positions), "sections out of order")
                steps = text[positions[2]:positions[3]]
                self.assertGreaterEqual(len(re.findall(r"^\d+\. ", steps, re.M)), 4, "needs numbered steps")
                self.assertIn("migration.py", steps, "steps must name the CLI commands they use")
                self.assertRegex(text[positions[3]:], rf"\bGate {gate}\b", "gate letter from spec section 7")
                self.assertLessEqual(len(text.split()), 700)


if __name__ == "__main__":
    unittest.main()
