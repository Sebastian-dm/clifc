# 01 – Testing foundation
Status: done
Priority: high
Depends on: –

## Problem
No automated tests. `test/*.bat` are Windows-only and depend on private models and a local `.venv`.

## Goal
Fast, model-free pytest suite using small synthetic IFC files built with `ifcopenshell.api`.

## Decisions (agreed with user)

- Folder: `tests/` (new). Existing `test/*.bat` move to `examples/` with generic, non-private paths.
- Scope: all four commands (`propcheck`, `crop`, `merge`, `valueextract`).
- IFC inputs: generated in `tests/conftest.py` via `ifcopenshell.api`; no `.ifc` files committed.
- Crop geometry: simple extruded-box walls (exercises geometry path), plus placement-only elements for the fallback path.
- Known-bug handling: tests describe the **desired** behavior, so some fail until later specs land (03 propcheck, 04 crop, 05 merge). Implemented as `xfail(strict=True, reason="spec NN")` so the suite stays green and flips loudly when fixed.
- Dev extra: `pytest` + `ruff` (ruff config itself stays in spec 08).
- Python: only the version in `.venv` (3.x as reported by `.venv\Scripts\python --version`); no matrix yet (affects spec 02).

## Tasks
- [x] Provide the "add a new case" workflow from 01a: a `case_path()` fixture, `scripts/extract_case.py` (subset + anonymize), `tests/data/cases/README.md`, and a `.gitignore` exception for `tests/data/cases/*.ifc`.
- [x] Build `tests/ifc_builder.py` + `messy_model` fixture and implement the scenarios in [01a – Test scenario catalog](01a-test-scenarios.md); every test references its scenario ID.
- [x] Add `dev` extra (pytest + ruff) in `pyproject.toml` (`pytest`) and `[tool.pytest.ini_options]` (`testpaths = ["tests"]`).
- [x] Create `tests/conftest.py` with fixtures that build tiny IFC files (project, units, a few walls with psets, optional IfcMapConversion, two files for merge).
- [x] `propcheck`: unit tests for `check_value`, `resolve_property` (case sensitivity, `#attr:`), `matches_entity_filters`; end-to-end test via `CliRunner` (report written, exit code 0/1, custom `--templatepath`).
- [x] `crop`: test boundary inclusion/exclusion and default output name.
- [x] `merge`: tests for unit mismatch error, too-far-apart error, successful merge.
- [x] `valueextract`: tests for `Pset.Prop` parsing, normalization, `--no-dedupe`, `--no-skip-empty`.
- [x] Move `test/*.bat` to `examples/` (generic paths) or delete them; update `AGENTS.md`.

## Acceptance criteria
- `pytest` passes on a clean checkout with no private data.
- Each command has at least one `CliRunner` smoke test.

## Notes
Keep fixtures tiny; do not commit `.ifc` files (git-ignored) – generate them in `tmp_path`.

Deferred scenarios (not covered yet): S-REP-3 (mapped items), S-REP-4 (nested placement chain). Suite state at completion: 73 passed, 29 xfailed (strict, each tied to a spec).
