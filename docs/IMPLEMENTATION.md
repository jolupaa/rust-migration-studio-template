# Rust Migration Studio implementation plan

The game studio at revision `558749b535bda95aadf722efe245bb3a5c9ef887` separates lifecycle management, role configuration, project memory, and native Orca dispatch. Its distribution tests exercise the public installer in a temporary Git repository. We adopt those conventions with an independently written implementation. The inspected checkout has no root license granting redistribution.

| Milestone | Dependency | Deliverable and acceptance check |
| --- | --- | --- |
| Foundation | None | Implement a standard-library CLI and preview-first installer. Test against existing instructions, changed managed files, interrupted updates and symlinks. |
| Orchestration | Installed Orca command guide | Configure six roles. Validate provider capabilities, DAGs, active scopes and concurrency. Reconcile durable run IDs against the live runtime. Test ambiguous and interrupted requests. |
| Migration knowledge | Reference and source profile | Package nineteen skills, procedures and two extensible profiles. Generate matching Codex and Claude discovery trees on install. |
| Verification | Source profile | Discover a pinned source revision. Validate contracts, evidence, review identity and parity at integration. Demonstrate rejection of stale and failing checks. |
| Tooling | CLI and role configuration | Report tools by platform, distinguish available and missing capabilities and exercise the public commands in CI. |
| Evaluations | Verification conventions | Provide deterministic cases, isolated fixture data, controlled live comparison inputs and hard-failure scoring. Run offline without accounts. |
| Pilot | Installer, discovery and evaluation runner | Characterize a synthetic full-stack slice and compare a Rust replacement. Independently inspect assertions, review fixes and report exactly which platforms ran. |
| Release preparation | Integrated implementation | Run clean-checkout install, upgrade and checks. Document commands, version, provenance, limitations and reproduction steps. |

## Risk register

| Risk | Control and verification |
| --- | --- |
| A partially applied update damages host files | Preflight the entire plan, hash managed content, use atomic replacements and test retry and conflict handling. |
| An interrupted launch creates two directors or workers | Persist correlation before mutation, consult Orca and halt on ambiguous receipts. |
| A passing smoke test hides an unsupported platform | Count each required feature/platform at the integrated SHA and require evidence and independent review. |
| Host content or imported instructions trigger commands or leak secrets | Discover tracked source as data, run synthetic fixtures in isolation, make external packs and live evaluation opt-in. |
| Machine capabilities differ from the suggested stack | Probe actual clients and per-platform tools. Record skipped or blocked checks separately. |
| A fixture is mistaken for a migrated product | Keep fixture and evaluator separate from the reusable install. Publish measured outcomes only. |
