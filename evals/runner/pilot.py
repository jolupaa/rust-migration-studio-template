"""Compare the bundled Express / Next and Axum / Leptos fixtures over loopback."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request


HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / 'fixtures/catalog'
LEGACY = FIXTURE / 'legacy'
REPLACEMENT = FIXTURE / 'replacement'
EXPECTED = [
    ('default', '', 200, [{'id': 11, 'name': 'Field notes', 'category': 'paper'},
                           {'id': 20, 'name': 'Málaga map', 'category': 'paper'},
                           {'id': 31, 'name': 'Oak stamp', 'category': 'wood'}]),
    ('filter', '?category=wood', 200, [{'id': 31, 'name': 'Oak stamp', 'category': 'wood'}]),
    ('empty', '?category=metal', 200, []),
    ('invalid', '?category=unknown', 400, {'error': 'invalid_category'}),
    ('duplicate', '?category=wood&category=paper', 400, {'error': 'invalid_category'}),
]


@contextmanager
def service(command, cwd):
    with tempfile.TemporaryDirectory() as tmp:
        port_file = Path(tmp) / 'port'
        env = {**os.environ, 'PORT_FILE': str(port_file), 'NEXT_TELEMETRY_DISABLED': '1'}
        # A port file avoids guessing a free port between allocation and bind.
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=sys.stderr, start_new_session=(os.name == 'posix'))
        try:
            until = time.monotonic() + 45
            while time.monotonic() < until and process.poll() is None:
                if port_file.exists() and re.fullmatch(r'\d+', port_file.read_text()):
                    break
                time.sleep(.05)
            else:
                raise RuntimeError(f'{command[0]} did not start. Build the fixture as described in evals/README.md.')
            yield 'http://127.0.0.1:' + port_file.read_text()
        finally:
            if process.poll() is None:
                if os.name == 'posix':
                    os.killpg(process.pid, signal.SIGTERM)
                else:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def check_api(base):
    outcomes = {}
    for name, query, status, body in EXPECTED:
        try:
            response = urllib.request.urlopen(base + '/api/items' + query, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            observed = [response.status, response.headers.get_content_type(), json.load(response)]
        expected = [status, 'application/json', {'items': body} if status == 200 else body]
        if observed != expected:
            raise ValueError(f'{name} contract mismatch: {observed!r} != {expected!r}')
        outcomes[name] = observed
    return outcomes


SERVER_ONLY = ('axum', 'tokio', 'hyper', 'leptos', 'sqlx', 'tower')


def wasm_shared_core():
    """Gate E for the pilot: the portable crate compiles for wasm32 and pulls in no server-only dependency."""
    if subprocess.run(['rustup', 'target', 'list', '--installed'], capture_output=True, text=True).stdout.split().count('wasm32-unknown-unknown') == 0:
        return 'unmeasured', 'wasm32-unknown-unknown target not installed'
    check = subprocess.run(['cargo', 'check', '--locked', '-p', 'catalog-domain', '--target', 'wasm32-unknown-unknown'],
                           cwd=REPLACEMENT, capture_output=True, text=True, timeout=600)
    if check.returncode:
        return 'failed', check.stderr[-500:]
    tree = subprocess.run(['cargo', 'tree', '--locked', '-p', 'catalog-domain', '--target', 'wasm32-unknown-unknown',
                           '-e', 'normal', '--prefix', 'none'], cwd=REPLACEMENT, capture_output=True, text=True, timeout=120)
    leaked = sorted({line.split()[0] for line in tree.stdout.splitlines() if line.split() and line.split()[0] in SERVER_ONLY})
    if tree.returncode or leaked:
        return 'failed', f'server-only dependencies in the wasm tree: {leaked}'
    return 'passed', 'cargo check -p catalog-domain --target wasm32-unknown-unknown; no server-only dependencies'


def run(binary, browser):
    with service(['node', 'server.cjs'], LEGACY) as old, service([str(binary.resolve())], REPLACEMENT) as new:
        before, after = check_api(old), check_api(new)
        if before != after:
            raise ValueError('API comparison failed')
        command = ['node', str(HERE / 'browser.mjs'), old, new]
        if browser:
            command += [str(browser.resolve())]
        report = json.loads(subprocess.check_output(command, text=True, timeout=70))
        wasm, wasm_detail = wasm_shared_core()
        return {'kind': 'live-loopback-pilot', 'api_cases': list(before), 'browser': report, 'wasm_detail': wasm_detail,
                'platforms': {'linux-backend': 'passed' if sys.platform.startswith('linux') else 'unmeasured',
                              'chromium-ssr-web': 'passed', 'ios': 'unmeasured', 'android': 'unmeasured',
                              'wasm32-shared-core': wasm, 'wasm-csr-app': 'unmeasured', 'postgresql': 'unmeasured'}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=REPLACEMENT / 'target/debug/catalog')
    parser.add_argument('--browser', type=Path, help='Optional path to a Chromium executable')
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.binary, args.browser), ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
