"""Local check receipts, independent review records and fail-closed release accounting."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

from record_schema import check
from record_io import (PROJECT, V, commit, digest, doc, git, head, identifier, integrated_commit,
                       object_list, packed, read, relative, require, save, strings)

STATUSES = {"not_started", "specified", "baseline_verified", "implemented", "blocked", "failed", "verified", "not_applicable"}
BLOCKING = {"critical", "high"}


def receipt_name(feature, platform, test, kind):
    for value in (feature, platform, test):
        identifier(value, "evidence ID")
    require(kind in {"baseline", "target"}, "Unknown evidence kind")
    return f"reports/evidence/{feature}/{platform}/{kind}-{test}.json"


def clean_at(root, ref):
    paths = (".", ":(exclude)migration-project")
    changed = git(root, "diff", "--name-only", "-z", ref, "--", *paths)
    unknown = git(root, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
    require(not changed and not unknown, f"Application files differ from {ref}. Commit or isolate the tested tree.")


def scoped_index(root):
    data = read(root, "inventory/features.json")
    items = {}
    for f in object_list(data, "features"):
        ident = identifier(f.get("feature_id"), "feature ID")
        require(ident not in items, f"Duplicate feature {ident}")
        platforms = strings(f, "platforms")
        require(len(set(platforms)) == len(platforms), f"Duplicate platforms in {ident}")
        for p in platforms:
            identifier(p, "platform")
        require(doc(root, f.get("specification")).is_file(), f"Missing specification for {ident}")
        relative(f.get("source_path"))
        items[ident] = f
    return data, items


def capture(args, root):
    source = read(root, "baseline.json").get("source_commit")
    require(source, "Freeze the baseline before collecting evidence")
    commit(root, source)
    index, features = scoped_index(root)
    require(args.feature in features and args.platform in features[args.feature]["platforms"], "Unknown feature/platform")
    name = receipt_name(args.feature, args.platform, args.test, args.kind)
    sha = source if args.kind == "baseline" else integrated_commit(root)
    clean_at(root, sha)
    argv = args.argv
    require(argv and all(isinstance(v, str) and v for v in argv), "Supply the explicit test command after --")
    require(args.tool_version.strip() and 0 < args.timeout <= 3600, "Supply a tool version and a timeout of 1 to 3600 seconds")
    output_hash = hashlib.sha256()
    with tempfile.TemporaryFile() as log:
        try:
            # F-3: run in its own process group so a timeout (or a leftover test server) cannot outlive the check.
            proc = subprocess.Popen(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=(os.name == "posix"))
            try:
                code = proc.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                code = 124
            finally:
                if os.name == "posix":
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    proc.kill()
                proc.wait()
        except OSError:
            code = 127
        length = log.tell()
        log.seek(0)
        for chunk in iter(lambda: log.read(65536), b""):
            output_hash.update(chunk)
    receipt = {"schema_version": V, "feature_id": args.feature, "platform": args.platform, "kind": args.kind,
               "test_id": args.test, "source_commit": source, "tested_commit": sha, "argv": argv,
               "tool_version": args.tool_version, "exit_code": code, "output_sha256": output_hash.hexdigest(),
               "output_bytes": length, "timestamp": datetime.now(timezone.utc).isoformat(),
               "retention": "Sanitized receipt retained with project records. Raw command output discarded."}
    try:
        clean_at(root, sha)
    except ValueError:
        receipt["invalidated"] = "Application changed during the command"
        save(root, name, receipt)
        raise
    save(root, name, receipt)
    require(code == 0, f"Check exited {code}. Failure recorded in {name}")
    return {"receipt": name, "sha256": digest(doc(root, name)), "exit_code": code, "tested_commit": sha}


OWNER_SIGNERS = "migration-project/owner/allowed_signers"


def _git_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _file_at(root, commit, path):
    p = subprocess.run(["git", "-C", str(root), "show", f"{commit}:{path}"], capture_output=True, env=_git_env())
    return p.stdout if p.returncode == 0 else None


def _signed_by(root, commit, signers):
    """True if `commit` carries a valid SSH signature from a key listed in `signers` (allowed-signers format)."""
    with tempfile.NamedTemporaryFile() as allowed:
        allowed.write(signers)
        allowed.flush()
        p = subprocess.run(["git", "-C", str(root), "-c", f"gpg.ssh.allowedSignersFile={allowed.name}",
                            "verify-commit", commit], capture_output=True, env=_git_env(), timeout=60)
    return p.returncode == 0


def trusted_signers(root):
    """P-7 / RT-S9: the owner's signing keys. The list is trusted on its first commit, which must be signed by a key it
    contains; every later change must be signed by a key the previous version already trusted."""
    history = git(root, "log", "--format=%H", "--reverse", "--full-history", "--", OWNER_SIGNERS).decode().split()
    require(history, f"No owner signing keys: commit {OWNER_SIGNERS} signed with your own SSH key "
                     "(see docs/SECURITY.md, 'Owner approvals')")
    previous = None
    for commit in history:
        current = _file_at(root, commit, OWNER_SIGNERS)
        require(current, f"{OWNER_SIGNERS} was removed in {commit[:12]}")
        trusted = current if previous is None else previous
        require(_signed_by(root, commit, trusted),
                f"The change to {OWNER_SIGNERS} in {commit[:12]} is not signed by an already trusted owner key")
        previous = current
    return previous


def owner_signed(root, ref):
    """An owner decision counts only when committed, unchanged, in a commit signed by a trusted owner key."""
    path = f"{PROJECT}/{ref}"
    require(not git(root, "status", "--porcelain", "--", path).strip(),
            f"Owner decision {ref} has uncommitted changes; the owner must commit it signed")
    last = git(root, "log", "-1", "--format=%H", "--", path).decode().strip()
    require(last, f"Owner decision {ref} is not committed; the owner must commit it signed")
    trusted_signers(root)
    signers = _file_at(root, last, OWNER_SIGNERS)
    require(signers and _signed_by(root, last, signers),
            f"Owner decision {ref} must be committed in a commit signed with a key in {OWNER_SIGNERS}")


def decision(root, ref, kind, row=None, integrated=None):
    require(isinstance(ref, str) and ref.startswith("decisions/"), "A recorded owner decision is required")
    relative(ref)
    owner_signed(root, ref)
    d = read(root, ref)
    require(d.get("decision") == "approved" and d.get("kind") == kind and
            all(isinstance(d.get(k), str) and d[k].strip() for k in ("owner", "rationale", "residual_risk")),
            f"Incomplete owner approval in {ref}")
    if row:
        for k in ("source_commit", "feature_id", "platform"):
            require(d.get(k) == row[k], f"Decision {ref} does not cover {k}")
    if integrated is not None:
        require(d.get("target_commit") == integrated, f"Stale decision {ref}")
    return d


def findings(report):
    for finding in object_list(report, "findings"):
        require(finding.get("severity") in {"critical", "high", "medium", "low", "info"} and
                finding.get("state") in {"open", "resolved"}, "Unknown finding classification")
        require(finding["severity"] not in BLOCKING or finding["state"] == "resolved",
                "Outstanding critical/high finding")


def checked_receipts(root, row, kind, tested):
    hashes = {}
    commands = set()
    tests = strings(row, "tests")
    require(len(set(tests)) == len(tests), "Duplicate test IDs")
    for test in tests:
        name = receipt_name(row["feature_id"], row["platform"], test, kind)
        require(name in row["evidence"], f"Missing evidence reference {name}")
        receipt = read(root, name)
        check("evidence", receipt)
        for key in ("feature_id", "platform", "source_commit"):
            require(receipt.get(key) == row[key], f"Mismatched {key} in {name}")
        require(receipt.get("kind") == kind and receipt.get("test_id") == test and
                receipt.get("tested_commit") == tested, f"Stale or unrelated receipt {name}")
        require(type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0 and
                "invalidated" not in receipt, f"Failing check in {name}")
        commands.add(tuple(strings(receipt, "argv")))
        require(receipt.get("tool_version") and receipt.get("retention") and
                re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("output_sha256"))), f"Incomplete receipt {name}")
        hashes[name] = digest(doc(root, name))
    return hashes, commands


def orca_acceptance(root, task_id):
    """The director's acceptance entry for a task, from the shared runtime journal in the Git common directory."""
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip())
    path = common / "rust-migration-studio" / "worktree.json"
    if path.is_symlink() or not path.is_file():
        return None
    try:
        value = json.loads(path.read_bytes())
    except ValueError:
        return None
    journal = value.get("journal") if isinstance(value, dict) else None
    accepted = journal.get("accepted") if isinstance(journal, dict) else None
    return accepted.get(task_id) if isinstance(accepted, dict) else None


