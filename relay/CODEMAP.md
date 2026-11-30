# Code map

Where everything is, what calls what, and the traps. Read the module docstrings for details.

## Product layout (what ships to a host)

| Path | Role |
| --- | --- |
| `AGENTS.md`, `orca.yaml`, `VERSION`, `LICENSE`, `README.md`, `CHANGELOG.md` | Template entry points; the installer merges `AGENTS.md` as a bounded block and copies the rest (`VERSION` → `.migration/VERSION`) |
| `.migration/team.yaml`, `settings.yaml` | Role provider/model/effort; limits and profiles. JSON syntax in a `.yaml` file (parsed with `json`) |
| `.migration/agents/` | Seven role profiles (director, analyst, rust, client, qa, release, redteam) |
| `.migration/protocols/` | Eight cross-cutting rules (orchestration, delegation, git, quality, security, evidence, compatibility, approvals) |
| `.migration/workflows/` | Eleven workflow procedures (spec §7 A–I) — stubs, see R-02 |
| `.migration/skills/<id>/SKILL.md` | Nineteen first-party skills — stubs, see R-01 |
| `.migration/integrations/` | `role-skills.json` (role → skills), `skill-packs/manifest.json` (pinned external packs), client and Orca notes |
| `.migration/profiles/{source,target}/` | Stack profiles (`react-native-express-next`, `rust-native-leptos`) |
| `.migration/schemas/*.schema.json` | Versioned record schemas (subset of JSON Schema, checked by `record_schema.py`) |
| `.migration/templates/` | Brief, task contract, feature spec, parity matrix, verification report, decision record, release checklist |
| `docs/`, `evals/` | Shipped to hosts under `.migration/docs/`, `.migration/evals/` |

Not shipped: `.github/`, `HANDOFF.md`, `relay/` (guarded by `test_cli.py`). `docs/IMPLEMENTATION.md` does ship;
it contains no private data.

## Scripts (`.migration/scripts/`, standard library only)

| Module | Purpose | Key functions |
| --- | --- | --- |
| `migration.py` | CLI entry point; JSON out, nonzero exit on failure | `parser`, `main`, `cmd_*` |
| `distribution.py` | Preview/apply a committed release into a host | `release` (reads `git ls-tree HEAD`), `plan`, `deploy`, `managed_destination`, `merge_block` |
| `catalog.py` | Validate roles/skills/profiles; install pinned optional packs | `validate`, `prepare_pack`, `create_once` |
| `capabilities.py` | Tool discovery and model catalogs without opening a conversation | `doctor`, `catalog`, `codex_catalog`, `claude_catalog`, `SCOPES` |
| `runtime.py` | Only module that calls Orca | `validate`, `start`, `start_here`, `bind`, `graph`, `dispatch_task`, `accept`, `resume`, `orca` |
| `records.py` | Records commands and seeds | `seed_files`, `load_tasks`, `plan`, `status`, `validate`, `register` |
| `record_discovery.py` | Static inventory of committed source (never imports host code) | `discover`, `baseline`, `inventory` |
| `record_gate.py` | Evidence receipts, reviews, release gate | `capture`, `review`, `summary`, `check_release` |
| `record_io.py` | Safe paths, atomic writes, Git helpers | `safe`, `atomic`, `read`, `save`, `integrated_commit` |
| `record_schema.py` | Schema checker | `check` |

## Flows

**Install:** `migration.py install <host>` → `distribution.deploy(STUDIO, host, "install", apply, records.seed_files())`
→ `release()` collects committed blobs mapped by `managed_destination()` and adds `.agents/skills` + `.claude/skills`
copies, `CLAUDE.md` and `.gitignore` blocks → `plan()` computes changes/conflicts against `.migration/managed.json`
hashes → on `--apply`, journal to `.migration/state/distribution-pending.json`, atomic writes, clear journal.

**Director:** `start` (outside a director) launches the configured director with `orca agent launch`; `start --here`
(inside it) → `bind()`: confirms the session via `agent list`, finds or creates the Run whose objective is
`Migration Studio <hash of git common dir>`, `run-use`. Journal: `rust-migration-studio/worktree.json` under the Git common directory
(`run_id`, `director`, `pending`, `accepted`, `worktree_id`).

**Dispatch gate order (`dispatch_task`):** online validate → lock → bind → `graph()` registers every contract as a
native task (title = contract ID) → base SHA == HEAD → no owner approval required → no prior dispatch attempt →
every dependency completed in Orca **and** accepted with unchanged evidence → native task `ready` → active workers
< `max_workers` → no scope overlap with any active worker (unknown scopes block) → journal `pending` →
`worker-start --worktree new-child --base-branch <sha> --setup skip`.

**Mutation journal rule:** `begin()` writes `pending` before every Orca mutation; `settled()` clears it after a
confirmed receipt. A leftover `pending` blocks further mutations until `resume`/`start --here` matches it to live
Orca state.

## Tests (`.migration/tests/`, `python3 .migration/scripts/migration.py test`)

| File | Covers |
| --- | --- |
| `test_distribution.py` | Install/update, conflicts, interruption recovery, symlinks, wrong root, markers |
| `test_catalog.py` | Client copies, optional pack preview and checksum failure |
| `test_runtime.py` | `OrcaDouble` fake of Orca 1.4.278: Run recovery, overlaps, drift, capacity, symlinks, identity, resume, accept |
| `test_records.py` | Discovery, baseline, cycles, evidence failure, stale SHA, independence, release gate |
| `test_evals.py` | Offline evaluator and live-comparison guards (budget, approval, duplicates, critical failures) |
| `test_templates.py` | Templates present; JSON placeholders fail until filled |
| `test_cli.py` | End-to-end clean-checkout install, host setup/status/test, update; relay files never released (template checkout only) |

## Relay tooling (not shipped)

| File | Purpose |
| --- | --- |
| `relay/turn.py` | Turn state + live usage from `orca account list`; `precheck` used by the two Orca automations |
| `relay/STATE.json` | Whose turn it is and relay status; written only by `turn.py` |
| `relay/status.py` | Read-only overview for an arriving agent |

## Traps

- The installer ships **committed** `HEAD` only. Uncommitted edits are invisible to `install`; `test_cli.py` copies
  the working tree into a temp repo so it tests what you have on disk.
- `.gitignore` has `target/` for Cargo plus `!/.migration/profiles/target/`. Do not remove the negation.
- `team.yaml`/`settings.yaml` are JSON. Local overrides: `.migration/local/team.json`, `settings.json`, existing keys only.
- `validate --online` refuses if `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or custom endpoints are set (no API spend).
- `runtime.locked()` requires the root to be the Git toplevel and `.migration/state/` to be git-ignored.
- Pilot needs `npm ci` + `npm run build` in `evals/fixtures/catalog/legacy`, `cargo build --locked` in `replacement`,
  `npm ci` in `evals/runner`, and a Chromium (`--browser`). `node_modules/`, `.next/`, `target/` are ignored.
- Pilot PostgreSQL (R-07): podman (else docker) runs `postgres` 17.12 pinned by digest in `pilot.py`; both apps mount
  `/api/products` only when `DATABASE_URL` is set. Ids are `integer` because node-postgres returns `bigint` as a
  string. Databases use ICU `und` collation so order does not depend on the image's glibc. In a Rust string literal the
  collation is `COLLATE \"C\"` (escape the quotes).
- Orca CLI: use `$ORCA_CLI_COMMAND` or `/home/jolupa/.config/orca/linux-orca-cli-shim/orca`; never bare `orca` on
  Linux outside Orca terminals (it can start the GNOME screen reader).
