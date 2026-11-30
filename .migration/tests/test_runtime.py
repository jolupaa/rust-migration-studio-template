import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / ".migration/scripts"))
import runtime


class OrcaDouble:
    def __init__(self, root):
        self.root = root
        self.runs = []
        self.tasks = []
        self.workers = []
        self.bound = None
        self.fail_after_create = False
        self.inbox = []
        self.starts = 0
        self.agents = [{"orcaSessionId":"fixture-director","worktreeId":"fixture-worktree",
                        "agent":"codex","kind":"chat"}]

    def __call__(self, root, group, verb, *args):
        def flag(key):
            return args[args.index(key) + 1]
        if verb == "inbox":
            return {"messages": list(self.inbox), "count": len(self.inbox)}
        if (group, verb) == ("agent", "list"):
            return {"agents": self.agents, "truncated": False}
        if (group, verb) == ("worktree", "current"):
            return {"worktree": {"id": "fixture-worktree", "path": str(root), "repoId": "fixture", "hostId":"local"}}
        if verb == "run-list":
            return {"runs":self.runs}
        if verb == "run-current":
            return {"run": {"id": self.bound} if self.bound else None}
        if verb == "run-use":
            self.bound = flag("--id")
            return {"runId": self.bound}
        if verb == "run-create":
            self.bound = "run_f1"
            self.runs.append({"id":self.bound,"objective":flag("--objective")})
            if self.fail_after_create:
                raise RuntimeError("lost receipt")
            return {"run":self.runs[-1]}
        if verb == "run-show":
            return {"run":next(row for row in self.runs if row["id"]==flag("--id"))}
        if verb == "task-list":
            return {"tasks":self.tasks}
        if verb == "worker-list":
            return {"workers": self.workers, "page":{"hasMore":False}}
        if verb == "task-create":
            new = {"id":f"task_{len(self.tasks)+1}", "task_title":flag("--task-title"),
                   "spec":Path(flag("--spec-file")).read_text(),"status":"ready",
                   "deps":flag("--deps")}
            self.tasks.append(new)
            return {"task":new}
        if verb == "worker-start":
            self.starts += 1
            assert flag("--worktree") == "new-child"
            assert flag("--setup") == "skip"
            assert flag("--base-branch") == git(root,"rev-parse","HEAD")
            new = {"taskId":flag("--task"),"dispatchId":"ctx_new","terminalState":"active",
                   "workerState":"ready","dispatchStatus":"dispatched","resource":{}}
            self.workers.append(new)
            return new
        raise AssertionError((group,verb,args))


def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True,stderr=subprocess.DEVNULL).strip()


