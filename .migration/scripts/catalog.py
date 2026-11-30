"""Validate first-party instructions and materialize reviewed, locked Markdown packs."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.request

from distribution import read, safe_path

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ROLES = {"director", "analyst", "rust", "client", "qa", "release", "redteam"}
CLIENTS = (".agents", ".claude")


def load(root, name):
    path = safe_path(root, name)
    return json.loads(path.read_bytes())


def packs(root):
    manifest = load(root, ".migration/integrations/skill-packs/manifest.json")
    if manifest.get("version") != 1:
        raise ValueError("Unsupported skill manifest version")
    result = {}
    for pack in manifest["packs"]:
        if (not SLUG.fullmatch(pack["id"]) or pack["id"] in result or
                not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", pack["repository"]) or
                not re.fullmatch(r"[a-f0-9]{40}", pack["revision"]) or
                set(pack["clients"]) != {"codex", "claude"} or not set(pack["roles"]) <= ROLES):
            raise ValueError("Invalid upstream skill pin")
        for skill in pack["skills"]:
            if not SLUG.fullmatch(skill["id"]):
                raise ValueError("Invalid upstream skill ID")
            names = [f["name"] for f in skill["files"]]
            if len(names) != len(set(names)) or not {"SKILL.md", "LICENSE"} <= set(names):
                raise ValueError("Missing skill instructions or license")
            for f in skill["files"]:
                if (not re.fullmatch(r"LICENSE|(references/)?[A-Za-z0-9_-]+\.md", f["name"]) or
                        not re.fullmatch(r"[a-zA-Z0-9_./-]+", f["path"]) or
                        any(part in {".", "..", ""} for part in f["path"].split("/")) or
                        not re.fullmatch(r"[a-f0-9]{64}", f["sha256"])):
                    raise ValueError("Unsafe upstream artifact")
        result[pack["id"]] = pack
    return result


def validate(root):
    roles = load(root, ".migration/integrations/role-skills.json")
    if set(roles) != ROLES:
        raise ValueError("Role catalog incomplete")
    skill_ids = {s for values in roles.values() for s in values}
    base = safe_path(root, ".migration/skills")
    if set(p.name for p in base.iterdir() if p.is_dir()) != skill_ids:
        raise ValueError("Role skills and installed catalog differ")
    installed = (root / ".migration/managed.json").is_file()
    for role in ROLES:
        if not safe_path(root, f".migration/agents/{role}.md").is_file() or not roles[role]:
            raise ValueError(f"Incomplete role {role}")
    for slug in sorted(skill_ids):
        if not SLUG.fullmatch(slug):
            raise ValueError(f"Invalid skill id {slug}")
        skill = safe_path(root, f".migration/skills/{slug}/SKILL.md").read_text(encoding="utf-8")
        if not re.match(rf"---\nname: {re.escape(slug)}\ndescription: [^\n]+\n---\n", skill):
            raise ValueError(f"Invalid skill frontmatter in {slug}")
        if installed:
            for client in CLIENTS:
                path = safe_path(root, f"{client}/skills/{slug}/SKILL.md")
                if read(path) != skill.encode():
                    raise ValueError(f"Client skill differs from canonical instructions: {path}")
    for kind, name in (("source", "react-native-express-next"), ("target", "rust-native-leptos")):
        data = load(root, f".migration/profiles/{kind}/{name}.json")
        if data.get("id") != name or data.get("version") != 1:
            raise ValueError(f"Invalid {kind} profile")
    return {"roles": len(roles), "skills": len(skill_ids), "optional_packs": list(packs(root))}


def create_once(path, data):
    """Publish complete bytes without replacing a concurrent creator's file."""
    if read(path) == data:
        return
    if path.exists():
        raise ValueError(f"Existing file has different contents: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        out.write(data)
    try:
        os.chmod(tmp, 0o644)
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def fetch(url):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise ValueError("Unexpected redirect for pinned artifact")
    with urllib.request.build_opener(NoRedirect).open(url, timeout=20) as response:
        return response.read(1024 * 1024 + 1)


def prepare_pack(host, source, pack_id, apply):
    pack = packs(source).get(pack_id)
    if pack is None:
        raise ValueError(f"Unknown pack {pack_id}")
    base = pack["repository"].replace("https://github.com/", "https://raw.githubusercontent.com/")
    artifacts, needed = [], {}
    for skill in pack["skills"]:
        for f in skill["files"]:
            url = f"{base}/{pack['revision']}/{f['path']}"
            artifacts.append({"url": url, "sha256": f["sha256"], "skill": skill["id"]})
            for client in CLIENTS:
                path = safe_path(host, f"{client}/skills/{skill['id']}/{f['name']}")
                previous = read(path)
                if previous is not None:
                    if hashlib.sha256(previous).hexdigest() != f["sha256"]:
                        raise ValueError(f"Optional pack conflicts with {path}")
                else:
                    needed.setdefault((url, f["sha256"]), []).append(path)
    if apply:
        content = {}
        for url, expected in needed:
            data = fetch(url)
            if len(data) > 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"Pinned artifact checksum mismatch at {url}")
            content[url] = data
        for (url, _), paths in needed.items():
            for path in paths:
                create_once(path, content[url])
    return {"pack": pack_id, "applied": apply, "artifacts": artifacts}
