import shutil

import ifcopenshell
import ifcopenshell.util.element as element_util
import pytest

XFAIL_05 = lambda why: pytest.mark.xfail(strict=True, reason=f"spec 05: {why}")


def discipline(builder, tmp_path, name, wall_name, x=1.0, **kwargs):
    b = builder(**kwargs)
    wall_type = b.add_type(name=f"{wall_name}_type", psets={"KKU": {"TypeCode": "T"}})
    b.add_element(
        name=wall_name, x=x, y=1, psets={"KKU": {"Identifikation": "A01"}}, type_element=wall_type
    )
    part = b.add_element(name=f"{wall_name}_part", x=x + 2, y=1, container=False)
    b.add_assembly([part], name=f"{wall_name}_assembly")
    return b.write(tmp_path / f"{name}.ifc")


@pytest.fixture
def pair(tmp_path, builder):
    return (
        discipline(builder, tmp_path, "arch", "arch_wall"),
        discipline(builder, tmp_path, "struct", "struct_wall", x=3.0),
    )


def merged(invoke, tmp_path, a, b, *extra):
    out = tmp_path / "out" / "merged.ifc"
    result = invoke("merge", a, b, "-o", out, *extra)
    return result, out


def wall(model, name):
    return next(w for w in model.by_type("IfcWall") if w.Name == name)


def test_merge_success_and_creates_output_folder(invoke, tmp_path, pair):
    result, out = merged(invoke, tmp_path, *pair)
    assert result.exit_code == 0, result.output
    model = ifcopenshell.open(str(out))
    assert {w.Name for w in model.by_type("IfcWall")} >= {"arch_wall", "struct_wall"}


def test_merge_requires_two_files(invoke, tmp_path, pair):
    result = invoke("merge", pair[0], "-o", tmp_path / "x.ifc")
    assert result.exit_code == 1


def test_merge_accepts_directory(invoke, tmp_path, pair):
    result = invoke("merge", tmp_path, "-o", tmp_path / "sub" / "m.ifc")
    assert result.exit_code == 0, result.output


def test_S_MRG_3_different_units_rejected(invoke, tmp_path, builder):
    a = discipline(builder, tmp_path, "m", "w_m")
    b = discipline(builder, tmp_path, "mm", "w_mm", unit="MILLIMETRE")
    result, out = merged(invoke, tmp_path, a, b)
    assert result.exit_code == 2
    assert "length units" in result.output
    assert not out.exists()


def test_S_MRG_5_files_too_far_apart_rejected(invoke, tmp_path, builder):
    a = discipline(builder, tmp_path, "near", "w1")
    b = discipline(builder, tmp_path, "far", "w2", x=5000.0)
    result, _ = merged(invoke, tmp_path, a, b)
    assert result.exit_code == 2
    assert "too far apart" in result.output


def test_S_MRG_6_no_placed_objects_rejected(invoke, tmp_path, builder, pair):
    b = builder()
    b.add_element(name="unplaced", placement=False, geometry=False)
    empty = b.write(tmp_path / "unplaced.ifc")
    result, _ = merged(invoke, tmp_path, pair[0], empty)
    assert result.exit_code == 2


# ---- structure preserved ---------------------------------------------------------------------

@XFAIL_05("only IfcObject instances are copied; the second IfcProject/site are not reconciled")
def test_S_MRG_1_single_project_and_spatial_tree(invoke, tmp_path, pair):
    _, out = merged(invoke, tmp_path, *pair)
    model = ifcopenshell.open(str(out))
    assert len(model.by_type("IfcProject")) == 1
    assert len(model.by_type("IfcSite")) == 1


@XFAIL_05("property sets are inverse relationships and are not copied")
def test_S_MRG_7_property_sets_survive(invoke, tmp_path, pair):
    _, out = merged(invoke, tmp_path, *pair)
    model = ifcopenshell.open(str(out))
    for name in ("arch_wall", "struct_wall"):
        assert element_util.get_psets(wall(model, name))["KKU"]["Identifikation"] == "A01"


@XFAIL_05("types are linked through inverse relationships")
def test_S_MRG_7_types_survive(invoke, tmp_path, pair):
    _, out = merged(invoke, tmp_path, *pair)
    model = ifcopenshell.open(str(out))
    assert element_util.get_type(wall(model, "struct_wall")).Name == "struct_wall_type"


@XFAIL_05("spatial containment relations are not copied")
def test_S_MRG_8_containment_survives(invoke, tmp_path, pair):
    _, out = merged(invoke, tmp_path, *pair)
    model = ifcopenshell.open(str(out))
    assert element_util.get_container(wall(model, "struct_wall")) is not None


@XFAIL_05("aggregation relations are not copied")
def test_S_MRG_8_assemblies_survive(invoke, tmp_path, pair):
    _, out = merged(invoke, tmp_path, *pair)
    model = ifcopenshell.open(str(out))
    part = next(w for w in model.by_type("IfcWall") if w.Name == "struct_wall_part")
    assert element_util.get_aggregate(part).Name == "struct_wall_assembly"


# ---- duplicates, schemas, overwriting -----------------------------------------------------------

@XFAIL_05("duplicate GlobalIds are not detected")
def test_S_MRG_2_duplicate_guids_fail_with_hint(invoke, tmp_path, pair):
    copy = tmp_path / "copy_of_arch.ifc"
    shutil.copy(pair[0], copy)
    result, _ = merged(invoke, tmp_path, pair[0], copy)
    assert result.exit_code == 2
    assert "--dedupe-guid" in result.output


@XFAIL_05("--dedupe-guid does not exist yet")
def test_S_MRG_2_dedupe_guid_skips_existing_elements(invoke, tmp_path, builder, pair):
    shutil.copy(pair[0], tmp_path / "copy_of_arch.ifc")
    result, out = merged(invoke, tmp_path, pair[0], tmp_path / "copy_of_arch.ifc", "--dedupe-guid")
    assert result.exit_code == 0, result.output
    model = ifcopenshell.open(str(out))
    assert [w.Name for w in model.by_type("IfcWall")].count("arch_wall") == 1


@XFAIL_05("different IFC schemas are not rejected")
def test_S_MRG_4_different_schemas_rejected(invoke, tmp_path, builder, pair):
    old = discipline(builder, tmp_path, "old", "old_wall", schema="IFC2X3")
    result, _ = merged(invoke, tmp_path, pair[0], old)
    assert result.exit_code == 2
    assert "schema" in result.output.lower()


@XFAIL_05("output may overwrite one of the inputs")
def test_S_MRG_10_output_equal_to_input_refused(invoke, tmp_path, pair):
    result = invoke("merge", pair[0], pair[1], "-o", pair[0])
    assert result.exit_code != 0
