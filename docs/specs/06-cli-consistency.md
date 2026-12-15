# 06 – CLI and code consistency
Status: todo
Priority: medium
Depends on: 01

## Problem
- Services use three different APIs (inputs in constructor, options in constructor + `run()`, stateless methods, module functions).
- Output/logging mixes bare `print`, `rich.print`, and stderr warnings; exit codes are ad hoc.
- Naming mixes `camelCase` and `snake_case`; CLI options mix `--output_file`, `--output-file`, `--out`, `--outputfolder`, `--csv_out`.
- Broad `except Exception: pass`; missing type hints and docstrings.

## Tasks
- [ ] Define one service convention (proposal: `Service(options).run(inputs) -> Result`) and document in `AGENTS.md`.
- [ ] Add `helpers/console.py` (shared rich `Console`, `error()`/`warn()`), and a single exit-code table.
- [ ] Standardize flags to kebab-case, keeping old spellings as hidden aliases for one release.
- [ ] Rename `camelCase` identifiers to `snake_case`.
- [ ] Narrow exception handling; log skipped items instead of swallowing silently.
- [ ] Add type hints to public service methods.

## Acceptance criteria
- All commands follow the same error/exit-code pattern; `docs/commands.md` lists the final flags.
- Tests from spec 01 still pass.
