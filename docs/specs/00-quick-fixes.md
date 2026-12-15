# 00 – Quick fixes batch
Status: done
Priority: high
Depends on: –

## Problem
Small, high-impact defects found in the initial review.

## Tasks
- [x] Rich markup printed literally: `from rich import print` in `commands/merge.py`, `commands/valueextract.py`, `helpers/directory.py`.
- [x] `propcheck` honors `--templatepath` (FileSystemLoader) and `--schemapath` (path kept, schema loaded inside the validation try block).
- [x] `propcheck` exits `1` when there are violations (warnings do not count); documented in `docs/commands.md`.
- [x] `valueextract`: `--dedupe/--no-dedupe`, `--skip-empty/--no-skip-empty`.
- [x] Packaging: `templates/__init__py` renamed to `__init__.py`; `package-data` for `*.json` and `*.j2` added to `pyproject.toml` (verified wheel contains both).
- [x] `.gitignore`: YAML ignore scoped to `config/*.yaml` (except `config/rulesExample.yaml`).

## Acceptance criteria (verified)
- Wheel built from `pip wheel .` contains the schema and template.
- `clifc propcheck` on a synthetic IFC writes the HTML report and exits 1 on violations.
- `clifc valueextract --help` shows the paired flags.

## Notes
Not covered here: custom `--templatepath` rendering beyond the bundled template was not tested (see spec 01).
