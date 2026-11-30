"""Preview and apply committed template releases to a Git worktree."""
import contextlib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat
import subprocess
import tempfile

MANIFEST = ".migration/managed.json"
PENDING = ".migration/state/distribution-pending.json"
MANAGED_DIRS = {"agents", "scripts", "protocols", "workflows", "skills", "integrations",
                "profiles", "schemas", "templates", "tests"}
BLOCKS = {"AGENTS.md", "CLAUDE.md", ".gitignore"}
HASH = re.compile(r"[0-9a-f]{64}")


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def safe_path(root, name):
    rel = PurePosixPath(name)
    if (not rel.parts or rel.as_posix() != name or rel.is_absolute() or
            PureWindowsPath(name).drive or "\\" in name or ":" in name or
            any(p.lower() in {"..", ".git"} or p.endswith((".", " ")) for p in rel.parts) or
            any(ord(c) < 32 for c in name)):
        raise ValueError(f"Unsafe relative path {name!r}")
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError(f"Refusing linked path {path}")
        if path != root / rel and path.exists() and not path.is_dir():
            raise ValueError(f"Expected a directory at {path}")
    return path


def read(path):
    if not path.exists():
        return None
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected a regular file at {path}")
    return path.read_bytes()


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            if path.exists():
                os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
            elif ".migration/state" not in path.as_posix():
                os.chmod(tmp, 0o644)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    proc = subprocess.run(["git", "--no-optional-locks", "--no-replace-objects", "-C",
                           str(root), *args], input=data, capture_output=True, env=env)
    if proc.returncode:
        raise ValueError(f"Git {args[0]} failed in {root}: {os.fsdecode(proc.stderr).strip()}")
    return proc.stdout


def check_root(path):
    # Work on the real path: system directories can be symlinks (macOS /var, /tmp). Symlinks inside the repository are
    # still refused by safe_path, and the preview reports this real path before anything is applied.
    given = Path(path).absolute()
    if not given.is_dir():
        raise ValueError(f"Choose an existing path to a Git root: {given}")
    real = given.resolve()
    actual = Path(os.fsdecode(git(real, "rev-parse", "--show-toplevel")).strip()).resolve()
    if actual != real:
        raise ValueError(f"Expected repository root {actual}, received {given}")
    return real


def managed_destination(name):
    p = PurePosixPath(name)
    if name == "VERSION":
        return ".migration/VERSION"
    if name in {"AGENTS.md", "orca.yaml"}:
        return name
    if name in {".migration/team.yaml", ".migration/settings.yaml"}:
        return name
    if len(p.parts) >= 3 and p.parts[0] == ".migration" and p.parts[1] in MANAGED_DIRS:
        return name
    if p.parts[0] in {"docs", "evals"}:
        return ".migration/" + name
    if name in {"LICENSE", "CHANGELOG.md", "README.md"}:
        return ".migration/" + name
    return None


