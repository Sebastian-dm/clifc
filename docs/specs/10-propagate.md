# 10 – propagate: copy aggregate psets down to aggregated parts
Status: todo
Priority: medium
Depends on: 01

## Problem
In IFC, an assembly (the relating object of an `IfcRelAggregates`) often carries property sets via `IfcRelDefinesByProperties` that logically apply to all its parts (e.g. `Hovedbegreb`, `KKU`, `Lokation`). The parts (the related objects) do not inherit them, so downstream tools and `propcheck` see the parts without those properties. There is no command to push the assembly's psets down to its parts.

## Goal
A new command `propagate` that, for every `IfcRelAggregates`, makes sure the psets assigned to the relating object (via `IfcRelDefinesByProperties`) are also assigned to every object in `RelatedObjects`.

By default all psets on the relating object are propagated; `--pset` limits this to a named list.

## CLI (proposed)

```bash
clifc propagate INPUT_PATH [-o OUTPUT] [--pset NAME ...] [--recursive/--no-recursive] [--on-conflict skip|overwrite] [--include-quantities] [--dry-run] [-v]
```

- `INPUT_PATH`: an IFC file or a directory (use `DirectoryHelper.collect_ifc_file_paths`).
- `--pset NAME` (repeatable, also accepts a comma-separated list): only propagate psets with these names. Omitted = all psets on the aggregating object. A name not found on any aggregating object gives a warning (not an error); with `-v` list which were missing.
- `--recursive/--no-recursive` (default `--recursive`): continue down nested aggregation (parts that are themselves assemblies pass the psets on to their own parts, top-down).
- `--on-conflict` (default `skip`): what to do when a part already has a pset with the same name. `skip` leaves the part's own pset untouched; `overwrite` replaces the property values with those of the assembly.
- `--include-quantities`: opt-in; also propagate `IfcElementQuantity` sets. Off by default, because an assembly's quantities (e.g. total volume) do not describe its parts.
- `--dry-run`: report what would change, write no file.
- `-o/--output_file`: single-file input only; default `<stem>_propagated.ifc` next to the input (via `Path.with_name`). For a directory input, write `<stem>_propagated.ifc` next to each file.
- `-v/--verbose`: per-part and per-pset diagnostics. Use `rich` for output, `tqdm` for progress over files.

## Behaviour
- Source psets: `IfcPropertySet` reached through `IsDefinedBy` -> `IfcRelDefinesByProperties` on the relating object. `IfcElementQuantity` is included only with `--include-quantities`. Type-level psets (`IfcRelDefinesByType`) are out of scope.
- Assignment, not duplication where possible: add the part to the existing `IfcRelDefinesByProperties.RelatedObjects` of that pset (the same pset instance is shared). Rationale: keeps one source of truth and a small file. Open point: some consumers expect per-object psets; see Open points.
- A part counts as "already having" the pset when it has a pset with the same `Name` (directly assigned). Same instance already assigned = no-op (idempotent: running twice changes nothing).
- `overwrite`: remove the part from the old relationship (drop the relationship if it becomes empty) and assign the assembly's pset.
- Parts that are `IfcSpatialStructureElement`s are included like any other object (no special handling).
- Cycles in aggregation are guarded against (visited set).
- The relating object itself is never modified.

## Design notes
- `services/propagate_service.py` with `PropagateService`; `commands/propagate.py` is a thin click wrapper; register in `cli.py` with `cli.add_command`.
- Service API: `propagate_file(ifc, psets: set[str] | None, recursive: bool, on_conflict: str, include_quantities: bool) -> PropagateStats` (counts of assemblies visited, parts touched, psets assigned, skipped due to conflict, missing pset names). Commands only parse arguments and print stats.
- Use `ifcopenshell.api.pset.assign_pset`-style API only if it supports sharing an existing pset; otherwise edit `RelatedObjects` directly through `ifc.by_type("IfcRelDefinesByProperties")` and `ifcopenshell.api` for creating new relationships so `OwnerHistory`/GUIDs stay valid.
- Process top-down (breadth-first from assemblies that are not themselves parts) so recursion passes inherited psets on.
- Match pset names case-sensitively (consistent with `propcheck`).

## Tasks
- [ ] `PropagateService` with the behaviour above (stats object, idempotent).
- [ ] `commands/propagate.py` with options; register in `cli.py`.
- [ ] File and directory input; default output naming; `--dry-run`.
- [ ] `--pset` filter incl. comma-separated and warning for unknown names.
- [ ] `--recursive` and `--on-conflict` handling.
- [ ] Document in `docs/commands.md` and the code map in `docs/architecture.md`; add an `examples/propagate.bat` smoke script.
- [ ] Add scenarios (prefix S-PRP) to `01a-test-scenarios.md` and tests in `tests/test_propagate.py`.
- [ ] Update the spec index in `docs/specs/README.md`.

## Tests
Build inputs with `tests/ifc_builder.py` (extend it with an aggregate + pset helper if missing):
- Assembly with one pset and two parts: both parts get it; assembly unchanged.
- Assembly with several psets, no `--pset`: all propagated.
- Assembly with an `IfcElementQuantity`: not propagated by default, propagated with `--include-quantities`.
- `--pset A` (and `--pset A,B`, repeated): only those propagated; unknown name warns, exit code 0.
- Nested aggregation: `--recursive` reaches grandchildren; `--no-recursive` only direct parts.
- Part already has same-named pset: `skip` keeps its values, `overwrite` replaces them.
- Idempotence: second run produces no changes and an identical stats report.
- `--dry-run` writes no file; reports expected counts.
- Assembly without psets or without parts: no-op, no error.
- Directory input and default output name; `-o` with a directory input is a usage error (exit 2).
- Output reopens with ifcopenshell, no dangling or empty `IfcRelDefinesByProperties`.
- Aggregation cycle does not loop forever.

## Acceptance criteria
- After `clifc propagate model.ifc`, every object aggregated by an `IfcRelAggregates` is assigned all psets of its relating object (or only the `--pset` ones).
- Re-running is a no-op; existing part psets are preserved under `skip`.
- No file is written with `--dry-run`.
- Output is a valid IFC with no orphaned or empty relationships.
- `docs/commands.md` documents the command; new tests pass; `ruff check tests scripts` is clean.

## Decisions (agreed with user)
- Parts are added to the assembly's existing `IfcRelDefinesByProperties.RelatedObjects` (shared pset instance, no copies). No `--copy` flag.
- Quantity sets (`IfcElementQuantity`: measured values such as length, area, volume) are opt-in via `--include-quantities`; default propagates only `IfcPropertySet`.

## Open points
None.
