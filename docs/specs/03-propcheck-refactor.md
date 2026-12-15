# 03 – propcheck refactor
Status: todo
Priority: high
Depends on: 01

## Problem
`services/propcheck_service.py` has a ~130-line `propcheck()` method with deep nesting, duplicated violation-dict construction, and several design issues.

## Goal
Smaller, testable units with correct output handling.

## Tasks
- [ ] Do not call `sys.exit` in `PropCheckService.__init__`; raise a specific exception (e.g. `RulesValidationError`) and map it to exit code 3 in `commands/propcheck.py`.
- [ ] Split `propcheck()` into `check_element`, `build_summary`, `write_csv`, `write_html`; build each result row in one place.
- [ ] Output location: `outputPaths` is computed per file but only `[0]` is used. Decide behavior for multiple inputs without `-o` (suggest: current directory) and implement it; report name should not depend only on the first file.
- [ ] Replace hard-coded `tool_version: "0.3.0"` with `importlib.metadata.version("clifc")`.
- [ ] Remove remaining unused imports (`argparse`, `time` if unused, etc.) and add type hints.
- [ ] Optional: `--fail-on {violation,warning,never}` option to control exit code.

## Acceptance criteria
- Behavior unchanged for existing rule files (compare HTML/CSV before and after on a fixture).
- Service is importable and testable without process exit.

## Notes
Exit code 1 on violations was added in spec 00; keep it.
