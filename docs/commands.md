# CLI Reference

## Overview

CLIFC provides these commands:

- `crop`
- `propcheck`
- `valueextract`
- `merge`

Use:

```bash
clifc --help
```

## crop

Crop an IFC file using two corner points (XY) defining a rectangle.

```bash
clifc crop INPUT_FILE "X1 Y1" "X2 Y2" [-o OUTPUT_FILE] [-v]
```

Options:

- `-o, --output_file`: Output IFC file path.
- `-v, --verbose`: Print additional diagnostics.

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

## Notes

- Paths may include IFC files and/or directories.
- Directory inputs are scanned recursively for `.ifc` files.
- The first file is used as the base model.
