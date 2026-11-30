"""Compare the bundled Express / Next and Axum / Leptos fixtures over loopback, and over a disposable PostgreSQL."""
import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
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

# PostgreSQL 17.12 (Debian), pinned by digest so collation and server behaviour cannot drift between runs.
POSTGRES_IMAGE = 'docker.io/library/postgres@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7'
SCHEMA = FIXTURE / 'db/schema.sql'


def product(id, sku, name, note=None):
    return {'id': id, 'sku': sku, 'name': name, 'note': note}


APPLE, MALAGA = product(2, 'SKU-2', 'apple crate', 'fragile'), product(3, 'SKU-3', 'Málaga map')
OAK, ZEBRA, INK = product(4, 'SKU-4', 'Oak stamp', 'seasonal'), product(1, 'SKU-1', 'Zebra pen'), product(5, 'SKU-5', 'Ink well')
QUILL = product(9, 'SKU-9', 'Quill')
# Run in order against a freshly seeded database per app; later cases see earlier writes. Covers database collation
# order, null versus omitted fields, offset pagination, input validation, unique-constraint errors and a transaction
# that must roll back as a whole (the final listing proves nothing partial was stored).
DB_EXPECTED = [
    ('page-1', 'GET', '?limit=2', None, 200, {'items': [APPLE, MALAGA], 'next_offset': 2}),
    ('trailing-slash', 'GET', '/?limit=2', None, 200, {'items': [APPLE, MALAGA], 'next_offset': 2}),
    ('page-2', 'GET', '?limit=2&offset=2', None, 200, {'items': [OAK, ZEBRA], 'next_offset': None}),
    ('bad-limit', 'GET', '?limit=abc', None, 400, {'error': 'invalid_page'}),
    ('limit-too-large', 'GET', '?limit=51', None, 400, {'error': 'invalid_page'}),
    ('repeated-limit', 'GET', '?limit=1&limit=2', None, 400, {'error': 'invalid_page'}),
    ('create-omitted-note', 'POST', '', {'sku': 'SKU-5', 'name': 'Ink well'}, 201, INK),
    ('duplicate-sku', 'POST', '', {'sku': 'SKU-1', 'name': 'Copy'}, 409, {'error': 'duplicate_sku'}),
    ('missing-name', 'POST', '', {'sku': 'SKU-7'}, 400, {'error': 'invalid_product'}),
    ('batch-rolls-back', 'POST', '/batch', {'items': [{'sku': 'SKU-8', 'name': 'Brass key'},
                                                      {'sku': 'SKU-2', 'name': 'Duplicate'}]},
     409, {'error': 'duplicate_sku'}),
    # Failed inserts still consume identity values (6, 7, 8): a replacement that pre-checks duplicates gets other ids.
    ('batch-creates', 'POST', '/batch', {'items': [{'sku': 'SKU-9', 'name': 'Quill', 'note': None}]},
     201, {'items': [QUILL]}),
    ('integrity', 'GET', '?limit=50', None, 200,
     {'items': [APPLE, INK, MALAGA, OAK, QUILL, ZEBRA], 'next_offset': None}),
]


@contextmanager
def service(command, cwd, extra_env=None):
    with tempfile.TemporaryDirectory() as tmp:
        port_file = Path(tmp) / 'port'
        env = os.environ.copy()
        env.pop('DATABASE_URL', None)
        env.update(extra_env or {}, PORT_FILE=str(port_file), NEXT_TELEMETRY_DISABLED='1')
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


def container_engine(preferred=None):
    if preferred and not shutil.which(preferred):
        raise RuntimeError(f'--container-engine {preferred} is not installed')
    return next((engine for engine in ([preferred] if preferred else ['podman', 'docker']) if shutil.which(engine)), None)


def local_engine(engine):
    if engine == 'docker':
        return ['docker', '--context', 'default']
    if engine == 'podman':
        return ['podman', '--remote=false']
    raise ValueError(f'Unsupported container engine: {engine}')


