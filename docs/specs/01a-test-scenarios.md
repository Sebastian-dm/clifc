# 01a – Test scenario catalog (real-world IFC cases)
Part of [01 – Testing foundation](01-testing.md). Status: todo

Purpose: tests must reflect daily IFC reality, not only clean toy models. Each scenario has an ID that tests reference (e.g. `# S-ASM-2`) so coverage can be tracked.

"Code today" notes come from reading the source, **not** from running it. Treat them as hypotheses that the tests must confirm or refute. Gaps map to the spec that should fix them.

Legend for status per scenario: `[ ]` no test yet, `[x]` test written, `[~]` test written and xfail (known gap).

## Fixture strategy

- `tests/ifc_builder.py`: a small builder API over `ifcopenshell.api` (project, units, storeys, walls with or without geometry, assemblies, psets, types, layers, map conversion).
- One composite fixture, **`messy_model`**, containing most scenarios below at once, since real files are messy in combination. Individual scenario fixtures stay small and targeted.
- Optional `realmodels` marker: if `models/*.ifc` exists locally, run smoke tests (no crash, sane counts) over them; skipped when absent. Never committed.

## A. Representation and geometry (crop, propcheck layers)

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-REP-1 | Element with no `Representation` (abstract/logical object, e.g. assembly, space, group) | `crop` only considers products with representation, so these are never removed even when all their children are cropped away; `propcheck` handles it (layers → `""`) | 04 |
| S-REP-2 | Representation exists but yields no geometry (empty items, unsupported type) | `crop` geometry failure is swallowed; falls back to placement | 04 |
| S-REP-3 | Mapped items (types shared via `IfcMappedItem`, many instances of one `IfcRepresentationMap`) | Should work via world coords; verify bbox correct per instance | 04 |
| S-REP-4 | Element placed relative to a chain (storey → building → site placements, nested `PlacementRelTo`) | `placement_world_xy` uses `get_local_placement`; verify with offset storeys | 04 |
| S-REP-5 | `IfcOpeningElement` / voids and fillings (door/window in wall) | Openings are `IfcProduct` with representation; removing a wall may leave orphan opening or dangling `IfcRelVoidsElement` | 04 |
| S-REP-6 | Presentation layers assigned to the representation vs. to individual items | `element_layers` checks both; test both and mapped items | 03 |
| S-REP-7 | Large/multi-body element spanning the crop boundary | Kept if bbox intersects; verify boundary-touching and partial overlap | 04 |
| S-REP-8 | Element with placement only (no representation) inside / outside boundary | Judged by its placement point (spec 04) | 04 |

## B. Assemblies, aggregation and property inheritance

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-ASM-1 | `IfcElementAssembly` (no geometry) aggregating parts (with geometry) via `IfcRelAggregates`; properties only on the assembly | `propcheck` uses `get_psets` on each element, which inherits from the type but **not** from the aggregating parent, so parts fail "required property" checks | 03 |
| S-ASM-2 | Same, but properties only on the parts and the rule targets the assembly | Rule on assembly fails though parts carry it; decide desired semantics | 03 |
| S-ASM-3 | Multi-level aggregation (assembly → sub-assembly → part) | Needs recursive parent/child traversal | 03 |
| S-ASM-4 | Assembly children partly inside, partly outside the crop boundary | Children removed individually, assembly left with partial parts; decide: keep whole assembly or cut children | 04 |
| S-ASM-5 | `IfcRelNests` (e.g. distribution ports, element components) | Not handled anywhere; verify nothing crashes | 03/04 |
| S-ASM-6 | `IfcGroup` / `IfcSystem` membership via `IfcRelAssignsToGroup` | Properties on the group, not the members | 03 |
| S-ASM-7 | Element contained in spatial structure (`IfcRelContainedInSpatialStructure`) AND aggregated | Counted once? Merge/crop must not duplicate relations | 04/05 |

