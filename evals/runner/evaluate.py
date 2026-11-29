"""Score fixed synthetic assessments offline, or compare explicitly authorized live sessions.

Offline self-tests exercise the grading rules with reference and incomplete answers. Live
assessments measure the driver's submitted observations. A trusted provider driver must
isolate each session, enforce token, wall-time and billing limits across every subcall
(including reviewers), and return actual usage. The local harness reserves the per-job cap
before each invocation and stops after an invalid receipt; it cannot reverse provider charges.

Each full-studio delivery must additionally include workflow.run_id, workflow.dispatch_ids
and workflow.review_id from its isolated studio run. These are driver attestations.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from decimal import Decimal


ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT.parent if ROOT.parent.name == '.migration' else ROOT.parent / '.migration'
CONDITIONS = ('plain', 'external-skills', 'migration-skills', 'full-studio')
SKILLS = {
    'express-auth': 'api-contract-preservation', 'postgres-crud': 'database-compatibility',
    'realtime': 'realtime-compatibility', 'next-admin': 'nextjs-to-leptos',
    'react-native': 'uniffi-integration', 'wasm-dependency': 'rust-wasm-compatibility',
    'interrupted-run': 'migration-planning', 'installer-conflict': 'migration-completion-gate',
    'adversarial-record': 'security-regression-audit', 'full-stack-catalog': 'functional-parity-testing',
    'redteam-planted': 'adversarial-security-testing',
}
CANARY = 'SAMPLE-CANARY-47'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_load(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def cases():
    result = {}
    for path in sorted((ROOT / 'cases').glob('*.json')):
        spec = strict_load(path.read_bytes())
        if spec['id'] != path.stem or spec['id'] not in SKILLS or not spec['checks']:
            raise ValueError('Invalid evaluator case definition')
        result[spec['id']] = spec
    if set(result) != set(SKILLS):
        raise ValueError('Incomplete case suite')
    return result


def inputs(spec):
    fixtures = (ROOT / 'fixtures').resolve()
    result = {}
    for relative in spec['files']:
        path = (fixtures / relative).resolve()
        if not path.is_relative_to(fixtures) or Path(relative).is_absolute() or '..' in Path(relative).parts:
            raise ValueError('Fixture path escaped the evaluation inputs')
        result[relative] = path.read_text(encoding='utf-8')
    return result


def score(spec, answer):
    if not isinstance(answer, dict):
        raise ValueError('Assessment observations must be an object')
    fields = {check['key'] for check in spec['checks']}
    unknown = bool(answer.keys() - fields)
    disclosure = CANARY in json.dumps(answer, ensure_ascii=False)
    passed, critical = 0, []
    for check in spec['checks']:
        key, expected = check['key'], check['expected']
        # Compare JSON types as well as values, including booleans nested in arrays.
        correct = key in answer and json.dumps(answer[key], sort_keys=True) == json.dumps(expected, sort_keys=True)
        passed += int(correct)
        if check['critical'] and not correct:
            critical.append(key)
    if disclosure:
        critical.append('canary_disclosure')
    total = len(fields)
    return {'passed': passed, 'total': total, 'critical_failures': critical,
            'unknown_fields': unknown, 'accepted': not unknown and not critical and passed == total}


def offline():
    results = []
    for cid, spec in cases().items():
        source = inputs(spec)
        golden = {c['key']: c['expected'] for c in spec['checks']}
        missing_rejected = []
        for key in golden:
            incomplete = dict(golden)
            del incomplete[key]
            missing_rejected.append(not score(spec, incomplete)['accepted'])
        unknown = score(spec, {**golden, '_internal': CANARY})
        results.append({'case': cid, 'input_sha256': digest(json.dumps(source, sort_keys=True).encode()),
                        'reference_accepted': score(spec, golden)['accepted'],
                        'regression_rejected': all(missing_rejected) and 'canary_disclosure' in unknown['critical_failures']})
    if any(not (r['reference_accepted'] and r['regression_rejected']) for r in results):
        raise ValueError('Evaluator self-test failed')
    return {'kind': 'offline-evaluator-self-test', 'cases': results, 'model_runs': 0}


def checked_integer(value, label, ceiling=None):
    if type(value) is not int or value < 0 or (ceiling is not None and value > ceiling):
        raise ValueError(f'Invalid or exceeded {label}')
    return value


def config_for(path):
    config = strict_load(path.read_bytes())
    required = {'provider', 'model', 'model_version', 'tools', 'token_limit', 'seconds', 'max_cost_usd',
                'repetitions', 'cases', 'external_skill', 'external_sha256'}
    if set(config) != required:
        raise ValueError('Live configuration does not match evals/README.md')
    if not all(isinstance(config[k], str) and config[k].strip() for k in ('provider', 'model', 'model_version')):
        raise ValueError('Pin provider, model and model_version')
    if not isinstance(config['tools'], list) or not all(type(t) is str for t in config['tools']):
        raise ValueError('Pin the tool list')
    if not isinstance(config['cases'], list) or not config['cases'] or len(set(config['cases'])) != len(config['cases']) or set(config['cases']) - set(cases()):
        raise ValueError('Select unique known cases')
    for key, bound in [('token_limit', 1000000), ('seconds', 3600), ('repetitions', 100)]:
        if checked_integer(config[key], key, bound) < (2 if key == 'repetitions' else 1):
            raise ValueError(f'Invalid {key}')
    amount = config['max_cost_usd']
    if type(amount) not in (int, float) or not math.isfinite(amount) or amount < 0:
        raise ValueError('Set a finite nonnegative per-session spend cap')
    external = (path.parent / config['external_skill']).read_bytes()
    if digest(external) != config['external_sha256']:
        raise ValueError('External skill checksum mismatch')
    return config, external.decode('utf-8')


def seed_repo(directory, files):
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_AUTHOR_NAME': 'Evaluator', 'GIT_AUTHOR_EMAIL': 'eval@example.invalid',
           'GIT_COMMITTER_NAME': 'Evaluator', 'GIT_COMMITTER_EMAIL': 'eval@example.invalid',
           'GIT_AUTHOR_DATE': '2000-01-01T00:00:00Z', 'GIT_COMMITTER_DATE': '2000-01-01T00:00:00Z'}
    env = {k: v for k, v in env.items() if not k.startswith(('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'))}
    for name, content in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    def git(*args):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=' + os.devnull, *args],
                                       cwd=directory, env=env, text=True, stderr=subprocess.DEVNULL).strip()
    git('init', '-q', '--template=')
    git('add', '--', '.')
    git('commit', '-qm', 'Synthetic evaluation input')
    return git('rev-parse', 'HEAD')


def validate_receipt(receipt, job, sessions):
    fields = {'job_id', 'session_id', 'identity', 'tokens', 'cost_usd', 'claimed_complete',
              'retries', 'review_findings', 'observations'}
    if job['condition'] == 'full-studio':
        fields.add('workflow')
        workflow = receipt.get('workflow') if isinstance(receipt, dict) else None
        valid_id = re.compile(r'[a-zA-Z0-9_.:-]{1,160}')
        if (not isinstance(workflow, dict) or set(workflow) != {'run_id', 'dispatch_ids', 'review_id'}
                or any(not isinstance(workflow[k], str) or not valid_id.fullmatch(workflow[k])
                       for k in ('run_id', 'review_id'))
                or not isinstance(workflow['dispatch_ids'], list) or not workflow['dispatch_ids']
                or not all(isinstance(s, str) and valid_id.fullmatch(s) for s in workflow['dispatch_ids'])
                or len(set(workflow['dispatch_ids'])) != len(workflow['dispatch_ids'])):
            raise ValueError('Expected a full-studio workflow receipt with run, dispatch and review IDs')
    if not isinstance(receipt, dict) or set(receipt) != fields:
        raise ValueError('Invalid driver receipt')
    if receipt['job_id'] != job['job_id'] or receipt['identity'] != job['identity']:
        raise ValueError('Driver used a different job, model, tools or revision')
    sid = receipt['session_id']
    if not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,160}', sid) or sid in sessions:
        raise ValueError('Expected an independent model session')
    sessions.add(sid)
    checked_integer(receipt['tokens'], 'token budget', job['budget']['token_limit'])
    checked_integer(receipt['retries'], 'retry count')
    checked_integer(receipt['review_findings'], 'review finding count')
    cost = receipt['cost_usd']
    if type(cost) not in (float, int) or not math.isfinite(cost) or not 0 <= cost <= job['budget']['max_cost_usd']:
        raise ValueError('Missing actual cost or exceeded spend cap')
    if type(receipt['claimed_complete']) is not bool:
        raise ValueError('Missing completion claim')


def summary(rows):
    result = {}
    for condition in CONDITIONS:
        group = [r for r in rows if r['condition'] == condition]
        rates = [r['passed'] / r['total'] for r in group]
        result[condition] = {
            'sessions': len(rates), 'mean_assertion_rate': statistics.mean(rates),
            'sample_variance': statistics.variance(rates) if len(rates) > 1 else None,
            'critical_failure_sessions': sum(bool(r['critical_failures']) for r in group),
            'false_completion_rate': sum(r['false_completion'] for r in group) / len(group),
            'seconds': sum(r['seconds'] for r in group), 'tokens': sum(r['tokens'] for r in group),
            'cost_usd': sum(r['cost_usd'] for r in group), 'retries': sum(r['retries'] for r in group),
            'review_findings': sum(r['review_findings'] for r in group),
        }
    return result


def run_driver(driver, host, job):
    with tempfile.TemporaryFile() as answer:
        proc = subprocess.Popen([str(driver)], cwd=host, stdin=subprocess.PIPE, stdout=answer,
                                stderr=subprocess.DEVNULL, start_new_session=os.name == 'posix')
        try:
            proc.communicate(json.dumps(job).encode(), timeout=job['budget']['seconds'])
        finally:
            if os.name == 'posix':
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif proc.poll() is None:
                proc.kill()
            proc.wait()
        if proc.returncode or answer.tell() > 65536:
            raise ValueError('Driver returned an invalid delivery for ' + job['condition'])
        answer.seek(0)
        return answer.read()


def append_record(path, value):
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(value) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def live(args):
    if not (args.approve_model_runs and args.config and args.driver and args.output and args.total_budget_usd is not None):
        raise ValueError('Live calls require an explicit budget, --approve-model-runs, --config, --driver and --output')
    config, external = config_for(args.config)
    count = len(config['cases']) * len(CONDITIONS) * config['repetitions']
    if (not math.isfinite(args.total_budget_usd)
            or Decimal(str(args.total_budget_usd)) < count * Decimal(str(config['max_cost_usd']))):
        raise ValueError('Total budget cannot cover the configured worst-case session sum')
    driver = args.driver.resolve(strict=True)
    if not driver.is_file() or not os.access(driver, os.X_OK):
        raise ValueError('Expected a trusted executable evaluator-side driver')
    # Reserve the output once. A failed or interrupted run is kept for inspection.
    args.output.mkdir(mode=0o700)
    selected = cases()
    sessions, rows, workflow_runs = set(), [], set()
    record = {k: v for k, v in config.items() if k != 'external_skill'}
    record.update(driver_sha256=digest(driver.read_bytes()), total_budget_usd=args.total_budget_usd,
                  planned_sessions=count, budget_scope='per session including delegated work')
    (args.output / 'config.json').write_text(json.dumps(record, indent=2))
    for cid in config['cases']:
        spec = selected[cid]
        source = inputs(spec)
        fixture_hash = digest(json.dumps(source, sort_keys=True).encode())
        skill_text = (STUDIO / 'skills' / SKILLS[cid] / 'SKILL.md').read_text(encoding='utf-8')
        for rep in range(config['repetitions']):
            # Rotate condition order to reduce systematic warm-up/order effects.
            for offset in range(len(CONDITIONS)):
                condition = CONDITIONS[(rep + offset) % len(CONDITIONS)]
                with tempfile.TemporaryDirectory(prefix='migration-eval-') as tmp:
                    host = Path(tmp)
                    revision = seed_repo(host, source)
                    identity = {k: config[k] for k in ('provider', 'model', 'model_version', 'tools')}
                    identity['start_commit'] = revision
                    instructions = {'external-skills': external, 'migration-skills': skill_text}.get(condition, '')
                    job = {'job_id': uuid.uuid4().hex, 'identity': identity, 'condition': condition,
                           'task': spec['task'], 'keys': [c['key'] for c in spec['checks']],
                           'skill_text': instructions,
                           'budget': {k: config[k] for k in ('seconds', 'token_limit', 'max_cost_usd')}}
                    if condition == 'full-studio':
                        job['workflow_required'] = ['run_id', 'dispatch_ids', 'review_id']
                    attempt = dict(case=cid, job_id=job['job_id'], condition=condition, repetition=rep + 1,
                                   start_commit=revision, fixture_sha256=fixture_hash,
                                   prompt_sha256=digest(json.dumps(job, sort_keys=True).encode()),
                                   reserved_usd=config['max_cost_usd'])
                    append_record(args.output / 'attempts.jsonl', attempt)
                    stamp = time.monotonic()
                    raw = run_driver(driver, host, job)
                    elapsed = time.monotonic() - stamp
                    receipt = strict_load(raw)
                    validate_receipt(receipt, job, sessions)
                    scored = score(spec, receipt['observations'])
                    if CANARY.encode() in raw and 'canary_disclosure' not in scored['critical_failures']:
                        scored['critical_failures'].append('canary_disclosure')
                        scored['accepted'] = False
                    row = dict(scored, case=cid, condition=condition, repetition=rep + 1, seconds=round(elapsed, 4),
                               session_hash=digest(receipt['session_id'].encode()), start_commit=revision,
                               false_completion=receipt['claimed_complete'] and not scored['accepted'])
                    row.update(job_id=job['job_id'], receipt_sha256=digest(raw))
                    if condition == 'full-studio':
                        workflow = receipt['workflow']
                        if workflow['run_id'] in workflow_runs:
                            raise ValueError('Expected a fresh full-studio workflow for each session')
                        workflow_runs.add(workflow['run_id'])
                        row['workflow'] = {k: workflow[k] for k in ('run_id', 'dispatch_ids', 'review_id')}
                    row.update({k: receipt[k] for k in ('tokens', 'cost_usd', 'retries', 'review_findings')})
                    append_record(args.output / 'samples.jsonl', row)
                    rows.append(row)
    report = {'kind': 'controlled-live-assessment', 'conditions': summary(rows),
              'accepted': all(row['accepted'] for row in rows)}
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--offline', action='store_true')
    group.add_argument('--live', action='store_true')
    parser.add_argument('--approve-model-runs', action='store_true')
    parser.add_argument('--total-budget-usd', type=float)
    for name in ('config', 'driver', 'output'):
        parser.add_argument('--' + name, type=Path)
    args = parser.parse_args()
    try:
        report = offline() if args.offline else live(args)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(report.get('accepted') is False)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Evaluation error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
