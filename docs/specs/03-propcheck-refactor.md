# 03 – propcheck refactor
Status: done
Priority: high
Depends on: 01

## Problem
`services/propcheck_service.py` has a ~130-line `propcheck()` method with deep nesting, duplicated violation-dict construction, and several design issues.

## Goal
Smaller, testable units with correct output handling.

## Tasks
- [x] Do not call `sys.exit` in `PropCheckService.__init__`; raise a specific exception (e.g. `RulesValidationError`) and map it to exit code 3 in `commands/propcheck.py`.
- [x] Split `propcheck()` into `check_element`, `build_summary`, `write_csv`, `write_html`; build each result row in one place.
- [x] Output location: `outputPaths` is computed per file but only `[0]` is used. Decide behavior for multiple inputs without `-o` (suggest: current directory) and implement it; report name should not depend only on the first file.
- [x] Replace hard-coded `tool_version: "0.3.0"` with `importlib.metadata.version("clifc")`.
- [x] Remove remaining unused imports (`argparse`, `time` if unused, etc.) and add type hints.
- [x] Optional: `--fail-on {violation,warning,never}` option to control exit code.

## Acceptance criteria
- Behavior unchanged for existing rule files (compare HTML/CSV before and after on a fixture).
- Service is importable and testable without process exit.

## Notes
Exit code 1 on violations was added in spec 00; keep it.

## Implemented (extends the original task list)
- Raises `RulesValidationError` (mapped to exit 3 in the command); `sys` import removed from the service.
- `defaults.inherit` / per-check `inherit` (`type`, `parent`; nearest wins; default `[type]` = unchanged behaviour), also used by `targetEntityProperties`. Only aggregate parents count, not the spatial container.
- Targets are de-duplicated per rule; `ignoredEntities` match subtypes; unknown entity names print a warning (once per file and rule).
- Output: `-o` wins; otherwise next to a single input, or the current folder for several. Name clashes in the `file` column are shown as paths relative to the common folder.
- `--fail-on {violation,warning,never}` added.
- `tool_version` already came from `clifc._version.__version__` (single source), so `importlib.metadata` was not needed.
- Verified: CSV and HTML are byte-identical to the previous implementation for an existing-format rules file (timestamp aside).
