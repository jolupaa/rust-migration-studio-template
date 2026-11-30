# Installation

Requirements: Python 3.10+ (standard library only), Git, and Orca with Codex and/or Claude Code for agent work.
The host must be a Git repository with a clean, committed tree.

1. Clone this template and check out a release commit. The installer only ships **committed** files from `HEAD`.
2. Preview: `python3 .migration/scripts/migration.py install /path/to/host`. Nothing is written. The JSON lists
   `changes`, `conflicts` and `preserved` files.
3. Apply: add `--apply`. Any conflict aborts the whole operation before a single file is written.
4. In the host, review and commit the installed files, then run `migration.py setup --skip-downloads`.

What the installer writes:

| Host path | Ownership |
| --- | --- |
| `.migration/**` (agents, protocols, workflows, skills, schemas, templates, scripts, tests, docs, evals) | Managed; hashed in `.migration/managed.json` |
| `.agents/skills/<id>/`, `.claude/skills/<id>/` | Managed copies of the canonical skills |
| `AGENTS.md`, `CLAUDE.md`, `.gitignore` | Host-owned; the studio adds one bounded marker block |
| `orca.yaml` | Managed only if absent; an existing host file is preserved |
| `migration-project/**` | Host records; created once, never overwritten |

Safety: the installer refuses the template itself as a host, a host inside the template (or the reverse), a
subdirectory or symlinked path instead of the repository root, managed paths that escape the root, symlinks, special
files and managed files edited since the last install. An interrupted apply leaves a journal in
`.migration/state/`; rerun the same command to finish it.

Offline installs: the installer never downloads. Optional external skill packs install only through
`migration.py pack <id> --apply`, which checks every file against its pinned SHA-256.
