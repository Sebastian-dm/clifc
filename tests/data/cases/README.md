# Extracted real-world test cases

Small, anonymized IFC files extracted from real models, one per scenario in
[`docs/specs/01a-test-scenarios.md`](../../../docs/specs/01a-test-scenarios.md).
Load them in tests with the `case_path("<scenario-id>")` fixture.

Create one with:

```bash
python scripts/extract_case.py path/to/real.ifc --guids <GUID1>,<GUID2> --depth 1 --anonymize -o tests/data/cases/<scenario-id>.ifc
```

Rules:
- Only minimal, anonymized extracts. Review the file before committing: property **values** are not anonymized.
- Never commit full project models (`*.ifc` is git-ignored except in this folder).
- Add one line per file below.

| File | Scenario | What it demonstrates |
|------|----------|----------------------|
| _(none yet)_ | | |
