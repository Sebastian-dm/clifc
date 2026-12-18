# Architecture

## Purpose

Scriptable, batch-friendly IFC tooling for quality assurance and model preparation, aimed at BIM workflows (Danish conventions in rules/data).

## Flow

```
user -> clifc (cli.py, click group)
     -> commands/<cmd>.py   (argument parsing only)
     -> services/<cmd>_service.py  (ifcopenshell logic, output files)
```

## Features

| Command | Command file | Service | Notes |
|---|---|---|---|
| `crop` | `commands/crop.py` | `services/crop_service.py` (`CropService.crop_file`) | Crops model to a region: `rect`, `bounds`, `radius` or `polygon` subcommands (regions in `services/crop_regions.py`) |
| `merge` | `commands/merge.py` | `services/merge_service.py` (`MergeService`) | Merges multiple IFC files into one |
| `propagate` | `commands/propagate.py` | `services/propagate_service.py` (`PropagateService`) | Copies assembly psets to aggregated parts (shared `IfcRelDefinesByProperties`) |
| `propcheck` | `commands/propcheck.py` | `services/propcheck_service.py` (`PropCheckService`) | Validates YAML rules (schema: `schemas/propcheck.schema.json`), renders `templates/propcheck.html.j2`, optional CSV |
| `valueextract` | `commands/valueextract.py` | `services/value_extract_service.py` (`ValueExtractService`) | Extracts `Pset.Property` values; optional xlsx lookup (CCS -> Hovedbegreb) |
| (none yet) | – | `propinject_service.py`, `proprename_service.py`, `purge_service.py` | Property injection, renaming, layer/entity purge; not exposed in CLI |

## propcheck rules

Rules YAML: `version`, `ifc_schemas`, `defaults`, `rules[]` each with `id`, `title`, `targetEntities`, `checks[]` (`property` as `Pset.Prop`, `required`, `pattern`, ...). See `config/rulesExample.yaml` and the JSON schema for the authoritative shape.

## Data policy

IFC models, real rule files and reports stay local (git-ignored). Use `config/rulesExample.yaml` as the only committed rules sample.

## Testing status

`pytest` suite in `tests/` using synthetic IFC models built in code (`tests/ifc_builder.py`). Tests describe desired behaviour; known gaps are strict `xfail`s tied to specs in `docs/specs/`. Manual smoke scripts live in `examples/`.
