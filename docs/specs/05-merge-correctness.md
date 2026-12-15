# 05 – merge correctness
Status: todo
Priority: medium
Depends on: 01

## Problem
`services/merge_service.py` copies only `IfcObject` instances into the first model with `target.add`. Spatial structure, types, materials, styles and contexts can be lost or duplicated; projects and units are not reconciled. Proximity validation samples only the first 25 products.

## Tasks
- [ ] Investigate `ifcopenshell.api.project.append_asset` and `ifcpatch` `MergeProjects`; decide the approach and document it here.
- [ ] Verify (with a two-file fixture) that spatial hierarchy, type objects, materials and property sets survive; check for duplicate `IfcProject`/units.
- [ ] Make proximity sampling more robust (spread samples, or compare bounding boxes) and make the threshold configurable (`--max-distance`).
- [ ] Share `_placement_world_xy` via `helpers/` (see spec 04).

## Acceptance criteria
- Merged output reopens cleanly and entity counts match the sum of inputs (minus intentional dedupe).
- Existing validations (units, distance) keep their error behavior and exit code 2.
