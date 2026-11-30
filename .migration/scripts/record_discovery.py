"""Static evidence from the immutable source tree. No repository code is imported."""
import hashlib
import json
from pathlib import PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import unicodedata

import record_routes
from record_io import V, atomic, commit, doc, git, head, object_list, read, require, save

# Studio-owned directories are skipped silently. Generated, vendored and CI directories are not parsed, but each one
# is recorded as a named unknown (RT-S6): code must never vanish from the inventory without a trace.
STUDIO_DIRS = {".migration", "migration-project", ".claude", ".agents", ".codex"}
EXCLUDED_DIRS = {".github", "node_modules", "target", ".next", "dist", "build", "vendor", "Pods"}
LOCKS = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "Cargo.lock", "Podfile.lock", "gradle.lockfile"}
STACK = {"express", "expo", "react-native", "next", "socket.io", "socket.io-client", "ws", "pg", "prisma",
         "typeorm", "sequelize", "bullmq", "firebase", "aws-sdk"}
# RT-S8: control (Cc), format (Cf: bidi overrides, zero-width) and line/paragraph separators (Zl, Zp).
HIDDEN_CATEGORIES = {"Cc", "Cf", "Zl", "Zp"}
JS = {".js", ".jsx", ".cjs", ".mjs", ".ts", ".tsx"}


def feature(path, label, platforms, line=1, signals=None):
    key = hashlib.sha256(f"{path}\0{label}".encode()).hexdigest()[:16].upper()
    return {"feature_id": f"F-{key}", "label": label, "platforms": platforms,
            "source_path": path, "line": line, "signals": signals or [],
            "specification": f"specifications/F-{key}.md"}


def inventory(root, sha):
    tree = git(root, "ls-tree", "-r", "-l", "-z", commit(root, sha))
    features, deps, routes, screens, integration, unknown, db, locks = [], [], [], [], [], [], [], {}
    excluded, sources, featured, supporting = {}, {}, set(), []
    for line in tree.split(b"\0"):
        if not line:
            continue
        meta, raw = line.split(b"\t", 1)
        mode, typ, oid, size = meta.split()
        name = raw.decode(errors="backslashreplace")
        if any(unicodedata.category(c) in HIDDEN_CATEGORIES for c in name):
            # RT-S8: control characters in a path must not reach labels, contracts or worker prompts, and one odd
            # file name must not block the whole pipeline. Record it with the characters replaced; never parse it.
            shown = "".join("?" if unicodedata.category(c) in HIDDEN_CATEGORIES else c for c in name)
            unknown.append({"path": shown, "reason": "Path contains control characters; inspect and rename manually"})
            continue
        p = PurePosixPath(name)
        if set(p.parts) & STUDIO_DIRS:
            continue
        hidden = next((i for i, part in enumerate(p.parts[:-1]) if part in EXCLUDED_DIRS), None)
        if hidden is not None:
            prefix = "/".join(p.parts[:hidden + 1]) + "/"
            excluded[prefix] = excluded.get(prefix, 0) + 1
            continue
        if p.name.startswith(".env"):
            unknown.append({"path": name, "reason": "Environment file: listed by name only, contents not read"})
            continue
        if typ != b"blob" or mode == b"120000":
            unknown.append({"path": name, "reason": "Submodule or symbolic link requires separate inspection"})
            continue
        if p.name in LOCKS:
            locks[name] = oid.decode()
            continue
        if p.suffix.lower() == ".sql" or p.name == "schema.prisma":
            db.append(name)
        relevant = p.name == "package.json" or p.suffix in JS
        if not relevant:
            if p.suffix in {".go", ".py", ".rb", ".java", ".swift", ".kt", ".rs", ".php", ".cs", ".vue", ".svelte"} or p.name in {"Dockerfile", "Caddyfile", "compose.yaml", "docker-compose.yml"}:
                unknown.append({"path": name, "reason": "Requires a scoped analyst or platform specialist"})
            continue
        if int(size) > 1024 * 1024:
            unknown.append({"path": name, "reason": "Source exceeds the 1 MiB static-inspection limit"})
            continue
        data = git(root, "cat-file", "blob", oid.decode())
        if p.name == "package.json":
            try:
                manifest = json.loads(data)
                dependencies = sorted({k for field in ("dependencies", "devDependencies", "peerDependencies")
                                       for k in manifest.get(field, {}) if re.fullmatch(r"[@a-z0-9_./-]+", k)})
                deps.append({"path": name, "dependencies": dependencies, "recognized": sorted(STACK.intersection(dependencies))})
                integration.extend({"path": name, "package": dep} for dep in sorted(STACK.intersection(dependencies)))
            except (ValueError, AttributeError, TypeError, UnicodeError):
                unknown.append({"path": name, "reason": "Malformed dependency manifest"})
            continue
        source = data.decode(errors="replace")
        sources[name] = source
        found = []
        if ("pages" in p.parts and p.stem not in {"_app", "_document"} or
                "app" in p.parts and p.stem in {"page", "route"}):
            parts = p.parts
            label = "Next route " + name
            platform_name = "backend" if "api" in parts or p.stem == "route" else ("admin" if "admin" in parts else "web")
            f = feature(name, label, [platform_name], signals=sorted(s for s in (
                "getServerSideProps", "getStaticProps", "generateMetadata", "use server", "use client") if s in source))
            (routes if platform_name == "backend" else screens).append(f)
            found.append(f)
        elif ("screens" in [s.lower() for s in p.parts] or p.stem.endswith("Screen") or
              ("app" in p.parts and "expo-router" in source)):
            platforms = ["ios"] if p.stem.endswith(".ios") else ["android"] if p.stem.endswith(".android") else ["ios", "android"]
            f = feature(name, f"Native screen {name}", platforms)
            screens.append(f)
            found.append(f)
        features.extend(found)
        if found:
            featured.add(name)
    # Express routes are resolved across files, so a router mounted with app.use('/prefix', ...) gets its real URL.
    express_routes, express_unknown, routing = record_routes.express(sources)
    for r in express_routes:
        f = feature(r["file"], f"{r['method']} {r['path']}", ["backend"], r["line"])
        routes.append(dict(f, method=r["method"], local_path=r["local_path"]))
        features.append(f)
    unknown.extend(express_unknown)
    flagged = {u["path"] for u in express_unknown}
    for name, source in sorted(sources.items()):
        signals = record_routes.behavior_signals(source)
        if signals:
            unknown.append({"path": name, "reason": f"Behavior outside routes and screens ({', '.join(signals)}): "
                                                    "inventory it"})
        elif name not in featured and name not in routing and name not in flagged:
            supporting.append({"path": name})
    for prefix, count in sorted(excluded.items()):
        kind = ("CI and deployment definitions: inventory the deployment topology" if prefix.endswith(".github/")
                else "Excluded as generated or vendored code: confirm nothing in scope lives here")
        unknown.append({"path": prefix, "reason": f"{kind} ({count} files, not parsed)"})
    by_id = {f["feature_id"]: f for f in features}
    return {"schema_version": V, "source_commit": sha, "features": list(by_id.values()), "routes": routes,
            "screens": screens, "dependencies": deps, "integrations": integration, "unknowns": unknown,
            "supporting": supporting,
            "database_paths": db, "lock_blobs": locks}


