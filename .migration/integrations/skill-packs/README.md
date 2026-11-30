# External skill packs

Optional upstream skills, pinned by commit and per-file SHA-256 in `manifest.json`. They install only on explicit
request — `migration.py pack <id>` previews, `migration.py pack <id> --apply` downloads, verifies every byte against
the lock and writes `.agents/skills/` and `.claude/skills/` copies. Only Markdown files (`*.md`, `references/*.md`)
and the upstream `LICENSE` can be pinned; scripts and other executables never are. Studio protocols, task contracts
and approval gates take precedence over any imported guidance (see `protocols/delegation.md`).

## Pinned

| Pack | Upstream | License | Skills | Roles | Why |
| --- | --- | --- | --- | --- | --- |
| `rewrite-typescript` | rewrite-rs/skills @ `3401e968` | BSD-3-Clause | port-from-typescript, port-to-rust | analyst, rust, qa | TypeScript-to-Rust porting and parity contracts |
| `superpowers-quality` | obra/superpowers @ `22f0b463` | MIT | verification-before-completion, receiving-code-review, test-driven-development | rust, client, qa, release, redteam | Evidence before claims, handling review findings, test-first work |
| `swiftui-pro` | twostraws/SwiftUI-Agent-Skill @ `f2920b63` | MIT | swiftui-pro (SKILL.md + 12 references) | client, qa | SwiftUI review: data flow, navigation, accessibility, performance |

Review of the pinned files (2026-11-28): Markdown only; scanned for piped installers, destructive commands, prompt
overrides and credential handling (one hit: advice to keep passwords out of `@AppStorage`, which is correct); none of
the selected skills starts its own subagents, worktrees or merges, so none competes with Orca orchestration.

## Reviewed, not pinned

| Candidate | Reason | Optional path |
| --- | --- | --- |
| Superpowers `dispatching-parallel-agents`, `subagent-driven-development`, `using-git-worktrees`, `executing-plans`, `finishing-a-development-branch` | Run their own orchestration, worktrees or merges; Orca and the director own those | Not recommended inside the studio |
| Superpowers `systematic-debugging`, `brainstorming`, `writing-skills` | Ship scripts or non-Markdown helpers | Install upstream after auditing the scripts |
| Anthropic `webapp-testing` @ `e4bb5d96` | Depends on `scripts/with_server.py`; a Markdown-only copy would be broken | Install upstream after auditing the script; the studio's own Playwright runner covers the pilot |
| Anthropic `skill-creator` @ `e4bb5d96` | Mostly Python tooling; informs the evaluation guide | Install upstream when refining first-party skills |
| Google `migrate-to-rust` @ `10c799ee` | Performance-oriented (PGO, telemetry script), not application migration | Read for performance work only |
| Orca official skills | Must match the installed Orca version | `orca skills get orca-cli`, `orca skills get orchestration` |
| Official Android skills | Published on developer.android.com, not as a pinnable Git repository | Install per Google's instructions for the Android specialty |
