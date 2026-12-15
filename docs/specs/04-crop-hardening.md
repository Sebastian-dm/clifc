# 04 – crop: modes and hardening
Status: done
Priority: medium
Depends on: 01

## Problem
`crop` supports one fixed mode (two rectangle corners given as quoted strings) and is fragile:
- Coordinates parsed with `split(" ")` (breaks on double spaces or commas, no validation); negative values are read by click as options.
- Only a rectangle can be cropped to; there is no way to keep "everything within N metres of a point".
- Default output name via `input_file.replace(".ifc", "_cropped.ifc")` mangles paths containing `.ifc` elsewhere.
- Bare `except Exception` hides geometry failures and silently falls back to the placement point.
- `ifc.remove(prod)` leaves dangling relationships; assemblies left with no parts remain.
- Model length units are ignored (a millimetre model is cropped as if it were metres).

## Goal
A `crop` command with selectable modes and a shared, tested core:

1. **Rectangle mode (`rect`)**: keep elements inside a rectangle given by `xmin, ymin, xmax, ymax` (all four required).
2. **Bounds mode (`bounds`)**: like `rect`, but every bound is optional (at least one required). Missing bounds are open, so `--ymin 10000` keeps everything on or above the plane `y = 10000` and removes everything below it; `--xmin 5 --xmax 20` keeps a vertical strip.
3. **Radius mode (`radius`)**: keep elements within a radius of a point `x, y`.
4. **Polygon mode (`polygon`)**: keep elements within an arbitrary polygon given by its corner points (handles). Covers shapes such as a hull around an irregular site, an L-shaped area or a rotated rectangle.

All modes share the inclusion rule, coordinate handling (map conversion offset, model units), assembly handling and output handling.

## Decisions (agreed with user)
- **CLI shape: subcommands** (`crop` becomes a click group).
- **Old positional form (`crop model.ifc "X1 Y1" "X2 Y2"`) stays working for now with a deprecation warning**; it is routed to the rectangle mode. Removal is a later, separate decision.
- **Inclusion is a parameter, for all modes**: `--include touching|inside`.
  - `touching` (default): keep an element when it touches or overlaps the region (what "it" is depends on `--footprint`, below). Matches today's rectangle behaviour (see S-REP-7).
  - `inside`: keep an element only when it lies wholly within the region. For an open bound such as `--ymin 10000` this means everything is on the kept side.
  - Elements without geometry are judged by their placement point; for a point `touching` and `inside` are the same.
- **Footprint is a parameter, for all modes**: `--footprint [bounds|vertex]`, default `bounds`.
  - `bounds` (default): the element is its full XY bounding rectangle (min/max of all its vertices). `touching` = the rectangle touches or overlaps the region; `inside` = the rectangle is wholly within the region. A diagonal wall therefore counts as touching when its bounding rectangle touches, even if the wall itself does not.
  - `vertex`: the element is the set of its vertices (end points and all other vertex points of its geometry, projected to XY). `touching` = any vertex is inside the region; `inside` = all vertices are inside. Known limitation: an element that spans the region without any vertex inside it (e.g. a long wall crossing a narrow strip, or a large slab covering a small circle) is not `touching`. Documented in the help text; `bounds` is the right choice for such cases.
  - For `rect`/`bounds` with `inside`, both footprints give the same result, since a rectangular region contains a shape exactly when it contains its bounding rectangle.
- **`bounds` is the general case and `rect` is `bounds` with all four bounds required.** Bounds are inclusive (an element exactly on the plane `y = 10000` is kept).
- Parts of an assembly are judged and cut individually; an assembly is removed only when it has no remaining parts (decision from 01a, S-ASM-4). This applies recursively to nested assemblies.
- Coordinates are given in world units (metres, in the map CRS when the model has an `IfcMapConversion`); the service converts to the model's length unit. The map conversion offset is applied as today.

## CLI (proposed)

```bash
clifc crop rect   INPUT_FILE --xmin XMIN --ymin YMIN --xmax XMAX --ymax YMAX [options]
clifc crop bounds INPUT_FILE [--xmin XMIN] [--ymin YMIN] [--xmax XMAX] [--ymax YMAX] [options]
clifc crop radius INPUT_FILE --x X --y Y --radius R [options]
clifc crop polygon INPUT_FILE --point "X,Y" --point "X,Y" --point "X,Y" [--point ...] [options]
```

