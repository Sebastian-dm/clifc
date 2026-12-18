# AGENTS.md

Guidance for AI coding agents working in this repository. Read this first, then `docs/architecture.md` for details.

## What this is

CLIFC is a Python CLI (`clifc`) for working with IFC building models: crop, merge, validate properties against YAML rules (`propcheck`), and extract property values (`valueextract`). Built on `ifcopenshell`, `click`, `shapely`, `jinja2`, `rich`.

## Layout

```
src/clifc/
  cli.py          # click group; registers all commands
  commands/       # thin click wrappers: parse args -> call a service
  services/       # all real logic (one class/module per feature)
  helpers/        # shared utilities (e.g. directory.py collects .ifc paths)
  schemas/        # JSON schema for propcheck rules
  templates/      # Jinja2 HTML report template
config/           # example rules (rulesExample.yaml)
docs/             # user docs + architecture notes
test/             # *.bat smoke scripts (Windows, manual; no automated suite yet)
models/           # local IFC data, git-ignored
```

## Conventions

- **Commands are thin, services are thick.** A file in `commands/` only declares click arguments/options and delegates to a service in `services/`. Do not put IFC logic in commands.
- Naming: `commands/<name>.py` exposes a click command `<name>`; `services/<name>_service.py` holds `<Name>Service`.
- Adding a command: create the service, create the command wrapper, register it in `cli.py` with `cli.add_command`, document it in `docs/commands.md`, add tests under `tests/`.
- Use `rich` for console output and `tqdm` for progress; `-v/--verbose` flags gate extra diagnostics.
- Accept files or directories where sensible; use `DirectoryHelper.collect_ifc_file_paths`.
- Dependencies are declared in `pyproject.toml` only.
- `.ifc`, `.yaml` (except `rulesExample.yaml`), `models/` and generated reports are git-ignored: never commit model data or real rule files.

## Setup, run, verify

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows (repo also has a .venv-linux)
pip install -e .
clifc --help
```

Install dev tools with `pip install -e ".[dev]"`, then run `python -m pytest tests -q` and `ruff check tests scripts`.

## Testing

- Tests live in `tests/`; IFC inputs are generated in code with `tests/ifc_builder.py` (fixtures in `tests/conftest.py`). Scenario catalog: `docs/specs/01a-test-scenarios.md`.
- Tests describe the **desired** behaviour. Known gaps are `@pytest.mark.xfail(strict=True, reason="spec NN: ...")`; when a spec lands, remove the marker (strict xfail fails when a gap unexpectedly passes).
- New real-world edge case: reproduce it with the builder, or extract it with `python scripts/extract_case.py model.ifc --guids G1,G2 --depth 1 --anonymize -o tests/data/cases/<scenario-id>.ifc` and load it via the `case_path` fixture. Add the scenario to the catalog.
- `examples/*.bat` are manual smoke scripts (they need local models under `models/`).

## Known quirks (don't "fix" without being asked)

- Several services (`propinject`, `proprename`, `purge`) have no CLI command yet.
- Rules/sample data use Danish naming (KKU, Hovedbegreb, Lokation); keep that domain terminology as is.

## Agent working rules

- Conclude every set of **code** changes (anything under `src/`) by running `python scripts/bump_version.py` and then `pip install -e .` (inside the repo's venv, e.g. `.venv\Scripts\python scripts\bump_version.py` then `.venv\Scripts\python -m pip install -e .`) so the installed `clifc` reflects the code and `clifc --version` shows a new build. Skip both for docs-, spec-, or test-only changes.
- Version format is `MAJOR.YYYYMMDD.BUILD` (e.g. `1.20261215.3`), kept in `src/clifc/_version.py`. Edit `MAJOR` manually; never edit the date/build by hand, use the bump script (build resets to 1 on a new date).
- Planned work is tracked in `docs/specs/` (index in `docs/specs/README.md`). Pick a spec, set its status, tick tasks, and mark it `done` when acceptance criteria pass.
- Make small, targeted changes; match existing style (plain functions/classes, no heavy frameworks).
- Update `docs/commands.md` whenever CLI arguments or options change.
- Do not modify or commit files under `models/` or generated reports.