## C. Properties and values

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-PRP-1 | Property on occurrence only | OK in both `propcheck` and `valueextract` | – |
| S-PRP-2 | Property on the **type object** only (`IfcRelDefinesByType`, `HasPropertySets`) | `propcheck` finds it (get_psets inherits); `valueextract` reads only `IsDefinedBy`, so **misses** type psets | 06/new |
| S-PRP-3 | Same pset name on type and occurrence with different values | `get_psets` occurrence wins; test expected precedence is documented | 03 |
| S-PRP-4 | Multiple psets with the same name on one element (duplicates, or reused via `IfcRelDefinesByProperties` with several relations) | `valueextract` returns every value; `propcheck` sees only one merged dict | 03 |
| S-PRP-5 | One `IfcPropertySet` shared by many elements (one pset, many `RelatedObjects`) | Fine; verify counts | – |
| S-PRP-6 | Value types: string, integer, real, boolean, enumerated, list, bounded, table, reference; empty string; null; `IfcLabel` with whitespace | `valueextract` handles single/enumerated/list only; bounded/table/reference silently dropped | 06/new |
| S-PRP-7 | Quantities (`IfcElementQuantity`) vs properties with same names | `propcheck` includes qtos (`psets_only=False`); `valueextract` ignores them | 06/new |
| S-PRP-8 | Names with spaces, Danish characters (æøå), different case, trailing whitespace | `propcheck` case-insensitive by default; `valueextract` is exact-match | 03/06 |
| S-PRP-9 | IFC-encoded text (`\X2\00E6\X0\`) and files with BOM/ISO-8859-1 | ifcopenshell decodes; verify CSV/HTML/txt output is UTF-8 correct | 03 |
| S-PRP-10 | `#attr:Name` / `#attr:ObjectType` checks, None attributes | Covered in `resolve_property`; test None → missing | 03 |
| S-PRP-11 | Regex: partial match vs `fullmatch`, invalid regex | Uses `fullmatch`; invalid regex = fail; test both | 03 |
| S-PRP-12 | Rule `required: true` vs missing-property policy `warn`/`fail`/other | Policy other than warn/fail returns `None` (= pass) for missing required; confirm | 03 |

## D. Rules engine (propcheck)

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-RUL-1 | Overlapping targets (`[IfcElement, IfcWall]`): subtype matched by both | `by_type` includes subtypes; the element is checked and counted twice | 03 |
| S-RUL-2 | `ignoredEntities` incl. subtype (e.g. ignore `IfcOpeningElement` when targeting `IfcElement`) | Compares exact `is_a()` string only; subtypes of an ignored entity are not ignored | 03 |
| S-RUL-3 | Entity unknown in the file's schema (e.g. `IfcBuiltElement` on IFC2X3) | Exception swallowed silently; user sees zero results without warning | 03 |
| S-RUL-4 | `targetEntityProperties` filter groups (OR between groups, AND within) | Needs tests incl. missing property → no match | 03 |
| S-RUL-5 | Rule with zero matching elements | Reports `checked: 0`; make sure it is not rendered as "pass" | 03 |
| S-RUL-6 | Rules file violating the schema; missing file; empty YAML | `sys.exit(3)` in constructor today | 03 |
| S-RUL-7 | Several IFC files with identical GlobalIds / same file name in different folders | Report name & output dir derived from first file only; rows keyed by file **name** (collides across folders) | 03 |
| S-RUL-8 | Unreadable/corrupt IFC among valid ones | `propcheck` skips with message; exit code should reflect it | 03/06 |
| S-RUL-9 | Exit codes: 0 pass, 1 violations (warnings alone → 0) | Done in spec 00; lock it in with tests | – |
| S-RUL-10 | Custom `--templatepath` / `--schemapath` | Fixed in spec 00; lock in | – |

## E. Merge

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-MRG-1 | Two discipline models, each with its own `IfcProject`, `IfcSite`, `IfcBuilding`, storeys | Only `IfcObject`s copied; second project/site/building duplicated or relations lost | 05 |
| S-MRG-2 | Identical GlobalIds in both files (same storey/site exported twice) | `target.add` may create duplicate GUIDs | 05 |
| S-MRG-3 | Different units (mm vs m) | Rejected with error (test) | – |
| S-MRG-4 | Different IFC schemas (IFC2X3 + IFC4) | Not checked; `target.add` across schemas is unsafe | 05 |
| S-MRG-5 | Files far apart (different coordinate systems / map conversions) | Rejected by 500 m rule; sampling only 25 products | 05 |
| S-MRG-6 | Objects without placement; models where sampled points are all `None` | Raises "could not find test objects" | 05 |
| S-MRG-7 | Types, materials, styles, layers, classifications and property sets survive merge | Only objects are added; verify inverse closure is copied | 05 |
| S-MRG-8 | Assemblies and spatial containment survive merge (relations preserved) | Relations belong to `IfcRelationship`, not `IfcObject` | 05 |
| S-MRG-9 | Directory input with nested folders, upper-case `.IFC`, non-IFC files | `DirectoryHelper` only matches lower-case `*.ifc` via `rglob` (case-sensitive on Linux) | 06 |
| S-MRG-10 | Output folder does not exist; output equals an input file | Creates folder; overwriting an input should be refused | 05 |

## F. Crop

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-CRP-1 | Model with `IfcMapConversion` offset vs. model without | Offset subtracted; rotation (`XAxisAbscissa/Ordinate`) and scale ignored | 04 |
| S-CRP-2 | Model units in mm while crop points are in metres/map units | Units ignored; boundary wrong by 1000x | 04 |
| S-CRP-3 | IFC2X3 file (no `IfcMapConversion`) | Falls back to 0,0; verify no crash | 04 |
| S-CRP-4 | Points with extra spaces, commas, negative numbers, reversed corner order | `split(" ")` breaks on double space; reversed handled by min/max | 04 |
| S-CRP-5 | Crop that removes everything / nothing | Output still written; summary counts correct | 04 |
| S-CRP-6 | Removing an element that is part of relations (`IfcRelAggregates`, containment, `IfcRelVoidsElement`, `IfcRelDefinesByProperties`) | `ifc.remove` leaves relations with dangling/shorter lists; empty relations remain | 04 |
| S-CRP-7 | Spatial elements (storey, site) with geometry or placement outside the boundary | Handled like any product with representation | 04 |
| S-CRP-8 | Default output name when input path contains `.ifc` in a folder name or uppercase `.IFC` | `replace(".ifc", ...)` misbehaves | 04 |
| S-CRP-9 | Output re-opens in ifcopenshell and passes basic integrity (no dangling references) | Not verified today | 04 |
| S-CRP-10 | `rect`/`bounds` modes: open sides, plane on the boundary, `min > max` error, no bound given | Implemented in spec 04 | 04 |
| S-CRP-11 | `radius` mode: inside, straddling, outside, `R <= 0`, mm model, map conversion | Implemented in spec 04 | 04 |
| S-CRP-12 | `polygon` mode: concave shape, winding, boundary, invalid polygons, `--points-file` | Implemented in spec 04 | 04 |
| S-CRP-13 | `--footprint bounds` vs `vertex` for diagonal elements and elements spanning the region | Implemented in spec 04 | 04 |
| S-CRP-14 | Deprecated positional form `crop FILE "X1 Y1" "X2 Y2"` | Routed to `rect` with a warning | 04 |

## G. valueextract

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-VAL-1 | Values from types, occurrences, spatial elements (iterates `IfcObjectDefinition`) | Occurrence/own psets only (see S-PRP-2) | 06/new |
| S-VAL-2 | Dedupe/sort stability, `--no-dedupe`, `--no-skip-empty` | Fixed in spec 00; lock in | – |
| S-VAL-3 | CCS xlsx: missing columns, empty sheets, duplicate CCS keys, whitespace keys, default fallback | Several branches in `load_css_hovedbegreb_lookup`/`match_and_concat` | 06 |
| S-VAL-4 | `_property_string_treatment` normalisation on realistic CCS strings | Hard-coded, undocumented rules; characterise with tests | 06 |
| S-VAL-5 | Multiple files, one corrupt | Corrupt file warning to stderr, rest processed | – |

## H. Cross-cutting

| ID | Scenario | Code today (hypothesis) | Gap spec |
|----|----------|--------------------------|----------|
| S-X-1 | IFC2X3, IFC4, IFC4X3 versions of the same small model | Each command should run on all three | 01 |
| S-X-2 | Large model smoke (thousands of elements, built by a loop) | Performance sanity only (e.g. < N s); no assertions on speed in CI | 01 |
| S-X-3 | Empty model (project only) | No crash; sensible message | 01 |
| S-X-4 | Windows paths with spaces and non-ASCII characters in file names | CLI paths and report names | 01 |

## How tests should use this catalog

1. Add `tests/test_<command>_scenarios.py` per command; name tests `test_<scenario_id>_<short_description>` and reference the ID in a comment.
2. Where the desired behavior differs from "Code today", the test asserts the **desired** behavior and is marked `xfail(strict=True, reason="spec NN")` (pending the user's answer in spec 01).
3. When a scenario is covered, tick it in the table above (or add a status column once tests exist) and keep the matching spec's tasks in sync.
4. When a new real-world file reveals a new case, add a new ID here first, then the test.

## Adding new cases later (workflow)

Two routes, both end in a scenario ID in this catalog plus a test that references it.

1. **Builder route (default).** Reproduce the case in code with `tests/ifc_builder.py` (a new builder function or option) and add it to `messy_model` or a dedicated fixture. Fully reviewable in diffs, schema-portable (IFC2X3/IFC4/IFC4X3), no binary files.
2. **Extract route (when a real file shows a problem that is hard to rebuild).** `scripts/extract_case.py <model.ifc> --guids <GUID,...> [--depth N] -o tests/data/cases/<scenario-id>.ifc` writes a minimal file: the listed elements plus everything they reference (types, psets, placements, parent assemblies, spatial path), with names/text optionally anonymized (`--anonymize`). The result is small enough to commit; `.gitignore` gets an exception for `tests/data/cases/*.ifc` (real project models stay ignored). Each case file is accompanied by a one-line entry in `tests/data/cases/README.md` (source kind, what it demonstrates, scenario ID).

Rules for every new case:
- Add the scenario row here first (ID, what happens, expected behavior).
- Write the failing test, then fix the code; flip any `xfail` when fixed.
- Never commit client data: only anonymized, minimal extracts.
- Tests load extract-route files through a shared `case_path("<scenario-id>")` fixture so they are discoverable by ID.
## Decisions and open questions

Decided:
- **Assemblies in `propcheck` (S-ASM-1/2/3):** a part with a parent (`IfcRelAggregates`) must be able to be evaluated against the parent's properties. This is configurable **in the rules file**, e.g. a `defaults.inherit` list and a per-check `inherit` override (proposal: values `type`, `parent`; `parent` walks up all aggregation levels, nearest wins). Needs a schema change (`propcheck.schema.json`) and docs in `docs/rules.md` (specs 03 and 09). Tests must cover: option off, on, nearest-wins, multi-level.
- **Assemblies in `crop` (S-ASM-4):** parts are cut individually. An assembly itself (no representation) is removed only when it has no remaining parts (spec 04).

- **`valueextract` scope (S-PRP-2/6/7):** also read type properties and quantities. Bounded, table and reference values stay out of scope for now (spec 06).
- **Merge with duplicate GlobalIds (S-MRG-2):** append by default. If duplicate GlobalIds are found between inputs, **fail** with a clear error listing (a sample of) the duplicates and an instruction to rerun with `--dedupe-guid`, which skips elements already present. Exit code 2 (spec 05). GUIDs collide when files come from the same source (re-exports, area-split exports, crop output merged back).

Open: none. Remaining question in spec 01: whether known-gap tests use `xfail(strict=True)` or fail outright.