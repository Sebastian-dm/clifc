# Specs

One spec per improvement subject. Each spec is self-contained so an agent or human can pick it up without session history.

## How to use

1. Pick a spec with status `todo` whose dependencies are `done`.
2. Set its `Status` to `in-progress`, do the work, tick the task checkboxes as you go.
3. Verify against the **Acceptance criteria**, then set `Status: done` and update the table below.
4. Keep `AGENTS.md` and `docs/` in sync when behavior changes.

Statuses: `todo` | `in-progress` | `blocked` | `done`.

## Index

| #   | Spec                                                                            | Priority | Depends on | Status |
| --- | ------------------------------------------------------------------------------- | -------- | ---------- | ------ |
| 00  | [Quick fixes batch](00-quick-fixes.md)                                          | high     | –          | done   |
| 01  | [Testing foundation](01-testing.md) ([scenario catalog](01a-test-scenarios.md)) | high     | –          | done   |
| 02  | [CI](02-ci.md)                                                                  | high     | 01         | done   |
| 03  | [propcheck refactor](03-propcheck-refactor.md)                                  | high     | 01         | done   |
| 04  | [crop modes and hardening](04-crop-hardening.md)                               | medium   | 01         | done   |
| 05  | [merge correctness](05-merge-correctness.md)                                    | medium   | 01         | todo   |
| 06  | [CLI and code consistency](06-cli-consistency.md)                               | medium   | 01         | todo   |
| 07  | [Dead code and unexposed services](07-dead-code.md)                             | low      | 06         | todo   |
| 08  | [Packaging and tooling](08-packaging-tooling.md)                                | medium   | –          | in-progress   |
| 09  | [Documentation](09-documentation.md)                                            | medium   | –          | todo   |
| 10  | [propagate command](10-propagate.md)                                            | medium   | 01         | todo   |

## Spec template

```
# NN – Title
Status: todo
Priority:
Depends on:

## Problem
## Goal
## Tasks
- [ ] ...
## Acceptance criteria
## Notes
```
