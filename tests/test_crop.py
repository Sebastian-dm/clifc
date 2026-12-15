from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as element_util
import pytest

XFAIL_04 = lambda why: pytest.mark.xfail(strict=True, reason=f"spec 04: {why}")

BOX = ("0 0", "10 10")


def names(path):
    model = ifcopenshell.open(str(path))
    return {p.Name for p in model.by_type("IfcProduct")}


def crop(invoke, source, p1=BOX[0], p2=BOX[1], out=None):
    out = out or Path(source).with_name("cropped.ifc")
    result = invoke("crop", source, p1, p2, "-o", out)
    return result, out


@pytest.fixture
def basic(tmp_path, builder):
    b = builder()
    for name, x, y in [("in1", 1, 1), ("in2", 5, 5), ("out1", 100, 100), ("out2", -50, 3)]:
        b.add_element(name=name, x=x, y=y)
    return b.write(tmp_path / "basic.ifc")


def test_S_CRP_1_keeps_inside_removes_outside(invoke, basic):
    result, out = crop(invoke, basic)
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert {"in1", "in2"} <= remaining
    assert not {"out1", "out2"} & remaining
    assert "Elements deleted outside boundary: 2" in result.output


def test_S_CRP_9_output_is_valid_and_spatial_structure_kept(invoke, basic):
    _, out = crop(invoke, basic)
    model = ifcopenshell.open(str(out))
    assert model.by_type("IfcProject") and model.by_type("IfcSite") and model.by_type("IfcBuildingStorey")
    wall = next(w for w in model.by_type("IfcWall") if w.Name == "in1")
    assert element_util.get_container(wall).is_a("IfcBuildingStorey")


def test_S_CRP_4_reversed_corner_order(invoke, basic):
    _, out = crop(invoke, basic, p1="10 10", p2="0 0")
    assert {"in1", "in2"} <= names(out)
    assert "out1" not in names(out)


@XFAIL_04("negative coordinates are parsed by click as options")
def test_S_CRP_4_negative_coordinates(invoke, basic):
    result, out = crop(invoke, basic, p1="-60 -5", p2="-40 10")
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert "out2" in remaining and "in1" not in remaining


@XFAIL_04("split(' ') breaks on repeated whitespace")
def test_S_CRP_4_extra_whitespace(invoke, basic):
    result, out = crop(invoke, basic, p1="0   0", p2=" 10  10 ")
    assert result.exit_code == 0
    assert "in1" in names(out)


@XFAIL_04("comma separators are not accepted")
def test_S_CRP_4_comma_separator(invoke, basic):
    result, out = crop(invoke, basic, p1="0,0", p2="10,10")
    assert result.exit_code == 0 and "in1" in names(out)


@XFAIL_04("invalid points should give a clean CLI usage error (exit code 2), not a traceback")
def test_S_CRP_4_invalid_points_clean_error(invoke, basic):
    result, _ = crop(invoke, basic, p1="abc", p2="10 10")
    assert result.exit_code == 2


def test_S_CRP_5_nothing_removed_and_everything_removed(invoke, basic):
    _, out = crop(invoke, basic, p1="0 0", p2="1000 1000")
    assert {"in1", "in2", "out1"} <= names(out)
    assert "out2" not in names(out)
    _, out = crop(invoke, basic, p1="5000 5000", p2="6000 6000")
    remaining = names(out)
    assert not {"in1", "in2", "out1", "out2"} & remaining
    assert ifcopenshell.open(str(out)).by_type("IfcBuildingStorey")


def test_S_REP_7_partial_overlap_is_kept(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="straddles", x=9.5, y=1)  # spans x 9.5..10.5
    b.add_element(name="just_outside", x=10.5, y=1)
    _, out = crop(invoke, b.write(tmp_path / "edge.ifc"))
    remaining = names(out)
    assert "straddles" in remaining and "just_outside" not in remaining


def test_S_CRP_1_map_conversion_offset(invoke, tmp_path, builder):
    b = builder()
    b.set_map_conversion(1000.0, 2000.0)
    b.add_element(name="in1", x=1, y=1)
    b.add_element(name="out1", x=100, y=100)
    _, out = crop(invoke, b.write(tmp_path / "geo.ifc"), "1000 2000", "1010 2010")
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


