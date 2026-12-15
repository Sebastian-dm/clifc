# 09 – Documentation
Status: todo
Priority: medium
Depends on: –

## Problem
README is a stub; rules format is only documented by its JSON schema; no contributor docs.

## Tasks
- [ ] README: feature list, supported IFC schemas, Python requirement, a `propcheck` rules snippet and example report description.
- [ ] `docs/rules.md`: explain the rules YAML (`defaults`, `rules`, `targetEntities`, `targetEntityProperties`, `checks`, `#attr:` paths, `allowedValues`, `pattern`) with examples.
- [ ] `docs/commands.md`: keep in sync with CLI changes (merge is present; verify all flags after spec 06).
- [ ] `CONTRIBUTING.md` (setup, tests, lint, spec workflow) and `CHANGELOG.md`.
- [ ] Keep the "Known quirks" section of `AGENTS.md` current as specs complete.

## Acceptance criteria
- A new contributor can install, run tests and run each command from the docs alone.