Common options: `-o/--output_file`, `--include [touching|inside]` (default `touching`), `--footprint [bounds|vertex]` (default `bounds`), `-v/--verbose`.

- Named options (not positional numbers) so that negative coordinates work and the order of values cannot be mixed up.
- `rect`: all four bounds required. `bounds`: any subset, but at least one (otherwise usage error: "nothing to crop"). Examples: `crop bounds m.ifc --ymin 10000` (drop everything below y = 10000), `crop bounds m.ifc --xmax 500 --ymax 800` (keep the lower-left quadrant).
- In `rect` and `bounds`, `min > max` on an axis is a usage error (exit code 2) with a message naming the axis and both values, e.g. `--xmin (20) must not exceed --xmax (5)`. Values are never swapped silently. (Equal values are allowed and give a zero-width region.)
- `radius` requires `R > 0`.
- `polygon`: `--point "X,Y"` is repeated once per handle, in order around the polygon (either winding direction; the polygon is closed automatically, so do not repeat the first point). Alternatively `--points-file FILE` with one `X,Y` per line (blank lines and `#` comments ignored); the two sources are mutually exclusive. Negative and decimal values work (`--point="-5,2.5"` form is documented for negatives). Validation, all usage errors (exit code 2): fewer than 3 points, an unparsable point, zero area (all points collinear or identical), a self-intersecting polygon (message tells the user the polygon is invalid and why). Concave polygons are allowed. Coordinates are world units, like the other modes.
- Legacy: `clifc crop INPUT_FILE "X1 Y1" "X2 Y2"` keeps working, prints `Deprecated: use "crop rect"`, and maps to `rect` (min/max taken per axis, as today). Parsing is made robust (whitespace and `,`/`;` separators, clear usage error on invalid input, exit code 2).
- Default output: `<stem>_cropped.ifc` next to the input, built with `Path.with_name`.

## Design notes
- Extract the element's XY vertices once (`element_xy_points`, `numpy` array). Both footprints derive from it: `bounds` = min/max of the points, `vertex` = the points themselves.
- Add an abstract "region" with three implementations exposing `touches_box(box)`, `contains_box(box)`, `touches_points(points)` and `contains_points(points)`:
  - `BoundsRegion(xmin, ymin, xmax, ymax)` with `None` for open sides. Pure comparisons, no polygon, so no infinite coordinates in shapely. Used by `rect` and `bounds`.
  - `RadiusRegion(x, y, r)`: points by distance `<= r` (exact); boxes via shapely `box(...)` against `Point(x, y).buffer(r, resolution=64)` (document the small circle approximation error).
  - `PolygonRegion(points)`: shapely `Polygon` (validated with `is_valid`, area > 0), wrapped with `shapely.prepared.prep` for speed. Points use `covers` (boundary counts as inside, consistent with inclusive bounds); boxes use `intersects` / `covers` on `box(...)`. `radius` and `polygon` share one shapely-based base class.
- `object_outside_boundary` becomes `is_kept(product, region, include, footprint)`.
- Keep the service API (`crop_file`) mode-agnostic: it takes a region and `include`; commands only build the region.
- Click group routing for the legacy form: a custom `click.Group` whose `parse_args` detects a first argument that is not a known subcommand and treats the call as legacy `rect`. Risk: help output and error messages for a mistyped subcommand must still be sensible; cover with tests.
- `placement_world_xy` moves to `helpers/` (shared with merge, see spec 05).

## Tasks
- [x] Introduce the region abstraction (bounds, radius), the `--include` and `--footprint` parameters; keep geometry-then-placement fallback.
- [x] Turn `crop` into a group with `rect`, `bounds`, `radius` and `polygon` subcommands (named options, validation, exit code 2 on bad input).
- [x] Legacy positional form routed to `rect` with a deprecation warning; robust parsing of the old strings.
- [x] Apply the model length unit to region coordinates (mm and metre models, S-CRP-2).
- [x] Remove elements with `ifcopenshell.api.root.remove_product` (as in `purge_service`); no dangling relations (S-CRP-6).
- [x] Remove assemblies left without parts, recursively (S-ASM-4).
- [x] Default output name via `Path.with_name` (S-CRP-8).
- [x] Count and (verbose) report elements where geometry failed and the placement fallback was used; replace the bare `except Exception` with specific exceptions.
- [x] Type hints; move `placement_world_xy` to `helpers/`.
- [x] Update `docs/commands.md`, the `.bat` examples in `examples/` and `AGENTS.md` if they mention `crop`.
- [x] Tests (see below).