class Fixture(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        (self.root/".migration").mkdir()
        for file in ("team.yaml","settings.yaml"):
            shutil.copy(SOURCE/".migration"/file,self.root/".migration"/file)
        (self.root/".gitignore").write_text("/.migration/state/\n/.migration/local/\n")
        git(self.root,"init")
        git(self.root,"add",".")
        git(self.root,"-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-m","fixture")
        self.sha = git(self.root,"rev-parse","HEAD")
        self.api = OrcaDouble(self.root)
        self.stack.enter_context(patch("runtime.orca",self.api))
        self.stack.enter_context(patch.dict(os.environ,{"ORCA_AGENT_SESSION_ID":"fixture-director"}))
        self.stack.enter_context(patch("runtime.validate",return_value={
            "roles":{"director":{"provider":"codex","model":"test","effort":"high"},
                     "rust":{"provider":"codex","model":"test","effort":"medium"}},
            "settings":{"max_workers":3}}))
        self.contracts = []
        self.stack.enter_context(patch("runtime.contracts",return_value=self.contracts))

    def contract(self, task, paths, deps=()):
        self.contracts.append({"id":task,"role":"rust","authorized_paths":paths,
                               "dependencies":list(deps),"base_commit":self.sha,
                               "source_commit":self.sha,"approval_required":False,
                               "read_only_references":[],"skills":[]})


class RuntimeTests(Fixture):
    def test_recover_lost_run_receipt(self):
        self.api.fail_after_create = True
        with self.assertRaisesRegex(RuntimeError,"lost receipt"):
            runtime.start_here(self.root)
        self.assertEqual(runtime.start_here(self.root)["run_id"],"run_f1")
        self.assertEqual(len(self.api.runs),1)

    def test_unknown_mutation_is_not_repeated(self):
        self.api.fail_after_create = True
        with self.assertRaises(RuntimeError):
            runtime.start_here(self.root)
        self.api.runs.clear()
        self.api.bound = None
        with self.assertRaisesRegex(ValueError,"unconfirmed|uncertain|receipt"):
            runtime.start_here(self.root)
        self.assertEqual(self.api.runs,[])

    def test_overlap_dependencies_and_repeated_starts(self):
        self.contract("A",["backend/src/**"])
        self.contract("B",["backend/src/auth.rs"])
        self.contract("C",["client/**"],["A"])
        runtime.start_here(self.root)
        runtime.dispatch_task(self.root,"A")
        with self.assertRaisesRegex(ValueError,"overlap"):
            runtime.dispatch_task(self.root,"B")
        with self.assertRaisesRegex(ValueError,"already|attempt"):
            runtime.dispatch_task(self.root,"A")
        with self.assertRaisesRegex(ValueError,"prerequisite|dependency"):
            runtime.dispatch_task(self.root,"C")
        self.assertEqual(self.api.starts,1)

    def test_unrelated_current_run_survives_start(self):
        self.api.bound = "another-run"
        with self.assertRaisesRegex(ValueError, "different Run"):
            runtime.start_here(self.root)
        self.assertEqual(self.api.runs, [])
        self.assertEqual(self.api.bound, "another-run")

    def test_committed_project_records_can_advance_the_worktree_base(self):
        self.contract("A", ["backend/**"])
        records = self.root / "migration-project"
        records.mkdir()
        (records / "brief.md").write_text("Agreed fixture scope.")
        git(self.root, "add", "migration-project")
        git(self.root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "Document the agreed scope")
        runtime.start_here(self.root)
        self.assertEqual(runtime.dispatch_task(self.root, "A")["task_id"], "task_1")

    def test_linked_worktree_cannot_start_a_second_director(self):
        runtime.start_here(self.root)
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory())
        linked = Path(tmp) / "linked"
        git(self.root, "worktree", "add", "--detach", str(linked), "HEAD")
        with patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID":"second-director"}):
            self.api.agents.append({"orcaSessionId":"second-director","worktreeId":"fixture-worktree",
                                    "agent":"codex","kind":"chat","state":"working"})
            with self.assertRaisesRegex(ValueError, "worktree"):
                runtime.start_here(linked)
        self.assertEqual(len(self.api.runs), 1)

    def test_commit_drift_prevents_dispatch(self):
        self.contract("A",["backend/**"])
        self.contracts[0]["base_commit"] = "0"*40
        runtime.start_here(self.root)
        with self.assertRaisesRegex(ValueError,"base"):
            runtime.dispatch_task(self.root,"A")
        self.assertEqual(self.api.starts,0)

    def test_uncertain_worker_consumes_capacity(self):
        self.contract("A",["backend/**"])
        runtime.start_here(self.root)
        self.api.workers.append({"taskId":"untracked","dispatchId":"ctx_x","workerState":"lost",
                                 "dispatchStatus":"dispatched","terminalState":"retained"})
        with self.assertRaisesRegex(ValueError,"unknown|unmanaged|scope"):
            runtime.dispatch_task(self.root,"A")

    def test_director_outside_workspace_is_refused(self):
        self.api.agents[0]["worktreeId"] = "another-worktree"
        with self.assertRaisesRegex(ValueError,"could not be confirmed"):
            runtime.start_here(self.root)
        self.assertEqual(self.api.runs,[])

    def test_director_provider_mismatch_is_refused(self):
        self.api.agents[0]["agent"] = "claude"
        with self.assertRaisesRegex(ValueError,"uses claude"):
            runtime.start_here(self.root)
        self.assertEqual(self.api.runs,[])

    def test_state_symlink_refused(self):
        other=self.root/"other"
        other.mkdir()
        (self.root/".migration/state").symlink_to(other,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"symlink"):
            runtime.start_here(self.root)
        self.assertEqual(list(other.iterdir()),[])