def review(root, row, feature, sha, tasks):
    require(row.get("target_commit") == sha, f"Stale target commit for {row['feature_id']}")
    clean_at(root, sha)
    evidence, _ = checked_receipts(root, row, "baseline", row["source_commit"])
    target_hashes, target_commands = checked_receipts(root, row, "target", sha)
    evidence.update(target_hashes)
    require(set(row["evidence"]) == set(evidence), "Evidence must match the applicable test list")
    ref = row.get("review")
    require(isinstance(ref, str) and ref.startswith("reports/"), "Missing independent review")
    report = read(root, ref)
    check("review", report)
    for key in ("feature_id", "platform", "source_commit", "target_commit"):
        require(report.get(key) == row[key], f"Review {ref} does not match {key}")
    task = tasks.get(report.get("task_id"))
    require(task and row["feature_id"] in task["feature_ids"], "Review references an unrelated task")
    require(report["task_sha256"] == hashlib.sha256(packed(task)).hexdigest(),
            "Review does not cover the current task contract")
    required_commands = {tuple(check["argv"]) for check in task["verification"]}
    require(required_commands <= target_commands, "Target evidence is missing task verification commands")
    require(report.get("decision") == "accepted" and report.get("evidence_sha256") == evidence and
            report.get("specification_sha256") == digest(doc(root, row["specification"])), "Review is stale or incomplete")
    for key in ("implementer", "specification_reviewer", "code_reviewer"):
        require(isinstance(report.get(key), str) and report[key].strip(), f"Missing {key}")
    # RT-S7: the names in review.json are self-declared. Only the director's Orca-verified acceptance of the task
    # (`migration.py accept`, which checks the dispatches in Orca) makes them count.
    accepted = orca_acceptance(root, report["task_id"])
    require(isinstance(accepted, dict) and accepted.get("implementer_dispatch") and accepted.get("review_dispatch"),
            f"Review {ref} has no Orca-verified acceptance for {report['task_id']} (run migration.py accept); "
            "self-declared reviewers do not count")
    require(report["implementer"] == accepted["implementer_dispatch"],
            f"Review {ref} names an implementer other than the dispatch Orca recorded for {report['task_id']}")
    require(accepted["review_dispatch"] in {report["specification_reviewer"], report["code_reviewer"]},
            f"Review {ref} does not name the Orca-verified QA reviewer dispatch {accepted['review_dispatch']}")
    implementer = report["implementer"].casefold().strip()
    reviewers = {report[k].casefold().strip() for k in ("specification_reviewer", "code_reviewer")}
    require(implementer not in reviewers, "The implementer cannot independently accept the change")
    sensitive = feature.get("requires_security_review", False) or re.search(
        r"auth|login|session|token|password|admin|payment|role|permission|database|schema|migration",
        feature.get("label", "") + " " + feature.get("source_path", ""), re.I)
    if sensitive:
        security = report.get("security_reviewer")
        require(isinstance(security, str) and security.strip() and
                security.casefold().strip() not in reviewers | {implementer}, "Separate security review required")
    findings(report)


