#!/usr/bin/env python3
"""Relay turn control between Claude and Codex, driven by live usage from Orca.

  python3 relay/turn.py status                 # whose turn, both agents' usage, who may work now
  python3 relay/turn.py claim <agent> [--owner "<reason>"]  # start of a session: take the turn; refused when
                                             # paused/done, exclusive for the other agent, or the other is mid-turn
  python3 relay/turn.py should-handoff <agent> # exit 0 = hand off now (usage at threshold), 1 = keep working
  python3 relay/turn.py handoff <from> <to> [--exclusive]  # end of a session: give the turn to the other agent;
                                             # --exclusive: the remaining work is only for <to> (e.g. independent
                                             # review of <from>'s code), so <from> never takes over; claim clears it
  python3 relay/turn.py pause "<reason>"       # stop the relay (waiting for the owner); automations skip
  python3 relay/turn.py resume                 # re-enable after a pause
  python3 relay/turn.py done                   # all work finished; automations skip forever
  python3 relay/turn.py precheck <agent>       # used by the Orca automation: exit 0 = launch this agent now

Usage comes from `orca account list --json` (result.rateLimits.<agent>.session / .weekly, usedPercent and resetsAt
in epoch milliseconds). A window whose resetsAt has passed counts as reset. Thresholds: hand off at 90% of the
5-hour window or 95% of the weekly window. Precheck rule: never launch while a relay agent is working or the relay is
paused/done; the turn holder runs when it has usage; the other agent takes over when the holder has none and it does, unless the holder's weekly window
is unspent and its 5-hour window reopens within two hours (then the relay waits for the holder), or the handoff was
--exclusive (then only the holder can do the work, so nobody else launches). When both are out, whichever resets
first resumes first.
"""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
ORCA = os.environ.get("ORCA_CLI_COMMAND") or "/home/jolupa/.config/orca/linux-orca-cli-shim/orca"
AGENTS = ("claude", "codex")
LIMITS = {"session": 90, "weekly": 95}
# Take over from a rate-limited holder only if its weekly window is spent or its 5-hour window reopens later than this.
TAKEOVER_AFTER_MS = 2 * 3600 * 1000
# Known long-lived chats of each agent (they may change after an Orca restart).
CHATS = {"27075309-4b8f-41a9-95d5-6d2ff4310b1e", "e3ba402b-fd0e-4ae5-bd0e-19ed7fd11deb"}


def other(agent):
    return AGENTS[1 - AGENTS.index(agent)]


def state_path():
    """RELAY_STATE overrides the state file (tests); default relay/STATE.json."""
    return Path(os.environ.get("RELAY_STATE") or ROOT / "relay/STATE.json")


def load():
    path = state_path()
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"turn": "claude", "status": "waiting", "note": "", "updated": None, "history": []}


def save(state, event):
    """Atomic write through a unique temporary file in the same directory (F-5: no shared temp path)."""
    path = state_path()
    state["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    state.setdefault("history", []).append(f"{state['updated']} {event}")
    state["history"] = state["history"][-30:]
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=".STATE.", suffix=".tmp",
                                     delete=False, encoding="utf-8") as out:
        tmp = Path(out.name)
        out.write(json.dumps(state, indent=2) + "\n")
        out.flush()
        os.fsync(out.fileno())
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


