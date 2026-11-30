"""Express route and mount resolution, and behavior signals, for static discovery.

Reads committed source text only; no repository code is imported or executed. Routers mounted with
`app.use('/prefix', router)` (ES `import` or CommonJS `require`, including inline `require(...)` and nested
`router.use`) are inventoried under their real URL. Anything that cannot be resolved statically is reported as an
unknown rather than guessed.
"""
import posixpath
import re

VERBS = "get|put|post|patch|delete|head|options|all"
RECEIVER = r"(?:app|router|[A-Za-z_$][\w$]*Router)"
ROUTE = re.compile(rf"\b({RECEIVER})\s*\.\s*({VERBS})\s*\(\s*([\"'`])(/[^\"'`$]*)\3")
DYNAMIC_ROUTE = re.compile(rf"\b{RECEIVER}\s*\.\s*(?:{VERBS})\s*\(\s*(?:(?![\"'`/)\s])|`[^`]*\$\{{)")
USE = re.compile(rf"\b({RECEIVER})\s*\.\s*use\s*\(")
IMPORT = re.compile(r"""^\s*import\s+([A-Za-z_$][\w$]*)\s*(?:,\s*\{[^}]*\})?\s+from\s+["'](\.{1,2}/[^"']+)["']""", re.M)
REQUIRE = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*require\(\s*["'](\.{1,2}/[^"']+)["']\s*\)""")
INLINE_REQUIRE = re.compile(r"""require\(\s*["'](\.{1,2}/[^"']+)["']\s*\)""")
LITERAL = re.compile(r"""^\s*(["'`])(/[^"'`$]*)\1\s*$""")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")
EXTENSIONS = (".js", ".cjs", ".mjs", ".ts", ".jsx", ".tsx")
SIGNALS = (
    ("realtime events", re.compile(r"\b(?:io|socket|ws|wss)\s*\.\s*on\s*\(|\bnew\s+(?:Server|WebSocketServer)\s*\(")),
    ("background or scheduled work",
     re.compile(r"\bsetInterval\s*\(|\bcron\.schedule\s*\(|\bnew\s+(?:Worker|Queue)\s*\(|\bscheduleJob\s*\(")),
    ("server actions", re.compile(r"""^\s*["']use server["']""", re.M)),
    ("navigation registers screens", re.compile(r"\b(?:Stack|Tab|Drawer)\.Screen\b|\bcreate\w*Navigator\s*\(")),
    ("process lifecycle hooks", re.compile(r"\bprocess\.on\s*\(")),
)


def behavior_signals(source):
    """Kinds of behavior outside routes and screens that a file shows, for example realtime events."""
    return [name for name, pattern in SIGNALS if pattern.search(source)]


def join(*parts):
    return "/" + "/".join(p.strip("/") for p in parts if p and p.strip("/"))


def call_args(source, start, limit=4000):
    """Top-level arguments of the call whose '(' ends at `start`; strings and nested calls are skipped."""
    args, depth, quote, i, begin = [], 1, None, start, start
    while i < len(source) and i - start < limit:
        c = source[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                args.append(source[begin:i])
                return [a for a in args if a.strip()]
        elif c == "," and depth == 1:
            args.append(source[begin:i])
            begin = i + 1
        i += 1
    return [a for a in args if a.strip()]


def resolve(importer, spec, names):
    base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec))
    if base == ".." or base.startswith("../"):
        return None
    for candidate in (base, *(base + e for e in EXTENSIONS), *(f"{base}/index{e}" for e in EXTENSIONS)):
        if candidate in names:
            return candidate
    return None


def express(sources):
    """Resolve Express routes across files.

    Returns (routes, unknowns, routing_files). Each route is a dict with file, line, method, path (the real URL when the
    router's mounts are known) and local_path (as written in the file)."""
    names = set(sources)
    defs, mounts, unknown = {}, [], []
    for name, source in sources.items():
        line = lambda pos, s=source: s.count("\n", 0, pos) + 1
        defs[name] = [(m.group(1), m.group(2).upper(), m.group(4), line(m.start())) for m in ROUTE.finditer(source)]
        if DYNAMIC_ROUTE.search(source):
            unknown.append({"path": name, "reason": "A route path is not a literal: inventory these routes by hand"})
        bindings = dict(IMPORT.findall(source))
        bindings.update(REQUIRE.findall(source))

        def targets(expression):
            specs = INLINE_REQUIRE.findall(expression) + [bindings[i] for i in IDENT.findall(expression) if i in bindings]
            return [t for t in (resolve(name, s, names) for s in specs) if t]

        for m in USE.finditer(source):
            args = call_args(source, m.end())
            if not args:
                continue
            literal = LITERAL.match(args[0])
            if literal:
                prefix, rest = literal.group(2), args[1:]
            elif targets(args[0]):
                prefix, rest = "", args          # app.use(router): mounted at the root
            else:
                prefix, rest = None, args[1:]    # non-literal prefix
            for target in [t for a in rest for t in targets(a)]:
                mounts.append((name, m.group(1), prefix, target, line(m.start())))
    routers = {n for n, d in defs.items() if d} | {m[0] for m in mounts}
    mounts = [m for m in mounts if m[3] in routers]
    for source_file, _, prefix, target, ln in mounts:
        if prefix is None:
            unknown.append({"path": source_file, "reason": f"Router {target} is mounted under a prefix that is not a "
                                                           f"literal (line {ln}): inventory its URLs by hand"})

    def absolute(file, seen):
        found = set()
        for source_file, receiver, prefix, target, _ in mounts:
            if target != file or prefix is None or source_file in seen:
                continue
            if receiver == "app":
                found.add(join(prefix))
            else:
                found.update(join(p, prefix) for p in absolute(source_file, seen | {file}))
        return found

    routes, unmounted = [], set()
    for name, items in defs.items():
        prefixes = None
        for receiver, method, path, ln in items:
            if receiver == "app":
                routes.append({"file": name, "line": ln, "method": method, "path": join(path), "local_path": path})
                continue
            if prefixes is None:
                prefixes = sorted(absolute(name, frozenset()))
            if not prefixes:
                unmounted.add(name)
                routes.append({"file": name, "line": ln, "method": method, "path": path, "local_path": path})
            for p in prefixes:
                routes.append({"file": name, "line": ln, "method": method, "path": join(p, path), "local_path": path})
    for name in sorted(unmounted):
        unknown.append({"path": name, "reason": "Router routes are not mounted by a resolvable app.use(); their real "
                                                "URLs are unknown"})
    routing = routers | {m[3] for m in mounts}
    return routes, unknown, routing
