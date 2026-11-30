"""Prepare a disposable host for independent review of the read-only catalog API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from pilot import EXPECTED, check_api, service


SCRIPT = Path(__file__).resolve()
STUDIO = SCRIPT.parents[2]
CLI = ".migration/scripts/migration.py"
CHECK = ".migration/evals/runner/catalog_records.py"
FEATURE = "GET /api/items"
TEST = "CATALOG-HTTP-CONTRACT"


def command(cwd, *argv, **kwargs):
    return subprocess.check_output(argv, cwd=cwd, text=True, **kwargs).strip()


def git(cwd, *argv):
    return command(cwd, "git", "-c", "user.name=Catalog pilot",
                   "-c", "user.email=fixture@example.invalid", *argv)


def cli(host, *argv):
    return json.loads(command(host, sys.executable, CLI, *argv))["result"]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(host, kind):
    # Build with pinned dependencies at the clean revision being recorded.
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    os.environ.pop("DATABASE_URL", None)
    if kind == "baseline":
        directory = host / "legacy"
        subprocess.run(["npm", "ci", "--offline", "--no-audit", "--no-fund"], cwd=directory, check=True)
        subprocess.run(["npm", "run", "build"], cwd=directory, check=True)
        server = ["node", "server.cjs"]
    else:
        directory = host / "replacement"
        subprocess.run(["cargo", "build", "--locked", "--offline", "-p", "catalog"], cwd=directory, check=True)
        meta = json.loads(command(directory, "cargo", "metadata", "--no-deps", "--locked", "--offline",
                                  "--format-version", "1"))
        server = [str(Path(meta["target_directory"]) / "debug" / ("catalog.exe" if os.name == "nt" else "catalog"))]
    with service(server, directory) as url:
        observed = check_api(url)
    print(json.dumps(observed, ensure_ascii=True, sort_keys=True))


def prepare(host):
    host.mkdir(parents=False, exist_ok=False)
    fixture = "evals/fixtures/catalog"
    revision = git(STUDIO, "rev-parse", "HEAD")
    for name in git(STUDIO, "ls-tree", "-r", "--name-only", revision, "--", fixture + "/legacy").splitlines():
        target = host / Path(name).relative_to(fixture)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(["git", "show", revision + ":" + name], cwd=STUDIO))
    (host / ".gitignore").write_text("node_modules/\n.next/\n/replacement/target/\n__pycache__/\n")
    git(host, "init", "-q")
    git(host, "add", ".")
    git(host, "commit", "-qm", "Catalog legacy fixture")
    command(STUDIO, sys.executable, CLI, "install", str(host), "--apply", "--skip-downloads")
    git(host, "add", ".")
    git(host, "commit", "-qm", "Install reviewed studio release")
    cli(host, "setup", "--skip-downloads")
    cli(host, "discover")
    cli(host, "baseline")
    cli(host, "plan")
    project = host / "migration-project"
    index = json.loads((project / "inventory/features.json").read_bytes())
    feature, = (f for f in index["features"] if f["label"] == FEATURE)
    fid = feature["feature_id"]
    spec = project / feature["specification"]
    spec.write_text("# Public catalog listing\n\nGET /api/items returns JSON in catalog order. The default list "
                    "contains Field notes, Málaga map and Oak stamp. A wood filter returns Oak stamp, metal returns "
                    "an empty list. Unknown and repeated categories return HTTP 400 with invalid_category.\n\n"
                    "The shared evaluator asserts status, media type and complete response bodies for all five inputs.\n")
    versions = {tool: command(host, tool, "--version") for tool in ("node", "npm", "rustc", "cargo")}
    graph_path = project / "plan/tasks.json"
    graph = json.loads(graph_path.read_bytes())
    task = {
        "schema_version": 1, "id": "PORT-READ-ONLY-CATALOG", "feature_ids": [fid], "role": "rust",
        "objective": "Preserve the public catalog listing and query behavior in Axum.",
        "source_commit": index["source_commit"], "base_commit": index["source_commit"], "dependencies": [],
        "authorized_paths": ["replacement/**"], "read_only_references": ["migration-project/" + feature["specification"]],
        "skills": ["express-to-axum"], "constraints": ["Read-only route; synthetic fixtures only"],
        "deliverables": ["Rust listing and error responses"], "acceptance_criteria": ["Five exact HTTP contract cases"],
        "verification": [{"argv": ["python3", "-B", CHECK, "check", "target"], "expect_exit": 0}], "approval_required": False
    }
    graph["tasks"].append(task)
    write(graph_path, graph)
    git(host, "add", "migration-project")
    git(host, "commit", "-qm", "Freeze HTTP contract and verification before integration")
    receipts = {}
    for kind in ("baseline", "target"):
        if kind == "target":
            shutil.copytree(host / ".migration" / fixture / "replacement", host / "replacement")
            git(host, "add", "replacement")
            git(host, "commit", "-qm", "Integrate the Rust catalog replacement")
        argv = ["python3", "-B", CHECK, "check", kind]
        tools = ("node", "npm") if kind == "baseline" else ("rustc", "cargo")
        receipt = cli(host, "evidence", fid, "backend", "--test", TEST, "--kind", kind,
                      "--tool-version", ", ".join(f"{k} {versions[k]}" for k in tools),
                      "--timeout", "1800", "--", *argv)
        receipts[receipt["receipt"]] = receipt["sha256"]
    matrix_path = project / "parity-matrix.json"
    matrix = json.loads(matrix_path.read_bytes())
    row, = (r for r in matrix["entries"] if r["feature_id"] == fid and r["platform"] == "backend")
    report = "reports/catalog-review.json"
    row.update(status="implemented", target_commit=git(host, "rev-parse", "HEAD"), tests=[TEST],
               evidence=list(receipts), review=report)
    write(matrix_path, matrix)
    write(project / report, dict(schema_version=1, feature_id=fid, platform="backend", source_commit=row["source_commit"],
          target_commit=row["target_commit"], task_id=task["id"],
          task_sha256=hashlib.sha256((json.dumps(task, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode()).hexdigest(),
          specification_sha256=checksum(spec), evidence_sha256=receipts, implementer="Catalog fixture engineer",
          decision="pending", code_reviewer=None, specification_reviewer=None, findings=[]))
    print(json.dumps(dict(studio_revision=revision, status=cli(host, "status"), review=report,
                          cases=[case[0] for case in EXPECTED], toolchain=versions), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare").add_argument("new_host", type=Path)
    commands.add_parser("check").add_argument("kind", choices=("baseline", "target"))
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.new_host.absolute())
    else:
        check(Path.cwd(), args.kind)
