"""Decision table for the relay precheck. Run: python3 -m unittest relay/test_turn.py (from the repo root)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import turn  # noqa: E402

HOUR = 3600 * 1000
OK = {"session": 40, "weekly": 50, "resets": {}, "session_reset_in_ms": 2 * HOUR}
OUT = {"session": 100, "weekly": 50, "resets": {}, "session_reset_in_ms": 4 * HOUR}
SOON = {"session": 100, "weekly": 50, "resets": {}, "session_reset_in_ms": HOUR // 2}
WEEK_OUT = {"session": 0, "weekly": 97, "resets": {}, "session_reset_in_ms": 0}


def decide(agent, holder, status, claude, codex, busy=None):
    with patch.object(turn, "relay_agent_working", return_value=busy):
        return turn.decide(agent, {"turn": holder, "status": status}, {"claude": claude, "codex": codex})[0]


class DecideTest(unittest.TestCase):
    def test_holder_with_usage_launches_and_other_waits(self):
        self.assertTrue(decide("codex", "codex", "waiting", OK, OK))
        self.assertFalse(decide("claude", "codex", "waiting", OK, OK))

    def test_rate_limited_holder_is_replaced_by_agent_with_usage(self):
        self.assertTrue(decide("claude", "codex", "waiting", OK, OUT))
        self.assertFalse(decide("codex", "codex", "waiting", OK, OUT))

    def test_holder_resetting_soon_is_awaited_not_replaced(self):
        """Do not spend the other agent's usage when the holder's 5-hour window reopens within two hours."""
        self.assertFalse(decide("claude", "codex", "waiting", OK, SOON))

    def test_weekly_exhaustion_hands_work_to_the_other(self):
        self.assertTrue(decide("codex", "claude", "waiting", WEEK_OUT, OK))

    def test_both_out_nobody_launches(self):
        self.assertFalse(decide("claude", "claude", "waiting", OUT, OUT))
        self.assertFalse(decide("codex", "claude", "waiting", OUT, OUT))

    def test_never_launch_while_a_relay_agent_works_or_when_paused(self):
        self.assertFalse(decide("codex", "codex", "waiting", OK, OK, busy="claude session x is working"))
        for status in ("paused", "done"):
            self.assertFalse(decide("codex", "codex", status, OK, OK))

    def test_unknown_usage_counts_as_unavailable(self):
        self.assertFalse(decide("codex", "codex", "waiting", OK, None))
        self.assertTrue(decide("claude", "codex", "waiting", OK, None))

    def test_exclusive_handoff_is_never_taken_over(self):
        """Work only the holder may do (review or attack of the other agent's code) waits for the holder."""
        state = {"turn": "codex", "status": "waiting", "exclusive": True}
        with patch.object(turn, "relay_agent_working", return_value=None):
            self.assertFalse(turn.decide("claude", state, {"claude": OK, "codex": OUT})[0])
            self.assertFalse(turn.decide("claude", state, {"claude": OK, "codex": None})[0])
            self.assertTrue(turn.decide("codex", state, {"claude": OK, "codex": OK})[0])

    def test_exclusive_flag_is_set_by_handoff_and_cleared_by_claim(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(turn, "STATE", Path(tmp) / "STATE.json"), \
                patch("builtins.print"):
            turn.main(["claim", "claude"])
            turn.main(["handoff", "claude", "codex", "--exclusive"])
            self.assertTrue(turn.load()["exclusive"])
            turn.main(["claim", "codex"])
            self.assertFalse(turn.load()["exclusive"])
            turn.main(["handoff", "codex", "claude"])
            self.assertFalse(turn.load()["exclusive"])

    def test_thresholds(self):
        self.assertTrue(turn.available({"session": 89, "weekly": 94}))
        self.assertFalse(turn.available({"session": 90, "weekly": 10}))
        self.assertFalse(turn.available({"session": 10, "weekly": 95}))


if __name__ == "__main__":
    unittest.main()