def release(source):
    revision = git(source, "rev-parse", "--verify", "HEAD").decode().strip()
    indexed = git(source, "ls-tree", "-rz", revision).split(b"\0")
    objects = []
    for row in filter(None, indexed):
        meta, name = row.split(b"\t", 1)
        mode, kind, oid = meta.split()
        dest = managed_destination(name.decode("utf-8"))
        if dest is None:
            continue
        safe_path(source, name.decode("utf-8"))
        if mode not in {b"100644", b"100755"} or kind != b"blob":
            raise ValueError(f"Unsupported distribution entry {dest}")
        objects.append((dest, oid))
    batch = git(source, "cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid in objects))
    offset = 0
    files = {}
    for dest, oid in objects:
        end = batch.index(b"\n", offset)
        actual, _, length = batch[offset:end].split()
        if actual != oid:
            raise ValueError("Git object mismatch")
        offset = end + 1
        files[dest] = batch[offset:offset + int(length)]
        offset += int(length) + 1
    for name, data in list(files.items()):
        if name.startswith(".migration/skills/"):
            suffix = name.removeprefix(".migration/")
            for client in (".agents", ".claude"):
                files[f"{client}/{suffix}"] = data
    if not {".migration/VERSION", "AGENTS.md", "orca.yaml",
            ".migration/scripts/migration.py"} <= files.keys():
        raise ValueError("The source HEAD is not a committed studio release")
    files["CLAUDE.md"] = (b"Read AGENTS.md and .migration/agents/director.md when coordinating a migration.\n"
                          b"A dispatched worker follows its assigned role and task contract.\n")
    files[".gitignore"] = (b"/.migration/local/\n/.migration/state/\n"
                           b"/migration-project/private/\n**/__pycache__/\n")
    return revision, files


def markers(name):
    label = b"RUST MIGRATION STUDIO"
    if name == ".gitignore":
        return b"# BEGIN " + label, b"# END " + label
    return b"<!-- BEGIN " + label + b" -->", b"<!-- END " + label + b" -->"


def merge_block(name, old, payload, expected):
    begin, end = markers(name)
    block = begin + b"\n" + payload.rstrip(b"\r\n") + b"\n" + end
    old = old or b""
    if expected is None:
        if begin in old or end in old:
            raise ValueError("unowned managed markers")
        sep = b"" if not old or old.endswith(b"\n") else b"\n"
        return old + sep + block + b"\n", digest(block)
    if old.count(begin) != 1 or old.count(end) != 1:
        raise ValueError("managed markers missing or repeated")
    start, finish = old.index(begin), old.index(end) + len(end)
    if digest(old[start:finish]) != expected:
        raise ValueError("managed instructions locally edited")
    return old[:start] + block + old[finish:], digest(block)


def parse_manifest(data):
    if data is None:
        return {}
    manifest = json.loads(data)
    if (not isinstance(manifest, dict) or manifest.get("format") != 1 or
            not isinstance(manifest.get("files"), dict) or
            not all(isinstance(v, str) and HASH.fullmatch(v) for v in manifest["files"].values())):
        raise ValueError("Invalid installed distribution manifest")
    return manifest


@contextlib.contextmanager
def install_lock(root):
    path = safe_path(root, ".migration/state/distribution.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        read(path)
    with path.open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                if not lock.tell():
                    lock.write(b"0")
                    lock.flush()
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as err:
            raise ValueError("Another installation is in progress") from err
        yield


def plan(host, revision, files, seeds, command):
    manifest_path = safe_path(host, MANIFEST)
    previous_bytes = read(manifest_path)
    previous = parse_manifest(previous_bytes)
    pending_bytes = read(safe_path(host, PENDING))
    pending = json.loads(pending_bytes) if pending_bytes else {}
    if pending and (pending.get("revision") != revision or pending.get("command") != command):
        raise ValueError("Resume the interrupted operation with the same command and source revision")
    if command == "update" and not previous:
        raise ValueError("No installation manifest found. Use install on the host repository.")
    if command == "install" and previous and previous.get("revision") != revision:
        raise ValueError("An earlier release is installed. Use update.")
    changes, conflicts, preserved, hashes, writes = [], [], [], {}, {}
    recovering = pending.get("writes", {})
    old_hashes = previous.get("files", {})
    for name, payload in sorted({**files, **seeds}.items()):
        path = safe_path(host, name)
        old = read(path)
        expected = old_hashes.get(name)
        if name in seeds:
            if old is not None:
                continue
            new = payload
        elif name == "orca.yaml" and old is not None and not expected and name not in recovering:
            preserved.append(name)
            continue
        else:
            try:
                if (name in recovering and digest(old) == recovering[name]["after"]):
                    hashes[name] = recovering[name]["managed"]
                    continue
                if name in BLOCKS:
                    new, hashes[name] = merge_block(name, old, payload, expected)
                else:
                    if digest(old) != expected:
                        raise ValueError("existing file differs from recorded ownership")
                    new, hashes[name] = payload, digest(payload)
            except ValueError as err:
                conflicts.append(f"{name}: {err}")
                continue
        if old != new:
            changes.append({"path": name, "action": "create" if old is None else "update"})
            writes[name] = (digest(old), new)
    preserved.extend(sorted(set(old_hashes) - set(files)))
    manifest = encode({"format": 1, "version": files[".migration/VERSION"].decode().strip(),
                       "revision": revision, "files": hashes})
    if manifest != previous_bytes:
        writes[MANIFEST] = (digest(previous_bytes), manifest)
        changes.append({"path": MANIFEST, "action": "record"})
    summary = {"command": command, "host": str(host), "revision": revision,
               "changes": changes, "conflicts": conflicts, "preserved": preserved}
    journal = {"revision": revision, "command": command, "writes": {
        **recovering, **{n: {"after": digest(data), "managed": hashes.get(n)}
                         for n, (_, data) in writes.items() if n != MANIFEST}}}
    return summary, writes, journal


def deploy(source, host, command, apply, seeds):
    source, host = check_root(source), check_root(host)
    if source == host or source.is_relative_to(host) or host.is_relative_to(source):
        raise ValueError("Choose a separate host repository outside the template")
    if command not in {"install", "update"}:
        raise ValueError("Invalid distribution operation")
    revision, files = release(source)
    if any(not name.startswith("migration-project/") for name in seeds):
        raise ValueError("Host records must live in migration-project")
    def inspect():
        return plan(host, revision, files, seeds, command)
    summary, _, _ = inspect()
    if not apply:
        return summary
    if summary["conflicts"]:
        raise ValueError("Conflicts: " + ", ".join(summary["conflicts"]))
    with install_lock(host):
        summary, writes, journal = inspect()
        if summary["conflicts"]:
            raise ValueError("Conflicts: " + ", ".join(summary["conflicts"]))
        pending = safe_path(host, PENDING)
        if writes:
            atomic_write(pending, encode(journal))
            for name, (before, data) in writes.items():
                path = safe_path(host, name)
                if digest(read(path)) != before:
                    raise ValueError(f"File changed during installation: {name}")
                atomic_write(path, data)
        pending.unlink(missing_ok=True)
    return summary
