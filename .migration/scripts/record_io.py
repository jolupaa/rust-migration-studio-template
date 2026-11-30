"""Filesystem and Git primitives shared by migration records."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile

V = 1
PROJECT = "migration-project"
SHA = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"
ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative(value):
    require(isinstance(value, str) and value and not any(c in value for c in "\\:\x00\n\r"),
            f"Invalid relative path {value!r}")
    path = PurePosixPath(value)
    require(not path.is_absolute() and value == path.as_posix() and
            all(p not in {".", "..", ".git"} for p in value.split("/")), f"Unsafe path {value!r}")
    return value


def safe(root, name):
    path = root
    for part in relative(name).split("/"):
        path = path / part
        require(not path.is_symlink(), f"Symlink is outside the record boundary: {path}")
    return path


def doc(root, name):
    return safe(root, f"{PROJECT}/{relative(name)}")


def packed(data):
    return (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode()


def atomic(path, content):
    if path.is_file() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def strict_loads(data):
    """RT-S10: refuse duplicate keys, which Python resolves to the last value while a human reads the first."""
    return json.loads(data, object_pairs_hook=_no_duplicates)


def read(root, name):
    path = doc(root, name)
    require(path.is_file(), f"Missing record {name}")
    try:
        result = strict_loads(path.read_bytes())
    except (UnicodeError, ValueError) as err:
        raise ValueError(f"Invalid JSON in {name}: {err}") from err
    require(isinstance(result, dict) and type(result.get("schema_version")) is int and
            result["schema_version"] == V, f"Unsupported schema in {name}")
    schemas = {"baseline.json": "baseline", "inventory/features.json": "features", "plan/tasks.json": "task-graph",
               "parity-matrix.json": "parity-matrix"}
    if name in schemas:
        from record_schema import check
        check(schemas[name], result)
    return result


def save(root, name, value):
    atomic(doc(root, name), packed(value))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git(root, *argv):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    p = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *argv], capture_output=True,
                       env=env, timeout=60)
    require(p.returncode == 0, f"git {argv[0]} failed: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def commit(root, sha):
    require(isinstance(sha, str) and re.fullmatch(SHA, sha), "Expected a full Git commit SHA")
    require(git(root, "cat-file", "-t", sha).strip() == b"commit", f"Expected a commit: {sha}")
    return sha


def head(root):
    return git(root, "rev-parse", "HEAD").decode().strip()


def integrated_commit(root):
    # Record-only commits must not invalidate the code they document.
    value = git(root, "rev-list", "--first-parent", "-1", "HEAD", "--", ".",
                f":(exclude){PROJECT}").decode().strip()
    require(value, "No integrated application commit")
    return value


def identifier(value, label):
    require(isinstance(value, str) and re.fullmatch(ID, value), f"Invalid {label}: {value!r}")
    return value


def strings(obj, key, allow_empty=False):
    values = obj.get(key)
    require(isinstance(values, list) and (allow_empty or values) and
            all(isinstance(v, str) and v.strip() for v in values), f"Invalid {key}")
    return values


def object_list(obj, key):
    values = obj.get(key)
    require(isinstance(values, list) and all(isinstance(v, dict) for v in values), f"Invalid {key}")
    return values
