# Red-team campaign

## Roles

Red team (attacks and reports), director (fix contracts and decisions), owning engineers (fixes), QA security
reviewer (reviews fixes; a different session from the fixer).

## Inputs

- An integrated commit to attack, isolated instances built from it, and the feature/platform scope.
- The inventory, contracts and specifications; `.migration/protocols/red-team.md`.

## Steps

1. Director: issue a `redteam` contract (target commit, instances, scope, authorized test path) and start it with
   `python .migration/scripts/migration.py dispatch <RT-task>`. Campaigns run after each integrated slice, before Gate H acceptance of
   security-sensitive features, and as a full campaign before `python .migration/scripts/migration.py release-gate`.
2. Red team (`adversarial-security-testing`): map the attack surface and attack; for each success write an exploit
   test (`exploit-regression-tests`) and report the finding to the director immediately.
3. Director: for each confirmed finding, issue a fix contract to the role that owns the vulnerable code, with the
   exploit test as an acceptance criterion; critical and high findings block the affected parity rows.
4. Owning engineer fixes; a QA security reviewer from a different session reviews the fix; the director records it
   with `python .migration/scripts/migration.py accept <fix-task> <report.json>`.
5. Red team re-attacks the new integrated commit: reruns every exploit test and variants, then writes the campaign
   report (`kind: red-team-campaign`) with the exploit-suite command and exit code.
6. Director: attach the campaign report to `release/readiness.json` as `red_team` and run `python .migration/scripts/migration.py status`.

## Gate

**Gate R:** at the integrated commit, the red team has attacked the in-scope surface, every confirmed finding has an
exploit test, no critical or high finding is open, and the exploit suite exits 0. `migration.py release-gate`
refuses a release otherwise.
