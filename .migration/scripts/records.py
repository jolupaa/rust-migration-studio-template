"""Public commands for source records, migration contracts, evidence and readiness."""
import graphlib
from pathlib import Path

from record_io import (PROJECT, V, atomic, commit, doc, git, head, identifier, integrated_commit,
                       object_list, packed, read, relative, require, safe, save, strings)
from record_discovery import baseline, discover
from record_gate import capture, check_release, scoped_index, summary

ROLES = {"analyst", "rust", "client", "qa", "release", "redteam"}
TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


def seed_files():
    """Create-once records. Empty inventories carry no success assertions."""
    files = {
        "brief.md": (TEMPLATES / "brief.md").read_bytes(),
        "status.md": b"# Migration status\n\nRun discover, baseline, plan and status after agreeing scope.\n",
        "baseline.json": packed({"schema_version": V, "source_commit": None, "configuration_assumptions": [],
                                 "fixture_versions": [], "known_legacy_failures": [], "required_pairs": []}),
        "parity-matrix.json": packed({"schema_version": V, "entries": []}),
        "plan/tasks.json": packed({"schema_version": V, "tasks": []}),
        "plan/risks.md": b"# Risks\n\nRecord impact, owner, mitigation and the evidence that closes each risk.\n",
        "plan/milestones.md": b"# Milestones\n\nRecord reviewed scope, dependencies and acceptance checks.\n",
        "inventory/database.md": b"# Database inventory\n",
        "contracts/openapi.yaml": b'openapi: 3.1.0\ninfo:\n  title: Draft legacy contract\n  version: "0"\npaths: {}\n',
        "contracts/events.md": b"# Event contracts\n\nRecord transport, version, ordering, reconnection and payload samples.\n",
        "contracts/compatibility.md": b"# Compatibility\n\nDocument supported mobile versions, error semantics, schema and rollback window.\n",
        "release/cutover-plan.md": b"# Cutover plan\n\nAssign routing, monitoring, thresholds and the person authorized to stop rollout.\n",
        "release/rollback-plan.md": b"# Rollback plan\n\nRehearse restoration, legacy routing and installed-client compatibility.\n",
        "release/readiness.json": packed({"schema_version": V, "target_commit": None, "findings": [],
                                          "backup": {"status": "pending"}, "rollback": {"status": "pending"},
                                          "red_team": {"status": "pending"},
                                          "discovery_reviewed": False, "compatibility_reviewed": False, "owner_decision": None}),
    }
    for name in ("features", "routes", "screens", "dependencies", "integrations", "supporting"):
        data = {"schema_version": V, "source_commit": None, name: []}
        if name == "features":
            data["unknowns"] = []
        files[f"inventory/{name}.json"] = packed(data)
    for folder in ("decisions", "reports", "specifications"):
        files[f"{folder}/.gitkeep"] = b""
    return {f"{PROJECT}/{k}": v for k, v in files.items()}


def validate_scope(path):
    relative(path)
    base = path.removesuffix("/**")
    require(not any(c in base for c in "*?[]") and base and not base.startswith("-"),
            "Use a literal relative path or a terminal /** directory scope")
    return base


def load_tasks(root):
    index, features = scoped_index(root)
    tasks = object_list(read(root, "plan/tasks.json"), "tasks")
    dag = {}
    known_commits = set()
    for task in tasks:
        ident = identifier(task.get("id"), "task ID")
        require(ident not in dag and task.get("role") in ROLES, f"Duplicate task or invalid worker role in {ident}")
        require(task.get("schema_version", V) == V, f"Unknown contract version in {ident}")
        require(isinstance(task.get("objective"), str) and task["objective"].strip(), f"Missing objective in {ident}")
        require(type(task.get("approval_required")) is bool, f"Invalid approval_required in {ident}")
        for field in ("feature_ids", "constraints", "deliverables", "acceptance_criteria", "skills"):
            strings(task, field)
        require(set(task["feature_ids"]) <= features.keys(), f"Unknown feature in {ident}")
        for name in ("source_commit", "base_commit"):
            sha = task.get(name)
            require(isinstance(sha, str), f"Missing {name} in {ident}")
            if sha not in known_commits:
                known_commits.add(commit(root, sha))
        require(task["source_commit"] == index["source_commit"], f"Source mismatch in {ident}")
        for path in strings(task, "authorized_paths", True):
            safe(root, validate_scope(path))
        for path in strings(task, "read_only_references", True):
            require(safe(root, path).is_file(), f"Missing task reference {path}")
        for name in task["skills"]:
            identifier(name, "skill ID")
            if (root / ".migration/skills").is_dir():
                require(safe(root, f".migration/skills/{name}/SKILL.md").is_file(), f"Unknown skill {name}")
        checks = object_list(task, "verification")
        require(checks, f"Missing verification commands for {ident}")
        for check in checks:
            strings(check, "argv")
            require(type(check.get("expect_exit")) is int and check["expect_exit"] == 0, "Verification requires zero expected exit")
        if task.get("specialty") is not None:
            specialty = task["specialty"]
            require(isinstance(specialty, dict) and all(isinstance(specialty.get(k), str) and specialty[k].strip()
                    for k in ("identity", "responsibility", "finish_when")), f"Incomplete specialist declaration in {ident}")
        dag[ident] = strings(task, "dependencies", True)
        if "review_of" in task:
            require(task["role"] == "qa" and task["review_of"] in dag[ident] and
                    all(path.startswith("migration-project/reports/") for path in task["authorized_paths"]),
                    "A dependent review needs a QA contract, a named prerequisite and report-only writes")
        require(len(dag[ident]) == len(set(dag[ident])), f"Duplicate dependencies in {ident}")
    for deps in dag.values():
        require(all(v in dag for v in deps), "Unknown task dependency")
    try:
        tuple(graphlib.TopologicalSorter(dag).static_order())
    except graphlib.CycleError as err:
        raise ValueError(f"Cyclic task graph: {err.args[1]}") from err
    return tasks


