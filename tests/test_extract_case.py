import importlib.util
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as element_util

ROOT = Path(__file__).resolve().parents[1]


def load_extract_module():
    spec = importlib.util.spec_from_file_location("extract_case", ROOT / "scripts" / "extract_case.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def product_names(path):
    return {p.Name for p in ifcopenshell.open(str(path)).by_type("IfcProduct")}


def test_extract_keeps_target_ancestors_and_data_only(tmp_path, builder):
    b = builder()
    wall_type = b.add_type(name="used_type", psets={"T": {"A": "1"}})
    b.add_type(name="unused_type")
    target = b.add_element(name="target", x=1, psets={"KKU": {"Identifikation": "A01"}}, type_element=wall_type)
    opening = b.add_opening(target)
    b.add_element(name="other", x=50, psets={"KKU": {"Identifikation": "ZZZ"}})
    part = b.add_element(name="part", x=3, container=False)
    sibling = b.add_element(name="sibling", x=4, container=False)
    b.add_assembly([part, sibling], name="assembly", psets={"KKU": {"Identifikation": "B01"}})
    source = b.write(tmp_path / "source.ifc")

    extract = load_extract_module()
    out = tmp_path / "case.ifc"
    extract.extract(source, [target.GlobalId, part.GlobalId], str(out))

    names = product_names(out)
    assert {"target", opening.Name, "part", "assembly", "Storey 0", "Building", "Site"} <= names
    assert not {"other", "sibling"} & names

    model = ifcopenshell.open(str(out))
    kept = next(w for w in model.by_type("IfcWall") if w.Name == "target")
    assert element_util.get_psets(kept)["KKU"]["Identifikation"] == "A01"
    assert element_util.get_type(kept).Name == "used_type"
    assert [t.Name for t in model.by_type("IfcWallType")] == ["used_type"]
    assert all(p.Name != "ZZZ" for p in model.by_type("IfcPropertySingleValue") if p.Name == "Identifikation")


def test_extract_depth_and_anonymize(tmp_path, builder):
    b = builder()
    parts = [b.add_element(name=f"p{i}", x=i, container=False) for i in range(2)]
    assembly = b.add_assembly(parts, name="secret assembly")
    source = b.write(tmp_path / "source.ifc")

    extract = load_extract_module()
    out = tmp_path / "case.ifc"
    extract.extract(source, [assembly.GlobalId], str(out), depth=1, anonymize=True)
    names = product_names(out)
    assert not {"p0", "p1", "secret assembly"} & names  # anonymized
    assert len(ifcopenshell.open(str(out)).by_type("IfcWall")) == 2  # children kept via depth=1