## Tests
Existing `tests/test_crop.py` uses the old positional form. Migrate the helper to the new subcommands and keep:
- A few tests that exercise the legacy form (works, prints deprecation, same result as `rect`).
- Existing xfails for spec 04 (S-CRP-4 parsing, S-CRP-2 units, S-ASM-4 empty assemblies, S-CRP-6 relations, S-CRP-8 output name): flip them as the tasks land. S-CRP-4 (negative numbers, whitespace, commas, clean error) now partly applies to the legacy parser and partly to the new named options.
- New scenarios (add to `01a-test-scenarios.md`, prefix S-CRP):
  - `rect`: keep/remove, partial overlap (`touching` keeps, `inside` removes), fully inside kept in both, `xmin > xmax` error, negative and decimal values, map conversion offset.
  - `bounds`: `--xmin` greater than `--xmax` (and the same for y) gives exit code 2 with the message above; equal values are accepted; only `--ymin` (keeps at or above the plane, removes below); only `--xmax`; two opposite sides (a strip); all four equals `rect`; no bound given is a usage error; an element exactly on the plane is kept; `touching` vs `inside` for an element straddling the plane; element without geometry judged by placement; negative bounds; bounds in world coordinates with a map conversion and in a millimetre model.
  - `radius`: element at distance < R kept; at distance > R removed; element whose footprint straddles the circle (`touching` keeps, `inside` removes); element whose bounding box corner is outside the circle but whose box intersects it; R <= 0 error; radius in a millimetre model; centre given in world coordinates with a map conversion.
  - `--footprint`: diagonal wall whose bounding rectangle touches the region but whose vertices do not (`bounds` keeps, `vertex` removes); `inside` with one vertex outside (both remove); wall crossing a strip with no vertex inside (`vertex` removes, `bounds` keeps, documents the limitation); `radius` with a diagonal wall near the circle edge in both footprints; default is `bounds`.
  - `polygon`: triangle and concave (L-shaped) polygon; element inside / outside / straddling an edge (`touching` vs `inside`); the concave notch (an element in the notch is removed with `vertex` footprint and `inside`; with `bounds` its rectangle may touch the polygon, documenting the difference); clockwise and counter-clockwise input give the same result; point on the boundary is kept; fewer than 3 points, collinear points, self-intersecting (bow-tie) polygon, malformed `--point` and `--point` combined with `--points-file` are exit code 2 with a clear message; `--points-file` with comments and blank lines; negative coordinates; world coordinates with a map conversion; millimetre model.
  - Elements without geometry in both modes (placement point; `touching` == `inside`).
  - Assemblies in `radius` mode: parts cut individually, empty assembly removed.
  - Mutually exclusive misuse (`rect` without all four bounds, `radius` without `--radius`) gives a usage error (exit 2).

## Acceptance criteria
- `crop rect`, `crop bounds`, `crop radius` and `crop polygon` work with both `--include` values and both `--footprint` values and pass the new tests.
- The legacy positional form still produces the same output as `crop rect` and warns.
- All spec 04 xfails in `tests/test_crop.py` are removed because they pass.
- Output file reopens with ifcopenshell and has no orphaned relationships.
- `docs/commands.md` and `examples/` use the new syntax.

## Open points
None. (Footprint decided: `--footprint [bounds|vertex]`, default `bounds`.)


## Implemented
- Code: `commands/crop.py` (group, subcommands, legacy routing), `services/crop_regions.py` (regions), `services/crop_service.py`, `helpers/placement.py`.
- Elements without representation but with a placement (`IfcElement`) are now judged by their placement point; spatial structure elements are never judged.
- Tests: `tests/test_crop.py` (all spec 04 xfails removed, scenarios S-CRP-10..14 added).

