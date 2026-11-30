"""Regressions for the loopback pilot's process isolation and result reporting."""
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
EVALS = next(p for p in (STUDIO / 'evals', STUDIO.parent / 'evals') if p.is_dir())
spec = importlib.util.spec_from_file_location('migration_pilot', EVALS / 'runner/pilot.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class PilotTest(unittest.TestCase):
    def test_services_receive_only_explicit_database_urls(self):
        child = (
            "import os, pathlib, time; "
            "pathlib.Path('seen').write_text(os.environ.get('DATABASE_URL', 'absent')); "
            "pathlib.Path(os.environ['PORT_FILE']).write_text('12345'); "
            "time.sleep(30)"
        )
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DATABASE_URL='unrelated-host'):
            work = Path(tmp)
            for env, expected in [({}, 'absent'), ({'DATABASE_URL': 'fixture-db'}, 'fixture-db')]:
                with pilot.service([sys.executable, '-c', child], work, env):
                    self.assertEqual((work / 'seen').read_text(), expected)

    def test_measured_failure_and_required_skip_exit_nonzero(self):
        for wasm, args, expected in [
            ('passed', ['--require-platform', 'wasm32-shared-core'], 0),
            ('failed', [], 1),
            ('unmeasured', [], 0),
            ('unmeasured', ['--require-platform', 'wasm32-shared-core'], 1),
        ]:
            with self.subTest(wasm=wasm, required=bool(args)):
                report = {'platforms': {'wasm32-shared-core': wasm}}
                with patch.object(pilot, 'run', return_value=report), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(pilot.main(args), expected)
                self.assertEqual(json.loads(out.getvalue()), report)

    def test_container_engine_pinned_to_local_host(self):
        self.assertEqual(pilot.local_engine('docker'), ['docker', '--context', 'default'])
        self.assertEqual(pilot.local_engine('podman'), ['podman', '--remote=false'])


class PilotHttpTest(unittest.TestCase):
    """F-8: the comparator talks to the loopback endpoint itself and compares JSON types exactly."""

    def setUp(self):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith('/api/items'):
                    self.send_response(302)
                    self.send_header('Location', '/elsewhere')
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(b'{"redirect": true}')
                else:
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(b'{"items": []}')

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f'http://127.0.0.1:{self.server.server_address[1]}'

    def test_redirects_are_observed_not_followed_and_proxies_ignored(self):
        unreachable = 'http://127.0.0.1:9'
        with patch.dict(os.environ, {'HTTP_PROXY': unreachable, 'http_proxy': unreachable, 'NO_PROXY': '', 'no_proxy': ''}):
            observed = pilot.call(self.base, 'GET', '/api/items')
        self.assertEqual(observed, [302, 'application/json', {'redirect': True}])

    def test_json_comparison_is_type_exact(self):
        self.assertTrue(pilot.same([200, 'application/json', {'id': 1}], [200, 'application/json', {'id': 1}]))
        self.assertFalse(pilot.same([200, 'application/json', {'id': True}], [200, 'application/json', {'id': 1}]))
        self.assertFalse(pilot.same({'total': 1.0}, {'total': 1}))
        self.assertFalse(pilot.same({'name': None}, {}))