def plan(args, root):
    index, features = scoped_index(root)
    sha = read(root, "baseline.json").get("source_commit")
    require(sha and features, "Freeze a nonempty baseline before planning. Add analyst findings to the inventory as needed.")
    commit(root, sha)
    graph = read(root, "plan/tasks.json")
    tasks = load_tasks(root)
    existing = {t["id"] for t in tasks}
    base = head(root)
    for ident, feature in features.items():
        spec = f"{PROJECT}/{feature['specification']}"
        case_path = f"tests/characterization/{ident}"
        baseline_id = f"BASE-{ident}"
        review_id = f"REVIEW-{ident}"
        common = {"schema_version": V, "feature_ids": [ident], "source_commit": sha, "base_commit": base,
                  "read_only_references": [spec], "constraints": ["Synthetic fixtures only", "Keep legacy code read-only"],
                  "approval_required": False}
        if baseline_id not in existing:
            tasks.append({**common, "id": baseline_id, "role": "qa", "dependencies": [],
                          "objective": f"Characterize {feature['label']} at the pinned source revision.",
                          "authorized_paths": [case_path + "/**"],
                          "skills": ["characterization-testing", "api-contract-preservation"],
                          "deliverables": ["Executable fixtures and tests for each specified success and failure"],
                          "acceptance_criteria": ["A reviewer can replay the scoped tests and compare to source behavior"],
                          "verification": [{"argv": ["git", "cat-file", "-e", f"{sha}:{feature['source_path']}"], "expect_exit": 0}]})
        if review_id not in existing:
            tasks.append({**common, "id": review_id, "role": "qa", "review_of": baseline_id, "dependencies": [baseline_id],
                          "objective": f"Review the characterization and remaining uncertainties for {feature['label']}.",
                          "authorized_paths": [f"{PROJECT}/reports/{review_id}.json"],
                          "skills": ["feature-specification-extraction"],
                          "deliverables": ["Independent review of behavioral coverage and specific remaining gaps"],
                          "acceptance_criteria": ["Check source behavior against assertions and return findings for uncovered cases"],
                          "verification": [{"argv": ["git", "ls-files", "--error-unmatch", "--", case_path], "expect_exit": 0}]})
    graph["tasks"] = tasks
    save(root, "plan/tasks.json", graph)
    return {"tasks": len(load_tasks(root)), "source_commit": sha, "base_commit": base, "state": "proposal"}


def status(args, root):
    state = summary(root, {t["id"]: t for t in load_tasks(root)})
    text = (f"# Migration status\n\n{state['progress']} required feature/platform pairs verified. "
            f"{state['blocked']} blocked. {state['approved_exclusions']} approved exclusions.\n\n"
            f"Integrated commit: `{state['integrated_commit'] or 'pending'}`.\n\n"
            f"Static discovery flagged {state['discovery_unknowns']} items for analyst review.\n")
    atomic(doc(root, "status.md"), text.encode())
    return state


def validate(root):
    if not safe(root, PROJECT).exists():
        return {"installed": False}
    tasks = load_tasks(root)
    return {"installed": True, "tasks": len(tasks), **summary(root, {t["id"]: t for t in tasks})}


def register(subparsers):
    for name, func, help_text in (
        ("discover", discover, "Inventory committed application source and seed feature/platform pairs"),
        ("baseline", baseline, "Freeze the source SHA, lockfile versions, toolchain and required pairs"),
        ("plan", plan, "Propose a dependency graph of characterization and independent review contracts"),
        ("status", status, "Validate records and generate migration-project/status.md"),
        ("release-gate", lambda args, root: check_release(root, status(args, root)), "Check integrated parity and operational readiness"),
    ):
        subparsers.add_parser(name, help=help_text).set_defaults(func=func)
    command = subparsers.add_parser("evidence", help="Run an explicit synthetic check and store a sanitized receipt")
    command.add_argument("feature")
    command.add_argument("platform")
    command.add_argument("--kind", choices=("baseline", "target"), required=True)
    command.add_argument("--test", required=True)
    command.add_argument("--tool-version", required=True)
    command.add_argument("--timeout", type=int, default=300)
    command.add_argument("argv", nargs="+", help="Explicit command and arguments, preceded by --")
    command.set_defaults(func=capture)
