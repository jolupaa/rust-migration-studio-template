#!/usr/bin/env python3
"""Rust Migration Studio management CLI. Standard library only.

Template checkout:  install <host> [--apply], update <host> [--apply]
Installed host:     doctor, setup, validate, start, status, resume, dispatch, accept,
                    discover, baseline, plan, evidence, release-gate, pack, test, eval
Every command prints JSON and exits nonzero on failure.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import capabilities  # noqa: E402
import catalog  # noqa: E402
import distribution  # noqa: E402
import records  # noqa: E402
import runtime  # noqa: E402
from record_io import safe as record_safe  # noqa: E402

STUDIO = SCRIPTS.parents[1]


def project_root():
    """The Git root enclosing the working directory, resolved without following a symlinked root."""
    result = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if result.returncode:
        raise ValueError("Run this command inside the Git repository where the studio is installed.")
    root = Path(result.stdout.strip())
    if root.resolve() != root:
        raise ValueError("Open the repository through its real path, not a symlink.")
    return root


def evals_dir(root):
    if root != STUDIO:
        raise ValueError("Run eval with the CLI belonging to the current Git checkout.")
    manifest_path = runtime.safe(root, distribution.MANIFEST)
    if manifest_path.is_file():
        manifest = distribution.parse_manifest(manifest_path.read_bytes())
        prefix = ".migration/evals/"
        files = {name: sha for name, sha in manifest["files"].items() if name.startswith(prefix)}
        if prefix + "runner/evaluate.py" not in files:
            raise ValueError("The installation manifest has no evaluation runner.")
        for name, expected in files.items():
            path = runtime.safe(root, name)
            if not path.is_file() or distribution.digest(path.read_bytes()) != expected:
                raise ValueError(f"Installed evaluation file is missing or modified: {name}")
        return root / ".migration/evals"
    if (root / ".migration/VERSION").exists():
        raise ValueError("The installed evaluation suite requires its distribution manifest.")
    runner = runtime.safe(root, "evals/runner/evaluate.py")
    if not runner.is_file():
        raise ValueError("The evaluation suite is missing from the template.")
    return runner.parent.parent


def cmd_deploy(args, root):
    # F-9: accept the documented `../existing-app` form. abspath normalizes `..` lexically and does not follow
    # symlinks, so a symlinked host is still refused by distribution.check_root; the preview shows the real path.
    host = Path(os.path.abspath(os.path.expanduser(args.host)))
    return distribution.deploy(STUDIO, host, args.command, args.apply,
                               records.seed_files())


def cmd_doctor(args, root):
    report = capabilities.doctor(args, root)
    report["exit_code"] = 1 if report["missing_required"] else 0
    return report


def cmd_setup(args, root):
    """Create missing host records and local directories, then validate offline. Never downloads implicitly."""
    created = []
    for name, data in sorted(records.seed_files().items()):
        path = record_safe(root, name)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            catalog.create_once(path, data)
            created.append(name)
    local = runtime.safe(root, ".migration/local")
    local.mkdir(parents=True, exist_ok=True)
    report = cmd_validate(argparse.Namespace(online=False), root)
    packs = report["catalog"]["optional_packs"]
    report.update(created=created, downloads="skipped" if args.skip_downloads else "none requested",
                  optional_packs=packs)
    if packs and not args.skip_downloads:
        report["note"] = ("Optional external skill packs are never fetched implicitly. Preview one with "
                          "'pack <id>' and install it with 'pack <id> --apply' after reviewing its license.")
    return report


def cmd_validate(args, root):
    return {"configuration": runtime.validate(root, online=args.online),
            "catalog": catalog.validate(root), "records": records.validate(root)}


def cmd_start(args, root):
    return runtime.start(args, root)


def cmd_status(args, root):
    report = records.status(args, root) if record_safe(root, "migration-project").exists() else {"records": "not installed"}
    journal = runtime.state_for(root)
    report["run"] = {"run_id": journal.get("run_id"), "director": journal.get("director"),
                     "pending": journal.get("pending"), "accepted": sorted(journal.get("accepted", {}))}
    return report


def cmd_resume(args, root):
    return runtime.resume(root, adopt=args.adopt)


def cmd_dispatch(args, root):
    return runtime.dispatch_task(root, args.task)


def cmd_accept(args, root):
    return runtime.accept(root, args.task, args.report)


def cmd_pack(args, root):
    return catalog.prepare_pack(root, STUDIO, args.pack, args.apply)


def cmd_test(args, root):
    tests = runtime.safe(root, ".migration/tests")
    result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(tests), *(["-v"] if args.verbose else [])],
                            cwd=root, capture_output=True, text=True)
    tail = result.stderr.strip().splitlines()[-3:]
    return {"suite": str(tests.relative_to(root)), "summary": tail, "exit_code": result.returncode,
            **({"output": result.stderr} if result.returncode or args.verbose else {})}


def cmd_eval(args, root):
    runner = evals_dir(root) / "runner/evaluate.py"
    argv = [sys.executable, "-I", str(runner), *args.rest]
    result = subprocess.run(argv, cwd=root, capture_output=True, text=True)
    try:
        report = json.loads(result.stdout)
    except ValueError:
        if result.returncode == 0:
            raise ValueError("The evaluator returned success without a JSON report.") from None
        report = None
    if result.returncode == 0 and not isinstance(report, dict):
        raise ValueError("The evaluator returned an invalid report.")
    return {"runner": str(runner), "report": report, "stderr": result.stderr.strip() or None,
            "exit_code": result.returncode}


class JsonArgumentParser(argparse.ArgumentParser):
    """F-9: usage errors are reported as JSON on stderr (exit 2), like every other failure."""

    def error(self, message):
        print(json.dumps({"ok": False, "error": message, "usage": self.format_usage().strip()}, indent=2),
              file=sys.stderr)
        sys.exit(2)


def parser():
    top = JsonArgumentParser(prog="migration.py", description=__doc__,
                             formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = top.add_subparsers(dest="name", required=True)
    for name in ("install", "update"):
        command = sub.add_parser(name, help=f"Preview or apply a studio {name} into a host repository")
        command.add_argument("host")
        command.add_argument("--apply", action="store_true", help="Apply the previewed changes")
        command.add_argument("--skip-downloads", action="store_true",
                             help="Accepted for offline installs; the installer never downloads")
        command.set_defaults(func=cmd_deploy, command=name, needs_root=False)
    command = sub.add_parser("doctor", help="Report tools by scope; missing tools block only their scope")
    command.add_argument("--scope", action="append", choices=sorted(capabilities.SCOPES))
    command.set_defaults(func=cmd_doctor)
    command = sub.add_parser("setup", help="Seed missing host records and validate offline")
    command.add_argument("--skip-downloads", action="store_true")
    command.set_defaults(func=cmd_setup)
    command = sub.add_parser("validate", help="Validate configuration, skills and records")
    command.add_argument("--online", action="store_true", help="Also check models and efforts with Orca and the clients")
    command.set_defaults(func=cmd_validate)
    command = sub.add_parser("start", help="Launch or attach the Migration Director")
    command.add_argument("--here", action="store_true", help="Bind the Run to the current Orca agent session")
    command.set_defaults(func=cmd_start)
    command = sub.add_parser("resume", help="Reconcile the journal with live Orca, Git and evidence")
    command.add_argument("--adopt", action="store_true",
                         help="Take over a Run whose recorded director session is no longer active")
    command.set_defaults(func=cmd_resume)
    command = sub.add_parser("dispatch", help="Register the task graph and start one scoped worker")
    command.add_argument("task")
    command.set_defaults(func=cmd_dispatch)
    command = sub.add_parser("accept", help="Record an independent acceptance report for a completed task")
    command.add_argument("task")
    command.add_argument("report", help="Repository-relative path of the acceptance JSON")
    command.set_defaults(func=cmd_accept)
    command = sub.add_parser("pack", help="Preview or install a pinned optional external skill pack")
    command.add_argument("pack")
    command.add_argument("--apply", action="store_true")
    command.set_defaults(func=cmd_pack)
    command = sub.add_parser("test", help="Run the studio's own test suite")
    command.add_argument("-v", "--verbose", action="store_true")
    command.set_defaults(func=cmd_test)
    command = sub.add_parser("eval", help="Run the evaluation suite (pass --offline, or --live with budget flags)")
    command.set_defaults(func=cmd_eval, passthrough=True)
    records.register(sub)
    sub.choices["status"].set_defaults(func=cmd_status)
    return top


def main(argv=None):
    top = parser()
    args, extra = top.parse_known_args(argv)
    if getattr(args, "passthrough", False):
        args.rest = extra
    elif extra:
        top.error("unrecognized arguments: " + " ".join(extra))
    try:
        root = project_root() if getattr(args, "needs_root", True) else None
        result = args.func(args, root)
    except (ValueError, OSError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, indent=2), file=sys.stderr)
        return 1
    exit_code = int(result.get("exit_code", 0)) if isinstance(result, dict) else 0
    print(json.dumps({"ok": exit_code == 0, "result": result}, indent=2, default=str),
          file=sys.stderr if exit_code else sys.stdout)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