@contextmanager
def postgres(engine):
    """Start a throwaway PostgreSQL on loopback; yield a function that creates and seeds one database per app."""
    password = secrets.token_hex(16)
    engine_cmd = local_engine(engine)
    # Ignore remote contexts and service selectors inherited from the operator's shell.
    env = {key: value for key, value in os.environ.items()
           if key not in {'DOCKER_HOST', 'DOCKER_CONTEXT', 'CONTAINER_HOST', 'CONTAINER_CONNECTION'}}
    started = subprocess.run([*engine_cmd, 'run', '-d', '--rm', '-e', 'POSTGRES_PASSWORD', '-p', '127.0.0.1::5432',
                              POSTGRES_IMAGE], env={**env, 'POSTGRES_PASSWORD': password}, capture_output=True, text=True, timeout=900)
    if started.returncode:
        raise RuntimeError(f'{engine} could not start PostgreSQL: {started.stderr.strip()[-300:]}')
    container = started.stdout.strip()
    try:
        until = time.monotonic() + 90
        # TCP readiness: the image's init-time server listens on the Unix socket only.
        while subprocess.run([*engine_cmd, 'exec', container, 'pg_isready', '-q', '-h', '127.0.0.1', '-U', 'postgres'],
                             env=env, capture_output=True, timeout=30).returncode:
            if time.monotonic() > until:
                raise RuntimeError('PostgreSQL did not become ready within 90 s')
            time.sleep(.5)
        port = subprocess.run([*engine_cmd, 'port', container, '5432/tcp'], env=env, capture_output=True, text=True,
                              check=True, timeout=30).stdout.splitlines()[0].rsplit(':', 1)[1]
        psql = [*engine_cmd, 'exec', '-i', container, 'psql', '-q', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres']

        def database(name):
            # ICU root collation: the same order on every host, independent of the image's glibc locale data.
            subprocess.run(psql + ['-c', f"CREATE DATABASE {name} TEMPLATE template0 LOCALE_PROVIDER icu "
                                         "ICU_LOCALE 'und'"], env=env, capture_output=True, check=True, timeout=60)
            subprocess.run(psql + ['-d', name], env=env, input=SCHEMA.read_bytes(), capture_output=True, check=True, timeout=60)
            return f'postgres://postgres:{password}@127.0.0.1:{port}/{name}'
        yield database
    finally:
        subprocess.run([*engine_cmd, 'rm', '-f', container], env=env, capture_output=True, check=True, timeout=60)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # a 3xx is part of the contract under comparison; never follow it


# F-8: talk to the loopback endpoint itself: no proxy from the environment, no redirect following.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def same(observed, expected):
    """Type-exact JSON equality: true is not 1, 1.0 is not 1, null is not an omitted field."""
    canonical = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False)
    return canonical(observed) == canonical(expected)