class ResumeTests(Fixture):
    def rows(self, report):
        return {row["id"]: row for row in report["tasks"]}

    def test_resume_reports_worker_results_the_director_was_not_woken_for(self):
        """F-11 (live smoke test, Orca 1.4.278): an idle chat director was not woken by worker_done. resume must show
        unread worker reports in the coordinator mailbox and say how to continue."""
        self.contract("A",["backend/**"])
        runtime.start_here(self.root)
        self.api.inbox = [{"id":"msg_1","type":"worker_done","subject":"A characterized: 30/30 pass","read":0},
                          {"id":"msg_2","type":"worker_done","subject":"already handled","read":1},
                          {"id":"msg_3","type":"status","subject":"not a report","read":0}]
        report = runtime.resume(self.root)
        self.assertEqual(report["worker_reports_waiting"], [{"id":"msg_1","subject":"A characterized: 30/30 pass"}])
        self.assertTrue(any("worker report" in action for action in report["actions"]))
        self.api.inbox = []
        self.assertEqual(runtime.resume(self.root)["worker_reports_waiting"], [])

    def test_resume_without_run_changes_nothing(self):
        report = runtime.resume(self.root)
        self.assertIsNone(report["run_id"])
        self.assertIn("start", report["actions"][0])
        self.assertEqual(self.api.runs, [])

    def test_lost_worker_is_never_reported_complete(self):
        self.contract("A",["backend/**"])
        runtime.start_here(self.root)
        runtime.dispatch_task(self.root,"A")
        self.api.tasks[0]["status"] = "completed"
        self.api.workers[0].update(workerState="lost", terminalState="retained")
        row = self.rows(runtime.resume(self.root))["A"]
        self.assertEqual(row["worker"], "lost")
        self.assertEqual(row["state"], "needs_acceptance")
        self.assertNotIn(row["state"], {"accepted","integrated","verified"})

    def test_unregistered_drifted_and_unmanaged_work_is_reported(self):
        self.contract("A",["backend/**"])
        self.contracts[0]["base_commit"] = "0"*40
        runtime.start_here(self.root)
        self.api.workers.append({"taskId":"foreign","dispatchId":"ctx_f","workerState":"ready",
                                 "dispatchStatus":"dispatched","terminalState":"active"})
        report = runtime.resume(self.root)
        row = self.rows(report)["A"]
        self.assertEqual(row["state"], "unregistered")
        self.assertTrue(row["base_drift"])
        self.assertEqual([w["dispatchId"] for w in report["unmanaged_workers"]], ["ctx_f"])
        self.assertEqual(self.api.starts, 0)

    def test_pending_task_receipt_is_reconciled(self):
        self.contract("A",["backend/**"])
        runtime.start_here(self.root)
        runtime.dispatch_task(self.root,"A")
        state = runtime.state_for(self.root)
        text = self.api.tasks[0]["spec"]
        state["pending"] = {"kind":"task","key":"A","spec":runtime.digest(text)}
        runtime.save(self.root,state)
        report = runtime.resume(self.root)
        self.assertIsNone(report["pending"])
        self.assertIsNone(runtime.state_for(self.root)["pending"])

    def test_recover_run_after_owning_worktree_is_removed(self):
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory())
        original = Path(tmp) / "original"
        git(self.root, "worktree", "add", "--detach", str(original), "HEAD")
        runtime.start_here(original)
        runtime.begin(original, runtime.state_for(original), "task", "unconfirmed-task")
        with self.assertRaisesRegex(ValueError, "worktree"):
            runtime.resume(self.root, adopt=True)
        git(self.root, "worktree", "remove", "--force", str(original))
        self.api.bound = None
        self.api.agents.append({"orcaSessionId": "successor", "worktreeId": "fixture-worktree", "agent": "codex"})
        with patch.dict(os.environ, {"ORCA_AGENT_SESSION_ID": "successor"}):
            with self.assertRaisesRegex(ValueError, "worktree"):
                runtime.resume(self.root)
            with self.assertRaisesRegex(ValueError, "active"):
                runtime.resume(self.root, adopt=True)
            self.api.agents[0]["state"] = "done"
            recovered = runtime.resume(self.root, adopt=True)
            self.assertEqual(recovered["run_id"], "run_f1")
            self.assertEqual(recovered["pending"], {"kind": "task", "key": "unconfirmed-task"})
            self.assertEqual(runtime.resume(self.root)["director"], "successor")
        self.assertEqual(len(self.api.runs), 1)
        self.assertEqual(self.api.starts, 0)

    def test_resume_upgrades_a_legacy_worktree_journal(self):
        runtime.start_here(self.root)
        state = runtime.state_for(self.root)
        common = Path(git(self.root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        marker = common / "rust-migration-studio/worktree.json"
        marker.write_text(json.dumps(str(self.root)))
        runtime.put(self.root, runtime.STATE, runtime.encoded(state))
        self.assertEqual(runtime.resume(self.root)["run_id"], "run_f1")
        self.assertEqual(json.loads(marker.read_bytes())["journal"], state)
        self.assertEqual(len(self.api.runs), 1)

    def test_other_director_needs_adoption_of_an_absent_session(self):
        runtime.start_here(self.root)
        with patch.dict(os.environ,{"ORCA_AGENT_SESSION_ID":"second-director"}):
            self.api.agents.append({"orcaSessionId":"second-director","worktreeId":"fixture-worktree",
                                    "agent":"codex","kind":"chat","state":"working"})
            self.api.bound = None
            with self.assertRaisesRegex(ValueError,"another director"):
                runtime.resume(self.root)
            self.api.agents[0]["state"] = "working"
            with self.assertRaisesRegex(ValueError,"still active"):
                runtime.resume(self.root, adopt=True)
            self.api.agents[0]["state"] = "done"
            report = runtime.resume(self.root, adopt=True)
        self.assertEqual(report["run_id"], "run_f1")
        self.assertEqual(runtime.state_for(self.root)["director"], "second-director")
        self.assertEqual(len(self.api.runs), 1)


class AcceptanceTests(Fixture):
    def report(self, **changes):
        evidence = self.root/"migration-project/reports/A-check.txt"
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text("ok\n")
        import hashlib
        report = {"task_id":"A","source_commit":self.sha,"integrated_commit":self.sha,"result":"accepted",
                  "implementer":"ctx_new","reviewer":"ctx_review","review_task":"QA-A",
                  "checks":[{"artifact":"migration-project/reports/A-check.txt","exit_code":0,
                             "sha256":hashlib.sha256(b"ok\n").hexdigest()}]}
        report.update(changes)
        path = self.root/"migration-project/reports/A-acceptance.json"
        path.write_text(json.dumps(report))
        self.api.tasks[2]["result"] = "review-sha256 " + hashlib.sha256(path.read_bytes()).hexdigest()
        return "migration-project/reports/A-acceptance.json"

    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("runtime.integrated",return_value=self.sha))
        self.contract("A",["backend/**"])
        self.contract("C",["client/**"],["A"])
        self.contract("QA-A", ["migration-project/reports/**"], ["A"])
        self.contracts[-1].update(role="qa", review_of="A")
        runtime.start_here(self.root)
        runtime.dispatch_task(self.root,"A")
        self.api.tasks[2]["status"] = "completed"
        self.api.workers.append({"taskId": "task_3", "dispatchId":"ctx_review",
                                 "dispatchStatus":"completed", "terminalState":"released"})

    def test_review_must_be_confirmed_by_its_own_dispatch(self):
        self.api.tasks[0]["status"] = "completed"
        report = self.report()
        self.api.tasks[2]["result"] = "changes requested"
        with self.assertRaisesRegex(ValueError, "review"):
            runtime.accept(self.root, "A", report)
        self.assertFalse(runtime.state_for(self.root)["accepted"])

    def test_accept_records_the_snapshot_acknowledged_by_qa(self):
        self.api.tasks[0]["status"] = "completed"
        relative = self.report()
        path = self.root / relative
        original = json.loads(path.read_bytes())
        read_bytes = Path.read_bytes

        def read_during_edit(candidate):
            snapshot = read_bytes(candidate)
            if candidate == path:
                path.write_text(json.dumps({**original, "note": "later revision"}))
            return snapshot

        with patch.object(Path, "read_bytes", read_during_edit):
            runtime.accept(self.root, "A", relative)
        self.assertEqual(runtime.state_for(self.root)["accepted"]["A"]["digest"], runtime.digest(original))
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            runtime.dispatch_task(self.root, "C")

    def test_review_prerequisite_only_requires_delivery(self):
        self.api.workers.pop()
        self.api.tasks[0]["status"] = "completed"
        self.api.tasks[2]["status"] = "ready"
        runtime.validate.return_value["roles"]["qa"] = runtime.validate.return_value["roles"]["rust"]
        self.assertEqual(runtime.dispatch_task(self.root, "QA-A")["task_id"], "task_3")

    def test_accept_requires_completed_native_task(self):
        with self.assertRaisesRegex(ValueError,"completed"):
            runtime.accept(self.root,"A",self.report())
        self.assertEqual(runtime.state_for(self.root)["accepted"],{})

    def test_self_review_is_rejected(self):
        self.api.tasks[0]["status"] = "completed"
        with self.assertRaisesRegex(ValueError,"independent"):
            runtime.accept(self.root,"A",self.report(reviewer="ctx_new"))

    def test_exploit_rt_s1_worker_cannot_review_itself_by_relabelling(self):
        """RT-S1: the report's identities were self-declared. The worker (dispatch ctx_new) names someone else as
        implementer and itself as reviewer; acceptance must check identities against Orca's real dispatches."""
        self.api.tasks[0]["status"] = "completed"
        with self.assertRaisesRegex(ValueError, "implementer|independent"):
            runtime.accept(self.root, "A", self.report(implementer="someone-else", reviewer="ctx_new"))
        with self.assertRaisesRegex(ValueError, "implementer|independent"):
            runtime.accept(self.root, "A", self.report(implementer="ctx_other", reviewer="qa-session"))
        self.assertEqual(runtime.state_for(self.root)["accepted"], {})

    def test_accepted_prerequisite_unblocks_dependent(self):
        self.api.tasks[0]["status"] = "completed"
        path = self.report()
        runtime.accept(self.root,"A",path)
        report = json.loads((self.root/path).read_text())
        entry = runtime.state_for(self.root)["accepted"]["A"]  # RT-S7: the gate relies on these verified identities
        self.assertEqual((entry["implementer_dispatch"], entry["review_dispatch"]), (report["implementer"], report["reviewer"]))
        self.assertEqual(runtime.dispatch_task(self.root,"C")["task_id"],"task_2")
        self.assertEqual(self.api.starts,2)

    def test_changed_evidence_invalidates_acceptance(self):
        self.api.tasks[0]["status"] = "completed"
        runtime.accept(self.root,"A",self.report())
        (self.root/"migration-project/reports/A-check.txt").write_text("tampered\n")
        with self.assertRaisesRegex(ValueError,"changed|failed|missing"):
            runtime.dispatch_task(self.root,"C")
        self.assertEqual(self.api.starts,1)


class ModelTests(unittest.TestCase):
    def test_model_effort_must_come_from_catalog(self):
        models = {"default":"fixture","models":{"fixture":["low","high"]}}
        self.assertEqual(runtime.resolve({"model":None,"effort":"high"},models),("fixture","high"))
        for model, effort in [("unknown","low"),("fixture","ultra")]:
            with self.assertRaises(ValueError):
                runtime.resolve({"model":model,"effort":effort},models)