def summary(root, tasks):
    index, features = scoped_index(root)
    baseline = read(root, "baseline.json")
    matrix = read(root, "parity-matrix.json")
    rows = object_list(matrix, "entries")
    expected = {(ident, p) for ident, f in features.items() for p in f["platforms"]}
    sha = integrated_commit(root) if rows else None
    source = index.get("source_commit")
    if source:
        from record_discovery import inventory
        original = inventory(root, source)["features"]
        for original_feature in original:
            ident = original_feature["feature_id"]
            require(ident in features and original_feature["source_path"] == features[ident]["source_path"]
                    and set(original_feature["platforms"]) <= set(features[ident]["platforms"]),
                    f"Source-pinned feature/platform removed or reassigned: {ident}")
    frozen = baseline.get("source_commit")
    if frozen:
        require(frozen == source, "Source baseline and inventory disagree")
        pinned = baseline.get("required_pairs")
        require(isinstance(pinned, list) and all(isinstance(p, list) and len(p) == 2 and
                all(isinstance(v, str) for v in p) for p in pinned), "Invalid baseline scope")
        require(set(map(tuple, pinned)) <= expected, "Baseline feature/platform removed from inventory")
    found = set()
    counts = dict.fromkeys(STATUSES, 0)
    for row in rows:
        ident = identifier(row.get("feature_id"), "feature ID")
        platform_name = identifier(row.get("platform"), "platform")
        key = (ident, platform_name)
        require(key in expected and key not in found, f"Unexpected or duplicate pair {key}")
        found.add(key)
        status = row.get("status")
        require(isinstance(status, str) and status in STATUSES and type(row.get("required")) is bool, "Invalid parity row")
        require(row.get("source_commit") == source and row.get("specification") == features[ident]["specification"],
                f"Missing source provenance for {key}")
        require(isinstance(row.get("evidence"), list) and isinstance(row.get("approved_deviations"), list),
                f"Missing evidence/deviation lists for {key}")
        for ref in row["approved_deviations"]:
            decision(root, ref, "deviation", row, sha)
        if status == "not_applicable" or not row["required"]:
            require(status == "not_applicable", f"Unapproved scope reduction for {key}")
            decision(root, row.get("exclusion"), "exclude", row, sha)
        if status == "blocked":
            require(isinstance(row.get("blocker"), str) and row["blocker"].strip(), "Blocked row needs a reason")
        if status in {"verified", "baseline_verified"}:
            require(frozen, "Missing frozen source baseline")
            if status == "verified":
                review(root, row, features[ident], sha, tasks)
            else:
                checked_receipts(root, row, "baseline", source)
        counts[status] += 1
    require(found == expected, f"Missing required feature/platform pairs: {sorted(expected - found)}")
    return {"schema_version": V, "integrated_commit": sha, "source_commit": source, "required": len(expected), "verified": counts["verified"],
            "blocked": counts["blocked"], "approved_exclusions": counts["not_applicable"], "counts": counts,
            "progress": f"{counts['verified']}/{len(expected)}", "discovery_unknowns": len(index.get("unknowns", []))}


