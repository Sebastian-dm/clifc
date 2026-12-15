"""Cross-cutting scenarios: IFC schema versions, empty and large models, odd paths, local real models."""
import time
from pathlib import Path

import ifcopenshell
import pytest
from conftest import rule
from test_propcheck import PATTERN, run_propcheck

SCHEMAS = ["IFC2X3", "IFC4", "IFC4X3"]


def small_model(builder, tmp_path, schema, name="model.ifc"):
    b = builder(schema=schema)
    b.add_element(name="in1", x=1, y=1, psets={"KKU": {"Identifikation": "A01"}})
    b.add_element(name="out1", x=100, y=100, psets={"KKU": {"Identifikation": "A02"}})
    return b.write(tmp_path / name)


@pytest.mark.parametrize("schema", SCHEMAS)
def test_S_X_1_all_commands_run_on_every_schema(invoke, tmp_path, builder, write_rules, schema):
    path = small_model(builder, tmp_path, schema)

    result, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert result.exit_code == 0, result.output
    assert {r["name"] for r in rows} == {"in1", "out1"}

    out = tmp_path / f"cropped_{schema}.ifc"
    assert invoke("crop", path, "0 0", "10 10", "-o", out).exit_code == 0
    assert {w.Name for w in ifcopenshell.open(str(out)).by_type("IfcWall")} == {"in1"}

    values = tmp_path / f"values_{schema}.txt"
    assert invoke("valueextract", path, "-p", "KKU.Identifikation", "-o", values, "--no-normalize-wrapped").exit_code == 0
    assert values.read_text(encoding="utf-8").split() == ["A01", "A02"]

    other = small_model(builder, tmp_path, schema, name="other.ifc")
    assert invoke("merge", path, other, "-o", tmp_path / f"merged_{schema}.ifc").exit_code in (0, 2)


def test_S_X_2_large_model_smoke(invoke, tmp_path, builder, write_rules):
    b = builder()
    for i in range(300):
        b.add_element(name=f"w{i}", x=i % 20, y=i // 20, size=0.5, psets={"KKU": {"Identifikation": "A01"}})
    path = b.write(tmp_path / "large.ifc")
    started = time.time()
    result, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert result.exit_code == 0
    assert len(rows) == 300
    assert time.time() - started < 60  # sanity only, not a benchmark


def test_S_X_3_empty_model(invoke, tmp_path, builder, write_rules):
    path = builder().write(tmp_path / "empty.ifc")
    result, rows, outdir = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert result.exit_code == 0 and rows == []
    assert (outdir / "empty.html").exists()
    out = tmp_path / "empty_cropped.ifc"
    assert invoke("crop", path, "0 0", "10 10", "-o", out).exit_code == 0
    values = tmp_path / "v.txt"
    assert invoke("valueextract", path, "-p", "A.B", "-o", values).exit_code == 0
    assert values.read_text(encoding="utf-8") == ""


def test_S_X_4_paths_with_spaces_and_non_ascii(invoke, tmp_path, builder, write_rules):
    folder = tmp_path / "mødel mappe æøå"
    folder.mkdir()
    b = builder()
    b.add_element(name="w", psets={"KKU": {"Identifikation": "A01"}})
    path = b.write(folder / "ä fil 1.ifc")
    result, _rows, outdir = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert result.exit_code == 0, result.output
    assert (outdir / "ä fil 1.html").exists()
    out = folder / "ä crop.ifc"
    assert invoke("crop", path, "0 0", "10 10", "-o", out).exit_code == 0 and out.exists()


@pytest.mark.realmodels
def test_real_models_smoke(invoke, tmp_path):
    """Runs only when local models/*.ifc exist (git-ignored). Checks commands do not crash."""
    models = sorted((Path(__file__).resolve().parents[1] / "models").glob("*.ifc"))
    if not models:
        pytest.skip("no local models/*.ifc")
    rules = Path(__file__).resolve().parents[1] / "config" / "rulesExample.yaml"
    outdir = tmp_path / "reports"
    outdir.mkdir()
    result = invoke("propcheck", models[0], "-r", rules, "-o", outdir)
    assert result.exit_code in (0, 1), result.output
    assert invoke("valueextract", models[0], "-p", "KKU.Identifikation", "-o", tmp_path / "v.txt").exit_code == 0
