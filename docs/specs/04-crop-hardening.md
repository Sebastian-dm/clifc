# 04 – crop hardening
Status: todo
Priority: medium
Depends on: 01

## Problem
`services/crop_service.py` is fragile.
- Coordinates parsed with `split(" ")` (breaks on double spaces or commas, no validation).
- Default output name via `input_file.replace(".ifc", "_cropped.ifc")` mangles paths containing `.ifc` elsewhere.
- Bare `except Exception` hides geometry failures and silently falls back to placement point.
- `ifc.remove(prod)` leaves dangling relationships and spatial containment.

## Tasks
- [ ] Parse points with `split()`, accept `,`/`;` separators, raise a clear `click.BadParameter` on invalid input.
- [ ] Build default output with `Path.with_name(f"{stem}_cropped{suffix}")`.
- [ ] Count and (verbose) report elements where geometry failed and placement fallback was used.
- [ ] Remove elements with `ifcopenshell.api.root.remove_product` (as in `purge_service`) and verify no orphaned relationships remain.
- [ ] Add type hints; move `placement_world_xy` to `helpers/` (shared with merge, see spec 05).

## Acceptance criteria
- Tests from spec 01 for inclusion/exclusion pass; output file validates by reopening with ifcopenshell.
