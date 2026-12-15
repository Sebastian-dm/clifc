from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner
from ifc_builder import IfcBuilder

from clifc.cli import cli

CASES_DIR = Path(__file__).parent / "data" / "cases"


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def invoke(runner):
    def _invoke(*args):
        return runner.invoke(cli, [str(a) for a in args])

    return _invoke


@pytest.fixture
def builder():
    """Factory: builder(schema='IFC4', unit='METRE')."""
    return IfcBuilder


@pytest.fixture
def case_path():
    """Resolve an extracted real-world case file by scenario id (see docs/specs/01a-test-scenarios.md)."""

    def _case_path(scenario_id: str) -> Path:
        path = CASES_DIR / f"{scenario_id}.ifc"
        if not path.exists():
            pytest.fail(f"Case file missing: {path}")
        return path

    return _case_path


@pytest.fixture
def write_rules(tmp_path):
    """Write a propcheck rules file. Returns its path."""

    def _write(rules, defaults=None, name="rules.yaml") -> Path:
        doc = {"version": 1, "rules": rules}
        if defaults is not None:
            doc["defaults"] = defaults
        path = tmp_path / name
        path.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
        return path

    return _write


def rule(prop="KKU.Identifikation", targets=("IfcWall",), rid="R1", **check):
    check.setdefault("required", True)
    return {
        "id": rid,
        "title": f"{rid} title",
        "targetEntities": list(targets),
        "checks": [{"property": prop, **check}],
    }


@pytest.fixture
def messy_model(tmp_path) -> tuple[str, dict[str, object]]:
    """A single model combining many daily real-world situations (see scenario ids).

    Returns (path, refs) where refs maps short names to ifcopenshell entities.
    Boundary-friendly: everything named *_in sits inside 0..20, *_out far away.
    """
    b = IfcBuilder()
    refs: dict[str, object] = {}

    ok = {"KKU": {"Identifikation": "A01", "Lokation": "L10"}}
    refs["wall_ok"] = b.add_element(name="wall_ok", x=1, y=1, psets=ok)  # S-PRP-1
    refs["wall_bad"] = b.add_element(
        name="wall_bad", x=3, y=1, psets={"KKU": {"Identifikation": "wrong", "Lokation": "L10"}}
    )
    refs["wall_missing"] = b.add_element(name="wall_missing", x=5, y=1)
    refs["wall_nogeo"] = b.add_element(name="wall_nogeo", geometry=False, psets=ok)  # S-REP-1
    refs["wall_nogeo_far"] = b.add_element(name="wall_nogeo_far", x=900, y=900, geometry=False, psets=ok)  # S-REP-8

    type_ok = b.add_type(name="type_ok", psets={"KKU": {"Identifikation": "T01"}})  # S-PRP-2
    refs["wall_typed"] = b.add_element(name="wall_typed", x=7, y=1, type_element=type_ok)
    type_over = b.add_type(name="type_over", psets={"KKU": {"Identifikation": "T02"}})  # S-PRP-3
    refs["wall_override"] = b.add_element(
        name="wall_override", x=9, y=1, type_element=type_over, psets={"KKU": {"Identifikation": "A02"}}
    )

    # S-ASM-1: assembly without geometry carries the data; parts carry none
    part_a = b.add_element(name="part_a", x=11, y=1, container=False)
    part_b = b.add_element(name="part_b", x=13, y=1, container=False)
    refs["assembly"] = b.add_assembly([part_a, part_b], name="assembly", psets={"KKU": {"Identifikation": "B01"}})
    refs["part_a"], refs["part_b"] = part_a, part_b

    # S-ASM-3: multi-level, data only on the outermost assembly
    deep = b.add_element(name="deep_part", x=15, y=1, container=False)
    inner = b.add_assembly([deep], name="inner_assembly", contain=False)
    refs["outer_assembly"] = b.add_assembly(
        [inner], name="outer_assembly", psets={"KKU": {"Identifikation": "C01"}}
    )
    refs["inner_assembly"], refs["deep_part"] = inner, deep

    # S-REP-5 / S-REP-6
    refs["opening"] = b.add_opening(refs["wall_ok"], x=1, y=1)
    b.add_layer("LAYER_REP", [refs["wall_ok"]])
    b.add_layer("LAYER_ITEMS", [refs["wall_bad"]], on_items=True)

    # S-PRP-8 / S-PRP-9: Danish characters in names and values
    refs["wall_dk"] = b.add_element(
        name="Væg æøå", x=17, y=1, psets={"KKU": {"Identifikation": "A03", "Bemærkning": "Ændring på åben væg"}}
    )

    path = b.write(tmp_path / "messy.ifc")
    return path, refs