def test_S_CRP_3_ifc2x3_without_map_conversion(invoke, tmp_path, builder):
    b = builder(schema="IFC2X3")
    b.add_element(name="in1", x=1, y=1)
    b.add_element(name="out1", x=100, y=100)
    result, out = crop(invoke, b.write(tmp_path / "old.ifc"))
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


@XFAIL_04("model length units are ignored (mm model, metre crop points)")
def test_S_CRP_2_model_in_millimetres(invoke, tmp_path, builder):
    b = builder(unit="MILLIMETRE")
    b.add_element(name="in1", x=5000, y=5000, size=100)  # 5 m
    b.add_element(name="out1", x=100000, y=100000, size=100)  # 100 m
    _, out = crop(invoke, b.write(tmp_path / "mm.ifc"))
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


# ---- assemblies ---------------------------------------------------------------------------------

def test_S_ASM_4_parts_are_cut_individually(invoke, tmp_path, builder):
    b = builder()
    p_in = b.add_element(name="part_in", x=1, y=1, container=False)
    p_out = b.add_element(name="part_out", x=100, y=100, container=False)
    b.add_assembly([p_in, p_out], name="assembly")
    _, out = crop(invoke, b.write(tmp_path / "asm.ifc"))
    remaining = names(out)
    assert {"part_in", "assembly"} <= remaining
    assert "part_out" not in remaining


@XFAIL_04("an assembly with no remaining parts is left behind")
def test_S_ASM_4_empty_assembly_is_removed(invoke, tmp_path, builder):
    b = builder()
    parts = [b.add_element(name=f"far{i}", x=100 + i, y=100, container=False) for i in range(2)]
    b.add_assembly(parts, name="assembly")
    _, out = crop(invoke, b.write(tmp_path / "asm_far.ifc"))
    assert "assembly" not in names(out)


@XFAIL_04("nested assemblies left empty are not removed")
def test_S_ASM_4_nested_empty_assemblies_removed(invoke, tmp_path, builder):
    b = builder()
    deep = b.add_element(name="deep", x=100, y=100, container=False)
    inner = b.add_assembly([deep], name="inner", contain=False)
    b.add_assembly([inner], name="outer")
    _, out = crop(invoke, b.write(tmp_path / "nested.ifc"))
    assert not {"inner", "outer"} & names(out)


# ---- relations after removal -------------------------------------------------------------------

@XFAIL_04("ifc.remove leaves relations/attributes dangling")
def test_S_CRP_6_no_dangling_relations(invoke, tmp_path, builder):
    b = builder()
    far = b.add_element(name="far_wall", x=100, y=100, psets={"P": {"A": "1"}})
    b.add_opening(far, x=100, y=100)
    b.add_element(name="near_wall", x=1, y=1)
    part_far = b.add_element(name="far_part", x=200, y=200, container=False)
    part_near = b.add_element(name="near_part", x=2, y=2, container=False)
    b.add_assembly([part_far, part_near], name="asm")
    _, out = crop(invoke, b.write(tmp_path / "rels.ifc"))
    model = ifcopenshell.open(str(out))
    for rel in model.by_type("IfcRelContainedInSpatialStructure"):
        assert rel.RelatedElements
    for rel in model.by_type("IfcRelAggregates"):
        assert rel.RelatedObjects
    for rel in model.by_type("IfcRelDefinesByProperties"):
        assert rel.RelatedObjects
    for rel in model.by_type("IfcRelVoidsElement"):
        assert rel.RelatingBuildingElement and rel.RelatedOpeningElement
    assert not [p for p in model.by_type("IfcPropertySet") if not model.get_total_inverses(p)]


# ---- default output name -----------------------------------------------------------------------

def test_S_CRP_8_default_output_name(invoke, basic):
    result = invoke("crop", basic, *BOX)
    assert result.exit_code == 0
    assert Path(basic).with_name("basic_cropped.ifc").exists()


@XFAIL_04("replace('.ifc', ...) rewrites the directory name too")
def test_S_CRP_8_default_output_name_when_dir_contains_dot_ifc(invoke, tmp_path, builder):
    folder = tmp_path / "proj.ifc_v2"
    folder.mkdir()
    b = builder()
    b.add_element(name="in1", x=1, y=1)
    source = b.write(folder / "model.ifc")
    result = invoke("crop", source, *BOX)
    assert result.exit_code == 0, result.output
    assert (folder / "model_cropped.ifc").exists()
