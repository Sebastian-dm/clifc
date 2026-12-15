# 08 – Packaging and tooling
Status: in-progress
Priority: medium
Depends on: –

## Problem
`pyproject.toml` is minimal. Dependency list may include unused packages; no linter/dev config.

## Tasks
- [x] `requires-python = ">=3.10"` added. [ ] Still to add: `description`, `readme`, `license`, `authors`, `classifiers`.
- [ ] Verify whether `requests` is used (none seen in `src/`); remove if unused. Check other dependencies the same way.
- [x] Add `[project.optional-dependencies] dev = ["pytest", "ruff"]`.
- [x] Add `[tool.ruff]` config (line length 120, select `E,F,I`, E501 ignored, E731 ignored in tests) and fix initial findings.
- [ ] Check `.vscode/launch.json` for stale paths.
- [ ] Consider single-sourcing the version (used by `propcheck` report, see spec 03).

## Acceptance criteria
- `pip install -e .[dev]` works; `ruff check` is clean.
- Built wheel still contains the schema and template.
