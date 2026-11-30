# Usage

1. **Open the host in Orca** and run `migration.py start`. It launches the director configured in
   `.migration/team.yaml`, or, inside an existing director session, `start --here` binds that session to the Run.
2. **Describe the migration** to the director: repositories, platforms, target profile, accepted behavior changes,
   constraints, budget and the first vertical slice. The director records the agreed brief in
   `migration-project/brief.md`.
3. **Discover and baseline**: `migration.py discover` inventories committed source (Express routes under their real
   URLs, pages, screens; ordinary files go to `inventory/supporting.json`, behavior it cannot place to the unknowns); analysts refine the inventory;
   `migration.py baseline` freezes the source SHA, lockfiles, toolchain and required feature/platform pairs.
4. **Plan**: `migration.py plan` proposes characterization and review contracts in `migration-project/plan/tasks.json`.
   The director adds implementation contracts (see `.migration/templates/task-contract.json`).
5. **Dispatch**: `migration.py dispatch <task>` registers the graph in Orca and starts one worker in an isolated
   worktree, if its prerequisites are accepted, its approved application base still matches HEAD and its write scope overlaps no active worker.
6. **Review and accept**: a separate QA task reviews the diff and evidence and returns the acceptance report checksum in its Orca completion result (see [the orchestration guide](ORCHESTRATION.md)). Then `migration.py accept <task> <report.json>` records it.
7. **Track**: `migration.py status` regenerates `migration-project/status.md`; `migration.py release-gate` checks
   integrated parity and readiness.

After a crash, restart or lost receipt, run `migration.py resume` before anything else. It reports every contract's
native state, lost or unmanaged workers, base drift and stale acceptances, and lists the actions to take.
