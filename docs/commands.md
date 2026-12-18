# CLI Reference

## Overview

CLIFC provides these commands:

- `crop`
- `propcheck`
- `valueextract`
- `merge`
- `propagate`

Use:

```bash
clifc --help
```

## crop

Remove everything outside a region from an IFC file. Four modes (subcommands):

```bash
clifc crop rect    INPUT_FILE --xmin X --ymin Y --xmax X --ymax Y [options]
clifc crop bounds  INPUT_FILE [--xmin X] [--ymin Y] [--xmax X] [--ymax Y] [options]
clifc crop radius  INPUT_FILE --x X --y Y --radius R [options]
clifc crop polygon INPUT_FILE --point "X,Y" --point "X,Y" --point "X,Y" [--point ...] [options]
```

- `rect`: all four bounds required.
- `bounds`: like `rect`, every bound optional (at least one). Missing bounds are open: `--ymin 10000` removes everything below the plane y = 10000.
- `radius`: keep elements within `R` of the point.
- `polygon`: corners in order (either direction, closes automatically, concave allowed, at least 3). Alternatively `--points-file FILE` with one `X,Y` per line (`#` comments allowed).
- A min greater than its max is an error (exit code 2). Bounds are inclusive.
- Coordinates are world coordinates in metres (the map CRS when the model has an `IfcMapConversion`); the model's length unit is handled automatically. Negative values: `--xmin=-5` or `--xmin -5`.

Options (all modes):

- `--include [touching|inside]` (default `touching`): keep elements that touch the region, or only those fully inside.
- `--footprint [bounds|vertex]` (default `bounds`): `bounds` judges each element by its full XY bounding rectangle (a diagonal wall counts when its rectangle touches). `vertex` judges by the element's vertices (`touching` = any vertex inside, `inside` = all inside). `vertex` is tighter for diagonal elements but does not count an element that spans the region without a vertex inside it.
- `-o, --output_file`: Output IFC file (default `<name>_cropped.ifc` next to the input).
- `-v, --verbose`: Print additional diagnostics.

Parts of an assembly are judged individually; an assembly is removed when no parts remain. Elements without geometry are judged by their placement point.

Deprecated: `clifc crop INPUT_FILE "X1 Y1" "X2 Y2"` still works, prints a warning and runs `crop rect`.

## propcheck

Validate IFC properties against YAML rules and generate reports.

```bash
clifc propcheck [PATHS]... -r RULES_FILE [options]
```

Options:

- `-r, --rulespath`: Path to YAML rules file (required).
- `-o, --outputfolder`: Output folder for reports. Default: next to the input file, or the current folder when several inputs are given.
- `-s, --schemapath`: Override JSON schema path.
- `-t, --templatepath`: Override HTML template path.
- `-c, --csv_out`: Generate CSV output.
- `-a, --all`: Include passing rows in CSV.
- `--fail-on [violation|warning|never]`: When to exit with code 1 (default: `violation`).
- `-v, --verbose`: Verbose output.

Outputs:

- `propcheck_report.html`
- `propcheck_report.csv` (when `--csv_out` is used)

Report files are named after the input file when a single file is checked.
`--templatepath` and `--schemapath` override the bundled template and rules schema.
When several inputs share a file name, the `file` column shows the path relative to their common folder.

Exit codes: `0` no failing checks, `1` violations (or warnings with `--fail-on warning`), `2`/`3` invalid input or rules (`3` = rules file invalid or not matching the schema).

Rules file notes:

- `targetEntities` include subtypes (`IfcElement` covers `IfcWall`); an element matched by several entries is checked once. An entity name that does not exist in a file's IFC schema is reported as a warning and skipped.
- `defaults.ignoredEntities` also covers subtypes.
- `inherit` (in `defaults`, overridable per check) controls where a property may be read from: `type` (the element's type; the default) and `parent` (aggregate parents, nearest first, e.g. parts of an `IfcElementAssembly`). Example: `inherit: [type, parent]`. An element's own value wins over its type's, and a nearer parent wins over a farther one. `targetEntityProperties` filters use `defaults.inherit`.

## valueextract

Extract values for a property path in `PsetName.PropertyName` format.

```bash
clifc valueextract [PATHS]... -p PSET.PROPERTY [options]
```

Options:

- `-p, --property-name`: Property path (required).
- `-o, --out`: Output text file path.
- `--dedupe / --no-dedupe`: Remove duplicate values (default: on).
- `--skip-empty / --no-skip-empty`: Skip empty values (default: on).
- `--ccs-xlsx`: Optional lookup file with `CCS` and `Hovedbegreb` columns.
- `--concat-separator`: Separator used for concatenated lookup output.
- `--default-hovedbegreb`: Fallback text when lookup misses.
- `--no-normalize-wrapped`: Disable wrapped-value normalization.

## merge

Combine IFC objects from multiple input IFC files into one output IFC file.

```bash
clifc merge [PATHS]... [-o OUTPUT_FILE] [-v]
```

Options:

- `-o, --output-file`: Output merged IFC path (default: `merged.ifc`).
- `-v, --verbose`: Print additional validation details.

## propagate

Assign the psets of an `IfcRelAggregates` relating object (assembly) to every object it aggregates. Parts are added to the assembly's existing `IfcRelDefinesByProperties` (shared pset, no copies). Re-running changes nothing.

```bash
clifc propagate INPUT_PATH [-o OUTPUT_FILE] [--pset NAME]... [--recursive/--no-recursive] [--on-conflict skip|overwrite] [--include-quantities] [--dry-run] [-v]
```

Options:

- `INPUT_PATH`: IFC file or directory.
- `-o, --output_file`: Output path, single-file input only (default: `<stem>_propagated.ifc` next to each input).
- `--pset`: Pset name to propagate; repeatable or comma-separated. Default: all psets on the aggregating object. Unknown names give a warning.
- `--recursive/--no-recursive`: Pass psets on through nested aggregation (default: recursive).
- `--on-conflict`: Part already has a pset with the same name: `skip` (default) keeps it, `overwrite` replaces it.
- `--include-quantities`: Also propagate `IfcElementQuantity` sets (off by default).
- `--dry-run`: Report changes, write nothing.
- `-v, --verbose`: Per-part details.

## Notes

- Paths may include IFC files and/or directories.
- Directory inputs are scanned recursively for `.ifc` files.
- The first file is used as the base model.
