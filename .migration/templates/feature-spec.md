# FEATURE-ID: Feature name

Source commit: `REPLACE_WITH_LEGACY_SHA`. Platforms in scope: backend, web, admin, ios, android (delete those that do not apply and justify each removal).

## Observable behavior

Describe what a user or client observes. Cite a source path, route or runtime evidence for every statement. Mark anything not confirmed by evidence as **unknown**.

## Contracts

Requests, responses, events, error codes, headers, cookies, null versus omitted fields, ordering, pagination and limits.

## Rules and permissions

Business rules, roles, data visibility and negative cases (who must be refused, and how).

## States and edge cases

Loading, empty, error, disabled, offline, reconnect, concurrency, Unicode, time zones and boundary values.

## Known legacy defects

Defects that the migration preserves, or fixes under an approved behavior-change record in `decisions/`.

## Characterization tests

Test IDs, fixtures (synthetic only) and the command that replays them against the legacy build.
