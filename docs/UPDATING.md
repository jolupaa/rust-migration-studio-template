# Updating

1. In the template checkout, check out the new release commit.
2. Preview: `python3 .migration/scripts/migration.py update /path/to/host`. Review `changes` and `conflicts`.
3. Apply: add `--apply`, then commit the result in the host.

Managed files that you edited in the host appear as conflicts and block the update; move local changes into
`.migration/local/` overrides or into the template, then retry. Files the new release no longer ships are listed as
`preserved` and left in place. Your `migration-project/` records, local overrides and runtime state are never touched.
Deleting a managed file is also reported as a conflict (the installer cannot tell a deliberate removal from damage):
restore it with `git checkout`, update, and remove it again if you really do not want it.
`install` refuses a host that already has an earlier release; use `update`.

An update interrupted mid-apply is resumable: rerun the same command against the same release.
After updating, run `migration.py validate --online` and `migration.py resume`.