def pair_for(f, platform_name, sha):
    return {"feature_id": f["feature_id"], "platform": platform_name, "source_commit": sha,
            "required": True, "status": "not_started", "target_commit": None, "tests": [],
            "evidence": [], "specification": f["specification"], "approved_deviations": [],
            "review": None, "blocker": None}


def discover(args, root):
    index = read(root, "inventory/features.json")
    sha = index.get("source_commit") or head(root)
    data = inventory(root, sha)
    if index.get("source_commit"):
        # Preserve analyst annotations and manually added features.
        require({f["feature_id"] for f in data["features"]} <= {f.get("feature_id") for f in object_list(index, "features")},
                "Discovered features were removed from the inventory")
    else:
        index = {k: data[k] for k in ("schema_version", "source_commit", "features", "unknowns")}
    matrix = read(root, "parity-matrix.json")
    rows = object_list(matrix, "entries")
    present = {(r.get("feature_id"), r.get("platform")) for r in rows}
    for f in index["features"]:
        file = doc(root, f["specification"])
        if not file.exists():
            content = (f"# {f['label']}\n\nSource evidence at `{sha}` in `{f['source_path']}` "
                       f"line {f['line']}.\n\nDraft. Record observed success, failure, permissions, "
                       "data effects, platform states and approved acceptance tests before implementation.\n")
            atomic(file, content.encode())
        for name in f["platforms"]:
            if (f["feature_id"], name) not in present:
                rows.append(pair_for(f, name, sha))
    save(root, "parity-matrix.json", matrix)
    for key in ("routes", "screens", "dependencies", "integrations", "supporting"):
        existing = doc(root, f"inventory/{key}.json")
        if not existing.exists() or not read(root, f"inventory/{key}.json").get("source_commit"):
            save(root, f"inventory/{key}.json", {"schema_version": V, "source_commit": sha, key: data[key]})
    db = doc(root, "inventory/database.md")
    if db.read_text() == "# Database inventory\n":
        atomic(db, ("# Database inventory\n\n" + "\n".join(f"- `{x}`" for x in data["database_paths"]) +
                    "\n\nReview schema, transactions, existing migrations, backups and restore evidence.\n").encode())
    save(root, "inventory/features.json", index)
    return {"source_commit": sha, "features": len(index["features"]), "pairs": len(rows), "unknowns": len(index["unknowns"]),
            "supporting": len(data["supporting"])}


def baseline(args, root):
    index = read(root, "inventory/features.json")
    sha = index.get("source_commit")
    require(sha, "Run discover before baseline")
    obj = read(root, "baseline.json")
    if obj.get("source_commit"):
        require(obj["source_commit"] == sha, "Baseline source differs from inventory")
        return obj
    data = inventory(root, sha)
    tools = {"python": sys.version.split()[0], "os": platform.system(), "machine": platform.machine()}
    for exe in ("git", "node", "rustc", "cargo"):
        found = shutil.which(exe)
        if found:
            p = subprocess.run([found, "--version"], cwd=root, capture_output=True, timeout=10)
            if not p.returncode:
                tools[exe] = p.stdout.decode(errors="replace").strip()[:160]
    obj.update(source_commit=sha, lockfile_git_blobs=data["lock_blobs"], toolchain=tools,
               required_pairs=sorted([f["feature_id"], p] for f in index["features"] for p in f["platforms"]))
    save(root, "baseline.json", obj)
    return obj
