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
        self.starts = 0
        self.agents = [{"orcaSessionId":"fixture-director","worktreeId":"fixture-worktree",
                        "agent":"codex","kind":"chat"}]

    def __call__(self, root, group, verb, *args):
        def flag(key):
            return args[args.index(key) + 1]
        if (group, verb) == ("agent", "list"):
            return {"agents": self.agents, "truncated": False}
        if (group, verb) == ("worktree", "current"):
            return {"worktree": {"id": "fixture-worktree", "path": str(root), "repoId": "fixture", "hostId":"local"}}
        if verb == "run-list":
            return {"runs":self.runs}
        if verb == "run-current":
            return {"runId": self.bound}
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
                   "deps":json.loads(flag("--deps"))}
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


class RuntimeTests(unittest.TestCase):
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


class ModelTests(unittest.TestCase):
    def test_model_effort_must_come_from_catalog(self):
        models = {"default":"fixture","models":{"fixture":["low","high"]}}
        self.assertEqual(runtime.resolve({"model":None,"effort":"high"},models),("fixture","high"))
        for model, effort in [("unknown","low"),("fixture","ultra")]:
            with self.assertRaises(ValueError):
                runtime.resolve({"model":model,"effort":effort},models)
