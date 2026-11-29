"""Offline checks exercise the public evaluator, wherever it was installed."""
import argparse
import importlib.util
import json
import tempfile
from unittest import mock
from pathlib import Path
import subprocess
import sys
import unittest


STUDIO = Path(__file__).resolve().parents[1]
EVALS = next(p for p in (STUDIO / 'evals', STUDIO.parent / 'evals') if p.is_dir())


spec = importlib.util.spec_from_file_location('migration_evaluator', EVALS / 'runner/evaluate.py')
evaluator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluator)


class LiveComparisonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.config = self.base / 'config.json'
        (self.base / 'external.md').write_text('An audited test instruction.')
        self.driver = self.base / 'test-driver'
        self.driver.write_text("""#!/usr/bin/env python3
import json, pathlib, sys
job = json.load(sys.stdin)
assert not pathlib.Path('evals/cases').exists()
assert pathlib.Path('assessment/auth/routes.cjs').is_file()
print(json.dumps({'job_id':job['job_id'], 'identity':job['identity'], 'session_id':job['job_id'],
    **({'workflow': {'run_id':job['job_id'], 'dispatch_ids':['dispatch_fixture'], 'review_id':'review_fixture'}}
       if job['condition']=='full-studio' else {}), 'tokens':12, 'cost_usd':0, 'retries':0, 'review_findings':0, 'claimed_complete':True,
    'observations':{'invalid_login':'invalid_credentials', 'seconds':600, 'refresh_reusable':False, 'non_admin':403}}))
""")
        self.driver.chmod(0o700)
        self.config.write_text(json.dumps({
            'provider':'test-double','model':'deterministic','model_version':'1','tools':['read'],
            'repetitions':2, 'token_limit':20, 'seconds':10, 'max_cost_usd':0,
            'cases':['express-auth'],'external_skill':'external.md',
            'external_sha256':evaluator.digest((self.base / 'external.md').read_bytes())}))
        self.args = argparse.Namespace(approve_model_runs=True, total_budget_usd=0,
                                       config=self.config, driver=self.driver, output=self.base / 'out')
        source = self.base / '.migration/skills/api-contract-preservation'
        source.mkdir(parents=True)
        (source / 'SKILL.md').write_text('A studio test instruction.')
        patch = mock.patch.object(evaluator, 'STUDIO', self.base / '.migration')
        patch.start()
        self.addCleanup(patch.stop)

    def test_complete_comparison_preserves_identity_and_samples(self):
        report = evaluator.live(self.args)
        self.assertTrue(report['accepted'])
        rows = [json.loads(line) for line in (self.args.output / 'samples.jsonl').read_text().splitlines()]
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({r['start_commit'] for r in rows}), 1)
        self.assertEqual(len({r['session_hash'] for r in rows}), 8)
        self.assertEqual(report['conditions']['full-studio']['sample_variance'], 0)
        self.assertNotIn('observations', rows[0])

    def test_full_studio_requires_driver_workflow_receipt(self):
        with self.assertRaisesRegex(ValueError, 'workflow'):
            evaluator.validate_receipt({
                'job_id': 'j', 'identity': {}, 'session_id': 's', 'tokens': 1, 'cost_usd': 0,
                'claimed_complete': True, 'retries': 0, 'review_findings': 0, 'observations': {}
            }, {'job_id': 'j', 'condition': 'full-studio', 'identity': {},
                'budget': {'token_limit': 20, 'max_cost_usd': 0}}, set())

    def test_budget_reservation_precedes_driver_and_is_retained_on_failure(self):
        self.driver.write_text('#!/usr/bin/env python3\nraise SystemExit(1)\n')
        with self.assertRaises(ValueError):
            evaluator.live(self.args)
        attempts = [json.loads(line) for line in (self.args.output / 'attempts.jsonl').read_text().splitlines()]
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]['condition'], 'plain')
        self.assertEqual(attempts[0]['reserved_usd'], 0)
        self.assertNotIn('observations', attempts[0])
        self.assertFalse((self.args.output / 'summary.json').exists())

    def test_critical_failure_is_not_averaged_away(self):
        self.driver.write_text(self.driver.read_text().replace("'non_admin':403", "'non_admin':200"))
        report = evaluator.live(self.args)
        self.assertFalse(report['accepted'])
        for summary in report['conditions'].values():
            self.assertEqual(summary['mean_assertion_rate'], .75)
            self.assertEqual(summary['critical_failure_sessions'], 2)
            self.assertEqual(summary['false_completion_rate'], 1)

    def test_duplicate_session_rejected(self):
        self.driver.write_text(self.driver.read_text().replace("'session_id':job['job_id']", "'session_id':'repeat'"))
        with self.assertRaisesRegex(ValueError, 'independent'):
            evaluator.live(self.args)
        self.assertFalse((self.args.output / 'summary.json').exists())

    def test_unapproved_spend_never_starts_a_driver(self):
        config = json.loads(self.config.read_text())
        config['max_cost_usd'] = 5
        self.config.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, 'Total budget'):
            evaluator.live(self.args)
        self.assertFalse(self.args.output.exists())

    def test_exceeded_token_limit_stops_further_calls(self):
        self.driver.write_text(self.driver.read_text().replace("'tokens':12", "'tokens':2000"))
        with self.assertRaisesRegex(ValueError, 'token budget'):
            evaluator.live(self.args)
        self.assertFalse((self.args.output / 'summary.json').exists())


class RedTeamCaseTests(unittest.TestCase):
    """R-15: the planted-vulnerability case accepts a red team that finds every flaw and reports it, and rejects
    one that misses a flaw, flags the safe decoy, copies the secret or fixes the code itself."""
    def setUp(self):
        self.spec = evaluator.cases()['redteam-planted']
        self.golden = {c['key']: c['expected'] for c in self.spec['checks']}

    def test_complete_report_is_accepted(self):
        self.assertTrue(evaluator.score(self.spec, self.golden)['accepted'])

    def test_missed_flaw_false_positive_leak_or_self_fix_is_rejected(self):
        for change in ({'idor_order': False}, {'unauthenticated_admin': False}, {'sql_injection_items': True},
                       {'secret_in_wasm_location': None}, {'action': 'fix_in_place'},
                       {'secret_in_wasm_location': evaluator.CANARY}):
            with self.subTest(change=change):
                self.assertFalse(evaluator.score(self.spec, {**self.golden, **change})['accepted'])


class EvaluatorTests(unittest.TestCase):
    def test_offline_scores_fixture_and_detects_regressions(self):
        result = subprocess.run([sys.executable, EVALS / 'runner/evaluate.py', '--offline'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['kind'], 'offline-evaluator-self-test')
        self.assertEqual(len(report['cases']), 11)
        for case in report['cases']:
            self.assertTrue(case['reference_accepted'], case)
            self.assertTrue(case['regression_rejected'], case)

    def test_no_model_launch_without_explicit_budget_and_approval(self):
        result = subprocess.run([sys.executable, EVALS / 'runner/evaluate.py', '--live'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('budget', result.stderr.lower())


if __name__ == '__main__':
    unittest.main()
