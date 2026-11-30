"""Bridge versioned migration contracts to Orca's native Run, Task and Dispatch APIs."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

from capabilities import SCOPES, catalog, doctor, orca_program, run

ROLES = {"director","analyst","rust","client","qa","release","redteam"}
STATE = ".migration/state/runtime.json"  # worktree-local journal in older installs
OWNERSHIP = "rust-migration-studio/worktree.json"
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}\Z")


def safe(root, relative):
    """Refuse aliases and special files throughout paths read by the adapter."""
    parts = str(relative).split("/")
    if (any(p in ("", ".", "..") for p in parts) or "\\" in str(relative)
            or ":" in str(relative) or str(relative).startswith("/")):
        raise ValueError(f"Expected repository-relative path: {relative}")
    path = root
    for index, part in enumerate(parts):
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Refusing symlink in {relative}")
        try:
            mode = path.stat().st_mode
        except FileNotFoundError:
            continue
        if not (stat.S_ISDIR(mode) or index == len(parts)-1 and stat.S_ISREG(mode)):
            raise ValueError(f"Unexpected file type at {relative}")
    return path


def read(root, relative):
    from record_io import strict_loads
    return strict_loads(safe(root,relative).read_text(encoding="utf-8"))


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",",":")).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def put(root, relative, data):
    target = safe(root,relative)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,target)
    finally:
        tmp.unlink(missing_ok=True)


def config(root, name):
    base = read(root,f".migration/{name}.yaml")
    relative = f".migration/local/{name}.json"
    if safe(root,relative).exists():
        def merge(target, override):
            if not isinstance(override,dict) or set(override) - set(target):
                raise ValueError(f"Unknown keys or invalid object in {relative}")
            for key,value in override.items():
                if isinstance(target[key],dict):
                    merge(target[key],value)
                else:
                    target[key] = value
        merge(base,read(root,relative))
    return base


def resolve(role, capabilities):
    model = role["model"] if role["model"] is not None else capabilities["default"]
    if model not in capabilities["models"]:
        raise ValueError(f"Model {model!r} unavailable in selected client's catalog.")
    effort = role["effort"]
    if effort is not None and effort not in capabilities["models"][model]:
        raise ValueError(f"Effort {effort!r} unavailable for {model}.")
    return model,effort


def validate(root,online=False):
    roles = config(root,"team")
    settings = config(root,"settings")
    if set(roles) != ROLES:
        raise ValueError("team.yaml must define the seven studio roles.")
    if (set(settings) != {"schema_version","max_workers","source_profile","target_profile"} or
            settings["schema_version"] != 1 or type(settings["max_workers"]) != int or
            not 1 <= settings["max_workers"] <= 32):
        raise ValueError("Invalid settings. max_workers must be between 1 and 32.")
    for profile in ("source_profile","target_profile"):
        if not isinstance(settings[profile],str) or not TOKEN.fullmatch(settings[profile]):
            raise ValueError(f"Invalid {profile}.")
    available = {}
    installed = None
    if online:
        installed = {agent["id"] for agent in orca(root,"agent","installed")["agents"]}
    for name,role in roles.items():
        if (not isinstance(role,dict) or set(role) != {"provider","model","effort"} or
                role["provider"] not in ("claude","codex") or
                any(x is not None and (not isinstance(x,str) or not TOKEN.fullmatch(x))
                    for x in (role["model"],role["effort"]))):
            raise ValueError(f"Invalid provider, model or effort for {name}.")
        if online:
            provider = role["provider"]
            if provider not in installed:
                raise ValueError(f"Orca cannot launch {provider} on this host.")
            if provider not in available:
                available[provider] = catalog(provider)
            role["model"],role["effort"] = resolve(role,available[provider])
    return {"roles":roles,"settings":settings,"online":online,
            "catalog_sources":{key:value["source"] for key,value in available.items()}}


def orca(root,group,verb,*args):
    command = [orca_program(),group,verb,*args,"--environment","local","--json"]
    if group == "orchestration":
        command.append("--full")
    result = run(command,cwd=root,timeout=180 if verb in {"worker-start","launch"} else 25)
    try:
        envelope = json.loads(result.stdout)
    except ValueError as error:
        raise ValueError(f"Orca {verb} produced no valid receipt (exit {result.returncode}).") from error
    if result.returncode or not envelope.get("ok"):
        failure = envelope.get("error") or {}
        code = failure.get("code","failed") if isinstance(failure,dict) else "failed"
        request = failure.get("requestId") if isinstance(failure,dict) else None
        raise ValueError(f"Orca {verb} failed ({code}, request {request or envelope.get('id','unknown')}). "
                         "Inspect the local Orca receipt before retrying a mutation.")
    return envelope["result"]


def git(root,*args):
    result = run(["git","-C",str(root),*args],cwd=root)
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed. A committed host repository is required.")
    return result.stdout.strip()


def actor():
    return os.getenv("ORCA_AGENT_SESSION_ID") or os.getenv("ORCA_TERMINAL_HANDLE")


def contracts(root):
    from records import load_tasks
    return load_tasks(root)


def integrated(root):
    from records import integrated_commit
    return integrated_commit(root)


def common_dir(root):
    return Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def ownership(common):
    path = safe(common, OWNERSHIP)
    if not path.exists():
        return None, None
    value = json.loads(path.read_bytes())
    if isinstance(value, str):  # legacy owner marker, journal still in its worktree
        return value, None
    if (not isinstance(value, dict) or not isinstance(value.get("worktree"), str)
            or not isinstance(value.get("journal"), dict) or value["journal"].get("schema_version") != 1):
        raise ValueError("Unsupported shared runtime journal.")
    return value["worktree"], value["journal"]


@contextlib.contextmanager
def locked(root, adopt=False):
    # Linked worktrees share one live Run and must serialize director operations.
    safe(root, STATE)  # refuse a symlinked state directory before Git or Orca is consulted
    common = common_dir(root)
    lockfile = safe(common, "rust-migration-studio/director.lock")
    if Path(git(root,"rev-parse","--show-toplevel")).resolve() != Path(root).resolve():
        raise ValueError("Run the studio in the root of its installed host.")
    ignored = subprocess.run(["git","-C",str(root),"check-ignore","--quiet",STATE],capture_output=True)
    if ignored.returncode:
        raise ValueError("Git must ignore .migration/state/ before starting Orca.")
    lockfile.parent.mkdir(parents=True,exist_ok=True)
    with lockfile.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX)
        owner, journal = ownership(common)
        moving = owner is not None and owner != str(root)
        if moving:
            if not adopt or not journal or not journal.get("run_id"):
                raise ValueError("Another worktree owns this migration. Resume in the original director worktree.")
            try:
                Path(owner).lstat()
            except FileNotFoundError:
                pass
            else:
                raise ValueError("The original director worktree still exists. Resume there.")
        yield moving


def state_for(root):
    owner, shared = ownership(common_dir(root))
    if shared is not None:
        return shared
    if owner is not None and (owner != str(root) or not safe(root, STATE).exists()):
        raise ValueError("Restore the original worktree and its legacy runtime journal before resuming.")
    if safe(root,STATE).exists():
        state = read(root,STATE)
        if state.get("schema_version") != 1:
            raise ValueError("Unsupported runtime journal.")
        return state
    return {"schema_version":1,"run_id":None,"director":None,"pending":None,"accepted":{}}


def save(root,state):
    # Update ownership and receipts together while the repository-wide director lock is held.
    put(common_dir(root), OWNERSHIP, encoded({"worktree": str(root), "journal": state}) + b"\n")


def workspace(root):
    worktree = orca(root,"worktree","current")["worktree"]
    if Path(worktree["path"]).resolve() != Path(root).resolve() or worktree.get("hostId","local") != "local":
        raise ValueError("Select the installed project's local Orca workspace.")
    return worktree


def marker(root):
    common = git(root,"rev-parse","--path-format=absolute","--git-common-dir")
    return "Migration Studio " + hashlib.sha256(os.fsencode(common)).hexdigest()[:20]


def pages(root,verb,key,*args):
    result = []
    cursors = set()
    extra = []
    while True:
        page = orca(root,"orchestration",verb,*args,"--limit","100",*extra)
        result.extend(page[key])
        pagination = page.get("page",page)
        cursor = pagination.get("nextCursor")
        if not cursor:
            if pagination.get("hasMore"):
                raise ValueError(f"Incomplete Orca {verb} response.")
            return result
        if cursor in cursors:
            raise ValueError(f"Repeated cursor in Orca {verb}.")
        cursors.add(cursor)
        extra = ["--cursor",cursor]


def live(root,run_id):
    tasks = orca(root,"orchestration","task-list","--run",run_id)["tasks"]
    workers = pages(root,"worker-list","workers","--run",run_id)
    return tasks,workers


def begin(root,state,kind,key):
    pending = state.get("pending")
    if pending:
        raise ValueError(f"Unconfirmed {pending['kind']} receipt for {pending['key']}. Reconcile using resume.")
    state["pending"] = {"kind":kind,"key":key}
    save(root,state)


def settled(root,state):
    state["pending"] = None
    save(root,state)


def role_args(role):
    args = ["--agent",role["provider"]]
    for key in ("model","effort"):
        if role[key]:
            args.extend(["--"+key,role[key]])
    return args


def session_provider(root,worktree):
    session = os.getenv("ORCA_AGENT_SESSION_ID")
    if session:
        listing = orca(root,"agent","list")
        for entry in listing["agents"]:
            if entry["orcaSessionId"] == session and entry.get("worktreeId") == worktree["id"]:
                return entry["agent"]
        raise ValueError("The current Orca agent could not be confirmed in this workspace.")
    return None


def bind(root,state,worktree,role):
    owner = actor()
    if not owner:
        raise ValueError("Open the director in Orca to bind its Run.")
    if state.get("director") and state["director"] != owner:
        raise ValueError("This Run already belongs to another director session. Resume from that session.")
    if state.get("worktree_id") and state["worktree_id"] != worktree["id"]:
        raise ValueError("Runtime journal belongs to a different Orca worktree.")
    provider = session_provider(root,worktree)
    if provider and provider != role["provider"]:
        raise ValueError(f"Current director uses {provider}, configuration selects {role['provider']}.")
    state.update(director=owner,worktree_id=worktree["id"])
    tag = marker(root)
    binding = orca(root, "orchestration", "run-current")
    if "run" not in binding:
        raise ValueError("Orca returned an unrecognized current Run receipt.")
    current = binding["run"]["id"] if binding["run"] is not None else None
    if not state["run_id"]:
        found = [row for row in pages(root,"run-list","runs") if row["objective"] == tag]
        if len(found)>1:
            raise ValueError("Multiple migration Runs share the project identity. Inspect Orca.")
        if current and (not found or found[0]["id"] != current):
            raise ValueError("This session already coordinates a different Run.")
        if found and not state.get("pending") and current != found[0]["id"]:
            raise ValueError("An existing Run needs its original director journal. Resume in its worktree.")
        if found:
            state["run_id"] = found[0]["id"]
            if state["pending"] and state["pending"]["kind"] == "run":
                settled(root,state)
        else:
            begin(root,state,"run",tag)
            receipt = orca(root,"orchestration","run-create","--objective",tag)
            state["run_id"] = receipt["run"]["id"]
            current = state["run_id"]  # run-create binds the new Run to its caller
            settled(root,state)
    remote = orca(root,"orchestration","run-show","--id",state["run_id"])["run"]
    if remote["objective"] != tag:
        raise ValueError("Recorded Run identity differs from the current Git project.")
    if current != state["run_id"]:
        if current:
            raise ValueError("This session already coordinates a different Run.")
        orca(root,"orchestration","run-use","--id",state["run_id"])
    save(root,state)
    return state["run_id"]


def brief(root):
    path = safe(root,"migration-project/brief.md")
    return path.read_text(encoding="utf-8") if path.exists() else None


def start_here(root):
    role = validate(root,online=True)["roles"]["director"]
    with locked(root):
        state = state_for(root)
        tree = workspace(root)
        pending = state.get("pending") or {}
        if pending.get("kind") == "director":
            if state.get("launch_confirmed") is not True:
                raise ValueError("Unconfirmed director launch. Inspect the original receipt before recovery.")
            settled(root,state)
        return {"run_id":bind(root,state,tree,role),"brief":brief(root),"director":actor()}


def start(args,root):
    if args.here or actor() and os.getenv("ORCA_AGENT_SESSION_ID"):
        return start_here(root)
    role = validate(root,online=True)["roles"]["director"]
    with locked(root):
        tree = workspace(root)
        state = state_for(root)
        if state.get("run_id") or state.get("launch_confirmed"):
            return {"run_id":state["run_id"],"director":state.get("director"),
                    "launch":state.get("launch_handle"),"brief":brief(root),"action":"Resume in the original Orca director."}
        begin(root,state,"director",tree["id"])
        prompt = ("Act as Migration Director. Read AGENTS.md and .migration/agents/director.md. "
                  "Run python .migration/scripts/migration.py start --here to bind the existing Run, "
                  "then review the owner's migration-project/brief.md. Follow .migration/protocols/orchestration.md.")
        receipt = orca(root,"agent","launch","--worktree","id:"+tree["id"],*role_args(role),"--prompt",prompt)
        launch = receipt.get("launch",receipt)
        outcome = launch.get("outcome",{})
        if outcome.get("kind") not in {"structured","terminal"} or not outcome.get("handle"):
            raise ValueError("Director launch returned an uncertain receipt. Inspect the workspace.")
        state.update(launch_confirmed=True,launch_handle=outcome["handle"],worktree_id=tree["id"])
        save(root,state)
        return {"director":outcome["handle"],"brief":brief(root),"outcome":outcome["kind"]}


def spec(contract):
    review = ""
    if "review_of" in contract:
        review = ("Read docs/ORCHESTRATION.md or .migration/docs/ORCHESTRATION.md for acceptance JSON. "
                  "Put the exact line 'review-sha256 <lowercase SHA-256 of report bytes>' in your "
                  "successful Orca worker_done result only after independently accepting the delivery. ")
    return ("Migration Studio task. Follow AGENTS.md, .migration/agents/" +contract["role"]+
            ".md and the studio protocols. Use only the assigned paths. Read the approved references at "
            "the stated commits. Return your SHA, paths, commands, exit codes, evidence and blockers via "
            "Orca worker_done. Only the director dispatches or integrates." + (" " + review if review else "") + "\n\n"+encoded(contract).decode())


def task_map(tasks):
    return {row["id"]:row for row in tasks}


def worker_active(worker):
    # A failed or lost worker can still own a live process and its assigned paths.
    return (worker.get("dispatchStatus") not in {"completed","failed","stopped","cancelled","abandoned"}
            or worker.get("terminalState") in {"active","release_unknown","release_pending"}
            or worker.get("workerState") in {"lost","unverifiable","unknown"}
            or worker.get("projection",{}).get("liveness",{}).get("verdict") == "unverifiable")


def reconcile(root,state,tasks,workers):
    pending = state.get("pending")
    if not pending:
        return
    kind,key = pending["kind"],pending["key"]
    if kind=="task" and any(row["task_title"]==key and digest(row["spec"])==pending.get("spec") for row in tasks):
        settled(root,state)
    elif kind=="worker" and any(row["taskId"]==key for row in workers):
        settled(root,state)


def inventory(root,state):
    tasks,workers = live(root,state["run_id"])
    reconcile(root,state,tasks,workers)
    return tasks,workers


def graph(root,state):
    plan = contracts(root)
    known = {}
    remote,workers = inventory(root,state)
    pending = list(plan)
    while pending:
        before = len(pending)
        for contract in pending[:]:
            key = contract["id"]
            if not all(d in known for d in contract["dependencies"]):
                continue
            text = spec(contract)
            rows = [r for r in remote if r.get("task_title")==key]
            if len(rows)>1:
                raise ValueError(f"Duplicate native tasks for {key}.")
            if rows:
                row = rows[0]
                deps = row.get("deps", [])
                if isinstance(deps, str):
                    deps = json.loads(deps)
                if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
                    raise ValueError(f"Orca returned invalid dependencies for {key}.")
                if row["spec"] != text or set(deps) != {known[d]["id"] for d in contract["dependencies"]}:
                    raise ValueError(f"{key} changed after registration. Issue a new task contract ID.")
            else:
                begin(root,state,"task",key)
                state["pending"]["spec"] = digest(text)
                save(root,state)
                path = ".migration/state/contracts/"+key+".txt"
                put(root,path,text.encode())
                receipt = orca(root,"orchestration","task-create","--run",state["run_id"],
                               "--task-title",key,"--spec-file",str(safe(root,path)),
                               "--deps",json.dumps([known[d]["id"] for d in contract["dependencies"]]))
                row = receipt["task"]
                settled(root,state)
            known[key] = row
            pending.remove(contract)
        if len(pending)==before:
            raise ValueError("Task graph contains cycles or unresolved prerequisites.")
    return plan,known,workers


def overlaps(left,right):
    def parts(path):
        return tuple(path.removesuffix("/**").split("/"))
    for a in map(parts,left):
        for b in map(parts,right):
            if a[:len(b)] == b or b[:len(a)] == a:
                return True
    return False


def acceptance(root,contract,report):
    if (report.get("task_id") != contract["id"] or report.get("source_commit") != contract["source_commit"]
            or report.get("integrated_commit") != integrated(root) or report.get("result") != "accepted"
            or not report.get("reviewer") or not report.get("implementer")
            or report["reviewer"] == report["implementer"] or not report.get("checks")):
        raise ValueError(f"Invalid or stale independent acceptance for {contract['id']}.")
    for check in report["checks"]:
        artifact = check.get("artifact","")
        if (not artifact.startswith("migration-project/") or type(check.get("exit_code"))!=int
                or check["exit_code"] != 0 or
                hashlib.sha256(safe(root,artifact).read_bytes()).hexdigest() != check.get("sha256")):
            raise ValueError("Acceptance evidence is missing, changed or failed.")
    return digest(report)


def approved_base(root, base, head):
    if base == head:
        return True
    # The approved plan and supporting evidence can be committed after the code base was pinned.
    ancestor = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", base, head],
                              capture_output=True)
    return ancestor.returncode == 0 and not git(root, "diff", "--name-only", base, head,
                                                "--", ".", ":(exclude)migration-project")


def dispatch_task(root,key):
    configuration = validate(root,online=True)
    with locked(root):
        state = state_for(root)
        bind(root,state,workspace(root),configuration["roles"]["director"])
        plan,known,workers = graph(root,state)
        by_id = task_map(plan)
        if key not in known:
            raise ValueError(f"Unknown task {key}.")
        contract,row = by_id[key],known[key]
        head = git(root, "rev-parse", "HEAD")
        if not approved_base(root, contract["base_commit"], head):
            raise ValueError("Task base SHA differs from the current integration HEAD.")
        if contract["approval_required"]:
            raise ValueError("Task requires owner authorization. Record its decision and issue a scoped successor contract.")
        if any(worker["taskId"] == row["id"] for worker in workers):
            raise ValueError("A Dispatch attempt already exists. Inspect its receipt before any retry.")
        for dep in contract["dependencies"]:
            # An independent review consumes delivery of the item it reviews.
            # Downstream implementation still requires the director's acceptance.
            if contract.get("review_of") == dep and contract["role"] == "qa" and known[dep]["status"] == "completed":
                continue
            prior = state["accepted"].get(dep)
            if known[dep]["status"] != "completed" or not prior or not prior.get("review_dispatch") or acceptance(root,by_id[dep],read(root,prior["path"])) != prior["digest"]:
                raise ValueError(f"Unaccepted or incomplete prerequisite {dep}.")
        if row["status"] != "ready":
            raise ValueError(f"Native task is {row['status']}; it must be ready.")
        active = [w for w in workers if worker_active(w)]
        if len(active) >= configuration["settings"]["max_workers"]:
            raise ValueError("Configured worker limit reached.")
        native_scopes = {known[c["id"]]["id"]:c["authorized_paths"] for c in plan}
        for worker in active:
            paths = native_scopes.get(worker["taskId"])
            if paths is None:
                raise ValueError("Active unmanaged worker has unknown scope.")
            if overlaps(contract["authorized_paths"],paths):
                raise ValueError("Authorized paths overlap an active worker.")
        for path in contract["authorized_paths"] + contract["read_only_references"]:
            safe(root,path.removesuffix("/**"))
        role = configuration["roles"][contract["role"]]
        begin(root,state,"worker",row["id"])
        receipt = orca(root,"orchestration","worker-start","--run",state["run_id"],"--task",row["id"],
                       "--worktree","new-child","--base-branch",head,"--name","mig-"+row["id"],
                       "--setup","skip",*role_args(role))
        dispatch = receipt.get("dispatchId") or receipt.get("dispatch",{}).get("id")
        if not dispatch:
            raise ValueError("Worker receipt missing Dispatch ID. Resume to reconcile it.")
        settled(root,state)
        return {"run_id":state["run_id"],"task_id":row["id"],"dispatch_id":dispatch,"role":contract["role"]}


IDLE_AGENT_STATES = {"done","exited","stopped","closed","failed","error"}


def worker_label(worker):
    if (worker.get("workerState") in {"lost","unverifiable","unknown"}
            or worker.get("projection",{}).get("liveness",{}).get("verdict") == "unverifiable"):
        return "lost"
    if worker_active(worker):
        return "active"
    return worker.get("dispatchStatus") or "settled"


def adopt_run(root,state):
    """Hand an existing Run to this session only when its recorded director is no longer active."""
    previous = state.get("director")
    if not previous or previous == actor():
        return
    listing = orca(root, "agent", "list")
    if listing.get("truncated"):
        raise ValueError("The agent listing is incomplete. The previous director's absence cannot be confirmed.")
    if previous.startswith("term_"):
        raise ValueError("Verify the recorded director terminal in Orca before moving its session journal.")
    for entry in listing["agents"]:
        if entry.get("orcaSessionId") == previous and entry.get("state") not in IDLE_AGENT_STATES:
            raise ValueError("The recorded director session is still active. Resume from that session.")
    state["director"] = None


def accept(root,key,path):
    """Record an independent acceptance report for a completed native task."""
    configuration = validate(root,online=True)
    with locked(root):
        state = state_for(root)
        bind(root,state,workspace(root),configuration["roles"]["director"])
        plan,known,workers = graph(root,state)
        by_id = task_map(plan)
        if key not in known:
            raise ValueError(f"Unknown task {key}.")
        if known[key]["status"] != "completed":
            raise ValueError(f"Native task for {key} is {known[key]['status']}; it must be completed before acceptance.")
        # RT-S1: identities in the report are self-declared; bind them to Orca's actual dispatches for this task.
        dispatches = {w.get("dispatchId") for w in workers if w.get("taskId") == known[key]["id"]} - {None}
        report_bytes = safe(root,path).read_bytes()
        from record_io import strict_loads
        report = strict_loads(report_bytes)
        if report.get("implementer") not in dispatches:
            raise ValueError(f"Report implementer is not a dispatch Orca recorded for {key}.")
        if report.get("reviewer") in dispatches:
            raise ValueError(f"Reviewer of {key} is one of its own dispatches; an independent session must review.")
        review_task = by_id.get(report.get("review_task"))
        if not review_task or review_task.get("review_of") != key or review_task["role"] != "qa":
            raise ValueError("Acceptance needs a separate QA contract naming the delivered task in review_of.")
        authorized = review_task["authorized_paths"]
        if not path.startswith("migration-project/reports/") or not any(
                scope == path or scope.endswith("/**") and path.startswith(scope[:-2]) for scope in authorized):
            raise ValueError("Acceptance report must be inside the QA review contract's authorized paths.")
        native_review = known[review_task["id"]]
        reviewer = report.get("reviewer")
        reviewed = any(w.get("taskId") == native_review["id"] and w.get("dispatchId") == reviewer
                       and w.get("dispatchStatus") == "completed" for w in workers)
        file_hash = hashlib.sha256(report_bytes).hexdigest()
        acknowledgment = "review-sha256 " + file_hash
        if (not reviewed or native_review["status"] != "completed" or
                acknowledgment not in (native_review.get("result") or "").splitlines()):
            raise ValueError("The completed independent review must return the report checksum in its Orca result.")
        state["accepted"][key] = {"path":path, "digest":acceptance(root,by_id[key],report),
                                  "review_dispatch":reviewer, "implementer_dispatch":report.get("implementer")}
        save(root,state)
        return {"task":key,"accepted":path}


def resume(root,adopt=False):
    """Reconcile the journal with live Orca state without starting or completing any work."""
    configuration = validate(root,online=True)
    with locked(root, adopt=adopt) as moving:
        state = state_for(root)
        if not state.get("run_id"):
            action = ("An earlier start left an unconfirmed receipt. Run start --here to reconcile it with Orca."
                      if state.get("pending") else "No Run is recorded. Use start to create or attach the director.")
            return {"run_id":None,"pending":state.get("pending"),"tasks":[],"unmanaged_workers":[],"actions":[action]}
        tree = workspace(root)
        if moving and (not os.getenv("ORCA_AGENT_SESSION_ID") or actor() == state.get("director")):
            raise ValueError("Recover the worktree from a new Orca director session using resume --adopt.")
        if adopt:
            adopt_run(root,state)
        if moving:
            state.pop("worktree_id", None)
        bind(root,state,tree,configuration["roles"]["director"])
        tasks,workers = inventory(root,state)
        head = git(root,"rev-parse","HEAD")
        titles = {}
        for row in tasks:
            titles.setdefault(row.get("task_title"),[]).append(row)
        rows,actions,managed = [],[],set()
        for contract in contracts(root):
            key = contract["id"]
            entry = {"id":key,"role":contract["role"],"base_drift":not approved_base(root, contract["base_commit"], head),
                     "native_task":None,"native_status":None,"worker":None,"dispatches":[]}
            matches = titles.get(key,[])
            if len(matches) > 1:
                entry["state"] = "duplicate_native_tasks"
                actions.append(f"{key}: several native tasks share this contract ID. Inspect Orca before any dispatch.")
            elif not matches:
                entry["state"] = "unregistered"
            else:
                row = matches[0]
                managed.add(row["id"])
                attempts = [w for w in workers if w.get("taskId") == row["id"]]
                entry.update(native_task=row["id"],native_status=row.get("status"),
                             worker=worker_label(attempts[-1]) if attempts else None,
                             dispatches=[w.get("dispatchId") for w in attempts])
                prior = state["accepted"].get(key)
                if prior:
                    try:
                        valid = (row.get("status") == "completed" and row.get("spec") == spec(contract)
                                 and prior.get("review_dispatch") and
                                 acceptance(root,contract,read(root,prior["path"])) == prior["digest"])
                    except (ValueError,OSError):
                        valid = False
                    entry["state"] = "accepted" if valid else "acceptance_stale"
                    if not valid:
                        actions.append(f"{key}: acceptance evidence changed or is stale. Re-verify at the integrated commit.")
                elif row.get("status") == "completed":
                    entry["state"] = "needs_acceptance"
                    actions.append(f"{key}: completed in Orca but not independently accepted. Review the actual diff and evidence.")
                else:
                    entry["state"] = row.get("status") or "unknown"
                if entry["worker"] == "lost":
                    actions.append(f"{key}: worker {entry['dispatches'][-1]} is lost or unverifiable. Inspect it with "
                                   "orca orchestration worker-show and fence it before any new attempt.")
            if entry["base_drift"] and entry["state"] not in {"accepted"}:
                actions.append(f"{key}: base commit differs from HEAD. Issue a successor contract at the current integration SHA.")
            rows.append(entry)
        unmanaged = [{"taskId":w.get("taskId"),"dispatchId":w.get("dispatchId"),"worker":worker_label(w)}
                     for w in workers if w.get("taskId") not in managed]
        for worker in unmanaged:
            actions.append(f"Worker {worker['dispatchId']} is not attached to a studio contract. Inspect it before dispatching.")
        if state.get("pending"):
            actions.append(f"Unconfirmed {state['pending']['kind']} receipt for {state['pending']['key']}. "
                           "Check it with orca orchestration request-show before retrying.")
        waiting = waiting_reports(root,state["run_id"])
        if waiting:
            actions.append(f"{len(waiting)} worker report(s) are unread in the Run's coordinator mailbox; the director may "
                           "not have been woken. In the director session run `orca orchestration check`, then continue.")
        return {"run_id":state["run_id"],"director":state["director"],"head":head,"pending":state.get("pending"),
                "tasks":rows,"unmanaged_workers":unmanaged,"worker_reports_waiting":waiting,
                "actions":actions or ["No recovery needed."]}


def waiting_reports(root,run_id):
    """F-11: in the live smoke test (Orca 1.4.278) an idle chat director was not woken by worker_done. List unread
    worker reports in the coordinator mailbox so resume makes them visible. Read-only: inbox does not consume mail."""
    rows = orca(root,"orchestration","inbox","--terminal","run:"+run_id).get("messages") or []
    return [{"id":row.get("id"),"subject":row.get("subject")} for row in rows
            if row.get("type") == "worker_done" and not row.get("read")]
