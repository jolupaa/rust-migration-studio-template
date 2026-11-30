# Customization

## Models and providers

`.migration/team.yaml` sets `provider` (`codex` or `claude`), `model` and `effort` for each of the seven roles.
`model: null` uses the client's default. Never hard-code a model ID from documentation: `validate --online` checks every
role against the catalog the installed client reports, and fails instead of silently switching.

Local overrides go in `.migration/local/team.json` (git-ignored) and may only change existing keys:

```json
{"qa": {"provider": "claude", "model": null, "effort": "high"}}
```

Studio launches require subscription authentication; API-key and custom-endpoint variables are refused so a run never
incurs unplanned API spend.

## Limits and profiles

`.migration/settings.yaml` (or `.migration/local/settings.json`) sets `max_workers` (1–32, default 3) and the
`source_profile` / `target_profile`. Profiles live in `.migration/profiles/`.

## Skills

Edit canonical skills in `.migration/skills/<id>/SKILL.md` and the role mapping in
`.migration/integrations/role-skills.json` in the **template**, then `update` the host. Hand edits to the client copies
are detected as conflicts. Optional external packs are listed in `.migration/integrations/skill-packs/manifest.json`.
