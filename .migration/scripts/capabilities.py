"""Discover public capability metadata without opening a model conversation."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def orca_program():
    if os.environ.get("ORCA_CLI_COMMAND"):
        return os.environ["ORCA_CLI_COMMAND"]
    if os.environ.get("ORCA_DEV_REPO_ROOT"):
        return "orca-dev"
    return "orca-ide" if sys.platform.startswith("linux") and not os.getenv("ORCA_TERMINAL_HANDLE") else "orca"


def run(argv, *, cwd, payload=None, timeout=20):
    try:
        return subprocess.run(argv, cwd=cwd, input=payload, text=True, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"{argv[0]} {argv[1]} unavailable ({type(error).__name__})") from error


def codex_catalog(tmp):
    login = run(["codex","login","status"], cwd=tmp)
    if login.returncode or "logged in using chatgpt" not in (login.stdout + login.stderr).lower():
        raise ValueError("Codex needs an authenticated ChatGPT subscription for studio launches.")
    with subprocess.Popen(["codex", "app-server", "--listen", "stdio://"], cwd=tmp,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, encoding="utf-8") as process:
        def send(message):
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()

        def request(number, method, params):
            send({"id":number, "method":method, "params":params})
            for line in process.stdout:
                reply = json.loads(line)
                if reply.get("id") == number:
                    if "result" not in reply:
                        raise ValueError(f"Codex rejected {method}.")
                    return reply["result"]
            raise ValueError(f"Codex closed its catalog connection during {method}.")

        def read_models():
            request(1, "initialize", {"clientInfo":{"name":"migration-studio","version":"1"}})
            send({"method":"initialized"})
            models = {}
            default = None
            cursor = None
            for page in range(25):
                result = request(page+2, "model/list", {"limit":100, "cursor":cursor})
                for row in result["data"]:
                    if row.get("hidden") or not row.get("id"):
                        continue
                    models[row["id"]] = [e["reasoningEffort"] for e in row["supportedReasoningEfforts"]]
                    if row.get("isDefault"):
                        default = row["id"]
                cursor = result.get("nextCursor")
                if not cursor:
                    return {"models":models,"default":default,"source":"codex app-server model/list"}
            raise ValueError("Codex catalog exceeded its page limit.")

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(read_models)
            try:
                return future.result(timeout=20)
            except concurrent.futures.TimeoutError as exc:
                raise ValueError("Codex catalog timed out.") from exc
            finally:
                process.kill()


def claude_catalog(tmp):
    login = run(["claude","auth","status","--json"], cwd=tmp)
    account = json.loads(login.stdout or "{}")
    if login.returncode or not (account.get("loggedIn") and account.get("authMethod") == "claude.ai"
                                and account.get("apiProvider") == "firstParty"
                                and account.get("subscriptionType")):
        raise ValueError("Claude needs an authenticated first-party subscription for studio launches.")
    message = {"type":"control_request","request_id":"catalog","request":{"subtype":"initialize"}}
    args = ["claude","-p","--input-format","stream-json","--output-format","stream-json","--verbose",
            "--strict-mcp-config","--setting-sources","","--no-session-persistence"]
    result = run(args, cwd=tmp, payload=json.dumps(message) + "\n")
    for line in result.stdout.splitlines():
        response = json.loads(line)
        if response.get("request_id") != "catalog" and response.get("response",{}).get("request_id") != "catalog":
            continue
        rows = response.get("response",{}).get("response",{}).get("models",[])
        models = {}
        for row in rows:
            for name in (row.get("value"), row.get("resolvedModel")):
                if name:
                    models[name] = row.get("supportedEffortLevels",[])
        if result.returncode == 0 and models:
            return {"models":models, "default":"default" if "default" in models else None,
                    "source":"Claude Code initialize"}
    raise ValueError("Claude Code did not return a model catalog.")


def catalog(provider):
    charge_variables = {
        "codex":("OPENAI_API_KEY","CODEX_API_KEY","OPENAI_BASE_URL"),
        "claude":("ANTHROPIC_API_KEY","ANTHROPIC_AUTH_TOKEN","ANTHROPIC_BASE_URL",
                  "CLAUDE_CODE_USE_BEDROCK","CLAUDE_CODE_USE_VERTEX","CLAUDE_CODE_USE_FOUNDRY"),
    }
    if any(os.environ.get(name) for name in charge_variables[provider]):
        raise ValueError(f"{provider} has an API or custom endpoint override. Use a subscription-only environment.")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            return (codex_catalog if provider == "codex" else claude_catalog)(tmp)
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ValueError(f"{provider} could not verify the model catalog ({type(error).__name__}).") from error


SCOPES = {
    "studio": {"git","orca"},
    "legacy": {"node"},
    "backend": {"rustc","cargo"},
    "database": {"docker","sqlx"},
    "web-csr": {"cargo","wasm32-unknown-unknown","trunk"},
    "web-ssr": {"cargo","wasm32-unknown-unknown","cargo-leptos"},
    "browser-e2e": {"playwright"},
    "security": {"cargo","cargo-audit","cargo-deny"},
    "ios": {"xcodebuild","xcrun","cargo","uniffi-bindgen","aarch64-apple-ios"},
    "android": {"adb","Android SDK","Android NDK","cargo-ndk","cargo","uniffi-bindgen","aarch64-linux-android"},
}
OPTIONAL = {"codex","claude","npm","pnpm","yarn","bun","rustup","rustfmt","cargo-clippy",
            "rust-analyzer","cargo-nextest","cargo-audit","cargo-deny","cargo-fuzz","semgrep","zap.sh","maestro","gradle","k6",
            "wasm-bindgen","pod","podman","psql","caddy","xctrace"}
VERSION = {"git","orca","codex","claude","cargo","rustc","node","npm","docker"}


def doctor(args, root):
    scoped = getattr(args,"scope",None) or ["studio"]
    needed = set().union(*(SCOPES[s] for s in scoped))
    tools = {}
    with tempfile.TemporaryDirectory() as tmp:
        targets = set()
        if shutil.which("rustup"):
            result = run(["rustup","target","list","--installed"], cwd=tmp)
            if not result.returncode:
                targets = set(result.stdout.split())
        sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
        ndk = os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT")
        side_by_side = Path(sdk)/"ndk" if sdk else None
        for name in sorted(OPTIONAL.union(*SCOPES.values())):
            binary = shutil.which(orca_program() if name == "orca" else name)
            available = bool(binary)
            if name in {"wasm32-unknown-unknown","aarch64-apple-ios","aarch64-linux-android"}:
                available = name in targets
            elif name == "Android SDK":
                available = bool(sdk and Path(sdk).is_dir())
            elif name == "Android NDK":
                available = bool(ndk and (Path(ndk)/"source.properties").is_file()
                                 or side_by_side and any(side_by_side.glob("*/source.properties")))
            row = {"available":available,"required":name in needed}
            if binary and name in VERSION:
                try:
                    result = run([binary,"--version"],cwd=tmp,timeout=5)
                    if result.returncode == 0 and result.stdout.strip():
                        row["version"] = result.stdout.splitlines()[0][:140]
                except ValueError:
                    row["version"] = None
            tools[name] = row
    return {"scopes":scoped,"tools":tools,"rust_targets":sorted(targets),
            "missing_required":sorted(name for name in needed if not tools[name]["available"]),
            "platform_tests":"not run"}
