#!/usr/bin/env python3
"""Print the exact relay state for an agent taking over: Git, tests, open tasks, agents and usage resets.

Run from anywhere:  python3 relay/status.py   (add --no-tests to skip the suite, --no-orca to skip Orca calls)
Read-only: it never commits, sends mail or changes Orca state.
"""
import argparse
import glob
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ORCA = os.environ.get("ORCA_CLI_COMMAND") or "/home/jolupa/.config/orca/linux-orca-cli-shim/orca"
AGENTS = {"codex": "27075309-4b8f-41a9-95d5-6d2ff4310b1e", "claude": "e3ba402b-fd0e-4ae5-bd0e-19ed7fd11deb"}


def sh(*argv, timeout=60):
    try:
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return result.returncode, (result.stdout + result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, str(error)


def section(title):
    print(f"\n## {title}")


CONSOLIDATED = {"/tmp/ridge-orca-runtime", "/tmp/ridge-records", "/tmp/ridge-evals-2811"}


def classify_tmp_worktrees(porcelain):
    """F-7: split /tmp worktrees into the three consolidated worker trees and everything else."""
    consolidated, other = [], []
    for block in porcelain.strip().split("\n\n"):
        lines = block.splitlines()
        if not lines or not lines[0].startswith("worktree /tmp/"):
            continue
        path = lines[0].split(" ", 1)[1]
        if path in CONSOLIDATED:
            consolidated.append(path)
        else:
            missing = any(line.startswith("prunable") for line in lines)
            other.append(path + (" (prunable: directory missing)" if missing else ""))
    return consolidated, other


def git_state():
    section("Git")
    print(sh("git", "branch", "--show-current")[1], "@", sh("git", "rev-parse", "--short", "HEAD")[1])
    dirty = sh("git", "status", "--short")[1]
    print("Uncommitted changes:\n" + dirty if dirty else "Working tree clean.")
    print("Recent commits:\n" + sh("git", "log", "--oneline", "-8")[1])
    consolidated, other = classify_tmp_worktrees(sh("git", "worktree", "list", "--porcelain")[1])
    if consolidated:
        print("Worker worktrees consolidated in 3a50b29 (removal needs owner P-3, R-08):\n" + "\n".join(consolidated))
    if other:
        print("Other /tmp worktrees (not reviewed; check before removing, P-3):\n" + "\n".join(other))


def tests():
    section("Test suite")
    code, out = sh(sys.executable, ".migration/scripts/migration.py", "test", timeout=600)
    try:
        report = json.loads(out)["result"]
        print(" ".join(x for x in report["summary"] if x), "| exit", report["exit_code"])
        if report["exit_code"]:
            print(report.get("output", "")[-3000:])
    except (ValueError, KeyError):
        print(f"exit {code}\n{out[-3000:]}")


def open_tasks():
    section("Open tasks (relay/TASKS.md)")
    text = (ROOT / "relay/TASKS.md").read_text(encoding="utf-8")
    for match in re.finditer(r"^### (R-\d+) · (.+?)\n+\*\*Status:\*\* ([^\n]+)", text, re.M):
        if not match.group(3).lower().startswith("done"):
            print(f"{match.group(1)}  [{match.group(3)}]  {match.group(2)}")


def orca_agents():
    section("Relay agents in Orca")
    if not shutil.which(ORCA) and not Path(ORCA).exists():
        print("Orca CLI not found.")
        return
    code, out = sh(ORCA, "agent", "list", "--json", timeout=30)
    try:
        rows = {row["orcaSessionId"]: row for row in json.loads(out)["result"]["agents"]}
    except (ValueError, KeyError):
        print(f"Could not list agents (exit {code}).")
        return
    for name, session in AGENTS.items():
        row = rows.get(session)
        if row:
            print(f"{name}: state={row.get('state')} title={row.get('title')!r}")
        else:
            print(f"{name}: session {session} not listed (ID may have changed; check `orca agent list --json`).")


def codex_limits():
    section("Codex usage windows (from ~/.codex/sessions)")
    latest = None
    for path in sorted(glob.glob(os.path.expanduser("~/.codex/sessions/*/*/*/*.jsonl")), key=os.path.getmtime)[-10:]:
        with open(path, errors="ignore") as stream:
            for line in stream:
                if '"rate_limits"' not in line:
                    continue
                try:
                    payload = json.loads(line).get("payload", {})
                except ValueError:
                    continue
                limits = payload.get("rate_limits") or payload.get("info", {}).get("rate_limits") or {}
                if limits.get("primary") or limits.get("secondary"):
                    latest = (json.loads(line).get("timestamp"), limits)
    if not latest:
        print("No rate-limit record found.")
        return
    stamp, limits = latest
    print(f"Last recorded at {stamp}")
    for label, key in (("5-hour", "primary"), ("weekly", "secondary")):
        window = limits.get(key) or {}
        if window.get("resets_at"):
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(window["resets_at"]))
            past = " (already reset)" if window["resets_at"] < time.time() else ""
            print(f"  {label}: {window.get('used_percent')}% used, resets {when}{past}")
    print("Claude's limits are not readable by the agent; the owner can check /usage.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-tests", action="store_true")
    parser.add_argument("--no-orca", action="store_true")
    args = parser.parse_args()
    print(f"# Relay status — {time.strftime('%Y-%m-%d %H:%M')} — {ROOT}")
    git_state()
    open_tasks()
    if not args.no_tests:
        tests()
    if not args.no_orca:
        orca_agents()
    if not args.no_orca:
        section("Turn and live usage (relay/turn.py status)")
        print(sh(sys.executable, "relay/turn.py", "status", timeout=120)[1])
    else:
        codex_limits()
    print("\nNext: read HANDOFF.md, then the top open task in relay/TASKS.md.")


if __name__ == "__main__":
    main()