@contextlib.contextmanager
def locked():
    """F-5: serialize every state transition; the state is re-read inside the lock."""
    path = state_path().with_name(state_path().name + ".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as handle:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def claim_refusal(agent, state):
    """Why a claim must not proceed, or None. Only an explicit owner override bypasses these."""
    if state["status"] in {"paused", "done"}:
        return f"the relay is {state['status']} ({state.get('note', '')}); only the owner can restart it"
    if state["turn"] != agent and state.get("exclusive"):
        return f"the turn was handed to {state['turn']} exclusively"
    if state["turn"] != agent and state["status"] == "working":
        return f"{state['turn']} is mid-turn"
    return None


def orca(*args):
    result = subprocess.run([ORCA, *args, "--json"], capture_output=True, text=True, timeout=60)
    return json.loads(result.stdout)["result"]


def usage():
    """{agent: {"session": pct, "weekly": pct, "resets": {...}}}; None for an agent Orca cannot report."""
    now = time.time() * 1000
    report = {}
    limits = orca("account", "list").get("rateLimits", {})
    for agent in AGENTS:
        row = limits.get(agent) or {}
        if row.get("status") != "ok":
            report[agent] = None
            continue
        entry = {"resets": {}}
        for window in ("session", "weekly"):
            data = row.get(window) or {}
            reset = data.get("resetsAt")
            entry[window] = 0 if reset and reset < now else data.get("usedPercent", 0)
            entry["resets"][window] = time.strftime("%a %d %b %H:%M", time.localtime(reset / 1000)) if reset else None
            if window == "session":
                entry["session_reset_in_ms"] = max(0, reset - now) if reset else 0
        report[agent] = entry
    return report


def available(entry):
    return entry is not None and entry["session"] < LIMITS["session"] and entry["weekly"] < LIMITS["weekly"]


def relay_agent_working():
    worktree = str(ROOT)
    for row in orca("agent", "list").get("agents", []):
        here = row.get("worktreeId", "").endswith("::" + worktree) or row.get("orcaSessionId") in CHATS
        if here and row.get("agent") in AGENTS and row.get("state") == "working":
            return f"{row['agent']} session {row['orcaSessionId']} is working"
    return None


def decide(agent, state, report):
    if state["status"] in {"paused", "done"}:
        return False, f"relay is {state['status']}: {state.get('note', '')}"
    busy = relay_agent_working()
    if busy:
        return False, busy
    holder = state["turn"]
    if agent == holder:
        return (available(report[agent]), f"{agent} holds the turn; usage {report[agent]}")
    if state.get("exclusive"):
        return False, f"the remaining work is reserved for {holder} (exclusive handoff); {agent} does not take over"
    if not available(report[holder]) and available(report[agent]):
        entry = report[holder]
        waiting = (entry is not None and entry["weekly"] < LIMITS["weekly"]
                   and entry.get("session_reset_in_ms", 0) <= TAKEOVER_AFTER_MS)
        if waiting:
            return False, f"{holder} holds the turn; its 5-hour window reopens soon, so {agent} waits"
        return True, f"{holder} holds the turn but has no usage; {agent} takes over"
    return False, f"turn belongs to {holder}"


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    command, rest = argv[0], argv[1:]
    state = load()
    if command == "status":
        report = usage()
        print(json.dumps({"turn": state["turn"], "status": state["status"], "note": state.get("note"),
                          "updated": state.get("updated"), "usage": report,
                          "may_launch": {a: decide(a, state, report)[0] for a in AGENTS},
                          "thresholds": LIMITS}, indent=2))
        return 0
    if command == "precheck":
        ok, reason = decide(rest[0], state, usage())
        print(("LAUNCH " if ok else "SKIP ") + reason)
        return 0 if ok else 1
    if command == "should-handoff":
        entry = usage()[rest[0]]
        hand = not available(entry)
        print(("HAND OFF NOW " if hand else "KEEP WORKING ") + json.dumps(entry))
        return 0 if hand else 1
    if command not in {"claim", "handoff", "pause", "resume", "done"}:
        print(__doc__)
        return 2
    with locked():
        state = load()  # re-read inside the lock: decisions use the latest state
        if command == "claim":
            agent, owner = rest[0], None
            if "--owner" in rest[1:]:
                index = rest.index("--owner")
                owner = " ".join(rest[index + 1:]).strip()
                if not owner:
                    print("Refused: --owner needs the owner's reason.")
                    return 1
            refusal = claim_refusal(agent, state)
            if refusal and not owner:
                print(f"Refused: {refusal}.")
                return 1
            state.update(turn=agent, status="working", note="", exclusive=False,
                         session=os.environ.get("ORCA_AGENT_SESSION_ID"))
            save(state, f"{agent} claimed the turn" + (f" (owner override: {owner}; was: {refusal})" if owner else ""))
        elif command == "handoff":
            source, target = rest[0], rest[1]
            if state["turn"] != source:
                print(f"Refused: the turn belongs to {state['turn']}, not {source}.")
                return 1
            exclusive = "--exclusive" in rest[2:]
            state.update(turn=target, status="waiting", exclusive=exclusive,
                         note=f"handed off by {source}" + (" (exclusive)" if exclusive else ""))
            save(state, f"{source} handed off to {target}" + (" (exclusive)" if exclusive else ""))
        elif command == "pause":
            state.update(status="paused", note=" ".join(rest) or "paused")
            save(state, f"paused: {state['note']}")
        elif command == "resume":
            if state["status"] != "paused":
                print(f"Refused: resume only restarts a paused relay; it is {state['status']}.")
                return 1
            state.update(status="waiting", note="")
            save(state, "resumed")
        else:
            state.update(status="done", note="all relay tasks finished")
            save(state, "done")
    print(json.dumps({k: state[k] for k in ("turn", "status", "note", "updated")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