def check_release(root, state):
    require(state["required"] and state["verified"] + state["approved_exclusions"] == state["required"],
            f"Release blocked: {state['progress']} verified, {state['approved_exclusions']} approved exclusions")
    sha = state["integrated_commit"]
    clean_at(root, sha)
    ready = read(root, "release/readiness.json")
    require(ready.get("target_commit") == sha, "Missing release readiness review for the integrated commit")
    findings(ready)
    approval = decision(root, ready.get("owner_decision"), "release-readiness", integrated=sha)
    require(approval.get("readiness_sha256") == readiness_digest(ready), "Owner approval does not cover current readiness")
    for gate in ("backup", "rollback"):
        value = ready.get(gate)
        require(isinstance(value, dict), f"Missing {gate} status")
        if value.get("status") == "not_applicable":
            require(isinstance(value.get("reason"), str) and value["reason"].strip(), f"Justify {gate} exclusion")
        else:
            ref = value.get("evidence")
            require(value.get("status") == "rehearsed" and isinstance(ref, str) and ref.startswith("reports/") and
                    doc(root, ref).is_file() and digest(doc(root, ref)) == value.get("sha256"), f"Missing {gate} rehearsal evidence")
            drill = read(root, ref)
            require(drill.get("kind") == gate + "-rehearsal" and drill.get("target_commit") == sha and
                    type(drill.get("exit_code")) is int and drill["exit_code"] == 0 and
                    all(isinstance(drill.get(k), str) and drill[k].strip() for k in ("observed", "reviewer", "tool_version")),
                    f"Stale, unrelated or failed {gate} rehearsal")
            strings(drill, "argv")
    red_team(root, ready.get("red_team"), sha)
    require(ready.get("discovery_reviewed") is True and ready.get("compatibility_reviewed") is True,
            "Release requires review of inventory unknowns and installed-client compatibility")
    return {**state, "release_ready": True, "scope": "readiness only"}


def red_team(root, value, sha):
    """The red team attacked the integrated commit, every exploit test now fails to break it, and no
    critical/high finding is open. Only an owner-approved readiness review may waive it, with a reason."""
    require(isinstance(value, dict), "Missing red-team campaign status for the integrated commit")
    if value.get("status") == "not_applicable":
        require(isinstance(value.get("reason"), str) and value["reason"].strip(), "Justify the red-team exclusion")
        return
    ref = value.get("evidence")
    require(value.get("status") == "campaign_complete" and isinstance(ref, str) and ref.startswith("reports/") and
            doc(root, ref).is_file() and digest(doc(root, ref)) == value.get("sha256"),
            "Missing red-team campaign evidence for the integrated commit")
    campaign = read(root, ref)
    require(campaign.get("kind") == "red-team-campaign" and campaign.get("target_commit") == sha and
            type(campaign.get("exit_code")) is int and campaign["exit_code"] == 0 and
            all(isinstance(campaign.get(k), str) and campaign[k].strip() for k in ("attacker", "tool_version")),
            "Stale, unrelated or failed red-team campaign (an exploit test must not succeed at the integrated commit)")
    strings(campaign, "argv")
    strings(campaign, "scope")
    findings(campaign)
    for finding in campaign["findings"]:
        if finding["state"] == "resolved":
            require(isinstance(finding.get("exploit_test"), str) and finding["exploit_test"].strip(),
                    "A resolved red-team finding must keep its exploit test as a regression test")
            # F-6: the regression test must exist in the integrated commit, not only be named.
            try:
                path = relative(finding["exploit_test"].rstrip("/"))
                git(root, "cat-file", "-e", f"{sha}:{path}")
            except ValueError as error:
                raise ValueError(f"The exploit test {finding['exploit_test']!r} of {finding.get('id')} "
                                 f"is not in the integrated commit {sha[:12]}") from error


def readiness_digest(ready):
    # Bind the owner decision to the exact operations review without a hash cycle.
    return hashlib.sha256(packed(ready)).hexdigest()