def call(base, method, path, body=None, media_type='application/json'):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data=data, method=method,
                                     headers={'Content-Type': media_type} if data else {})
    try:
        response = OPENER.open(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read().decode('utf-8', 'replace')
        try:
            body = json.loads(raw)
        except ValueError:
            body = raw[:200]  # keep a readable mismatch for HTML error pages
        return [response.status, response.headers.get_content_type(), body]


def check_db(base):
    outcomes = {}
    sample = {'sku': 'TEXT-ONLY', 'name': 'Sample'}
    for name, suffix, data in [('create-requires-json', '', sample),
                               ('batch-requires-json', '/batch', {'items': [sample]})]:
        observed = call(base, 'POST', '/api/products' + suffix, data, 'text/plain')
        if not same(observed, [400, 'application/json', {'error': 'invalid_product'}]):
            raise ValueError(f'database {name} contract mismatch: {observed!r}')
        outcomes[name] = observed
    for name, method, suffix, body, status, expected in DB_EXPECTED:
        observed = call(base, method, '/api/products' + suffix, body)
        if not same(observed, [status, 'application/json', expected]):
            raise ValueError(f'database {name} contract mismatch at {base}: {observed!r} != {[status, expected]!r}')
        outcomes[name] = observed
    return outcomes


def check_api(base):
    outcomes = {}
    for name, query, status, body in EXPECTED:
        try:
            response = OPENER.open(base + '/api/items' + query, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            observed = [response.status, response.headers.get_content_type(), json.load(response)]
        expected = [status, 'application/json', {'items': body} if status == 200 else body]
        if not same(observed, expected):
            raise ValueError(f'{name} contract mismatch: {observed!r} != {expected!r}')
        outcomes[name] = observed
    return outcomes


SERVER_ONLY = ('axum', 'tokio', 'hyper', 'leptos', 'sqlx', 'tower')


def wasm_shared_core():
    """Gate E for the pilot: the portable crate compiles for wasm32 and pulls in no server-only dependency."""
    if not shutil.which('rustup'):
        return 'unmeasured', 'rustup unavailable to check wasm32 target'
    targets = subprocess.run(['rustup', 'target', 'list', '--installed'], cwd=REPLACEMENT,
                             capture_output=True, text=True, timeout=30)
    if targets.returncode:
        return 'failed', 'rustup target discovery failed'
    if 'wasm32-unknown-unknown' not in targets.stdout.split():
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


def run(binary, browser, engine=None):
    engine = container_engine(engine)
    with ExitStack() as stack:
        database = stack.enter_context(postgres(engine)) if engine else None
        old_env = {'DATABASE_URL': database('legacy')} if database else {}
        new_env = {'DATABASE_URL': database('replacement')} if database else {}
        old = stack.enter_context(service(['node', 'server.cjs'], LEGACY, old_env))
        new = stack.enter_context(service([str(binary.resolve())], REPLACEMENT, new_env))
        before, after = check_api(old), check_api(new)
        if not same(before, after):
            raise ValueError('API comparison failed')
        db_cases, pg, pg_detail = [], 'unmeasured', 'no podman or docker found'
        if database:
            db_before, db_after = check_db(old), check_db(new)
            if db_before != db_after:
                raise ValueError('database comparison failed')
            db_cases, pg, pg_detail = list(db_before), 'passed', f'{engine} {POSTGRES_IMAGE}, one seeded database per app'
        command = ['node', str(HERE / 'browser.mjs'), old, new]
        if browser:
            command += [str(browser.resolve())]
        report = json.loads(subprocess.check_output(command, text=True, timeout=70))
        wasm, wasm_detail = wasm_shared_core()
        return {'kind': 'live-loopback-pilot', 'api_cases': list(before), 'db_cases': db_cases, 'browser': report,
                'wasm_detail': wasm_detail, 'postgresql_detail': pg_detail,
                'platforms': {'linux-backend': 'passed' if sys.platform.startswith('linux') else 'unmeasured',
                              'chromium-ssr-web': 'passed', 'ios': 'unmeasured', 'android': 'unmeasured',
                              'wasm32-shared-core': wasm, 'wasm-csr-app': 'unmeasured', 'postgresql': pg}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=REPLACEMENT / 'target/debug/catalog')
    parser.add_argument('--browser', type=Path, help='Optional path to a Chromium executable')
    parser.add_argument('--container-engine', choices=['podman', 'docker'],
                        help='Engine for the disposable PostgreSQL (default: podman, else docker; none: unmeasured)')
    parser.add_argument('--require-platform', action='append', default=[],
                        choices=['linux-backend', 'chromium-ssr-web', 'wasm32-shared-core', 'postgresql'],
                        help='Return a failure if the specified pilot platform is unmeasured (repeatable)')
    args = parser.parse_args(argv)
    try:
        report = run(args.binary, args.browser, args.container_engine)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        outcomes = report['platforms']
        return int('failed' in outcomes.values() or any(outcomes[p] != 'passed' for p in args.require_platform))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
