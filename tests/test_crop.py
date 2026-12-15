from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as element_util
import numpy as np
import pytest

BOX = ("--xmin=0", "--ymin=0", "--xmax=10", "--ymax=10")


def names(path):
    model = ifcopenshell.open(str(path))
    return {p.Name for p in model.by_type("IfcProduct")}


def run_crop(invoke, source, mode, *args, out=None):
    out = out or Path(source).with_name("cropped.ifc")
    result = invoke("crop", mode, source, *args, "-o", out)
    return result, out


def rect(invoke, source, *args):
    return run_crop(invoke, source, "rect", *(args or BOX))


def rotate(builder, element, degrees, x=0.0, y=0.0):
    angle = np.radians(degrees)
    matrix = np.eye(4)
    matrix[:2, :2] = [[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]]
    matrix[0][3], matrix[1][3] = x, y
    builder.run("geometry.edit_object_placement", product=element, matrix=matrix)


@pytest.fixture
def basic(tmp_path, builder):
    b = builder()
    for name, x, y in [("in1", 1, 1), ("in2", 5, 5), ("out1", 100, 100), ("out2", -50, 3)]:
        b.add_element(name=name, x=x, y=y)
    return b.write(tmp_path / "basic.ifc")


# ---- rect ---------------------------------------------------------------------------------------

def test_S_CRP_1_keeps_inside_removes_outside(invoke, basic):
    result, out = rect(invoke, basic)
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert {"in1", "in2"} <= remaining
    assert not {"out1", "out2"} & remaining
    assert "Elements deleted outside boundary: 2" in result.output


def test_S_CRP_9_output_is_valid_and_spatial_structure_kept(invoke, basic):
    _, out = rect(invoke, basic)
    model = ifcopenshell.open(str(out))
    assert model.by_type("IfcProject") and model.by_type("IfcSite") and model.by_type("IfcBuildingStorey")
    wall = next(w for w in model.by_type("IfcWall") if w.Name == "in1")
    assert element_util.get_container(wall).is_a("IfcBuildingStorey")


def test_S_CRP_4_negative_and_decimal_values(invoke, basic):
    result, out = rect(invoke, basic, "--xmin=-60", "--ymin", "-5", "--xmax=-40.5", "--ymax=10.25")
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert "out2" in remaining and "in1" not in remaining


def test_S_CRP_5_nothing_removed_and_everything_removed(invoke, basic):
    _, out = rect(invoke, basic, "--xmin=0", "--ymin=0", "--xmax=1000", "--ymax=1000")
    assert {"in1", "in2", "out1"} <= names(out)
    assert "out2" not in names(out)
    _, out = rect(invoke, basic, "--xmin=5000", "--ymin=5000", "--xmax=6000", "--ymax=6000")
    assert not {"in1", "in2", "out1", "out2"} & names(out)
    assert ifcopenshell.open(str(out)).by_type("IfcBuildingStorey")


def test_S_REP_7_partial_overlap_is_kept(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="straddles", x=9.5, y=1)  # spans x 9.5..10.5
    b.add_element(name="just_outside", x=10.5, y=1)
    _, out = rect(invoke, b.write(tmp_path / "edge.ifc"))
    remaining = names(out)
    assert "straddles" in remaining and "just_outside" not in remaining


def test_S_CRP_1_map_conversion_offset(invoke, tmp_path, builder):
    b = builder()
    b.set_map_conversion(1000.0, 2000.0)
    b.add_element(name="in1", x=1, y=1)
    b.add_element(name="out1", x=100, y=100)
    _, out = rect(
        invoke, b.write(tmp_path / "geo.ifc"), "--xmin=1000", "--ymin=2000", "--xmax=1010", "--ymax=2010"
    )
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


def test_S_CRP_3_ifc2x3_without_map_conversion(invoke, tmp_path, builder):
    b = builder(schema="IFC2X3")
    b.add_element(name="in1", x=1, y=1)
    b.add_element(name="out1", x=100, y=100)
    result, out = rect(invoke, b.write(tmp_path / "old.ifc"))
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


@pytest.mark.parametrize("geometry", [True, False])
def test_S_CRP_2_model_in_millimetres(invoke, tmp_path, builder, geometry):
    b = builder(unit="MILLIMETRE")
    b.add_element(name="in1", x=5, y=5, geometry=geometry)  # 5 m
    b.add_element(name="out1", x=100, y=100, geometry=geometry)  # 100 m
    _, out = rect(invoke, b.write(tmp_path / "mm.ifc"))
    remaining = names(out)
    assert "in1" in remaining and "out1" not in remaining


def test_S_CRP_10_min_greater_than_max_is_a_usage_error(invoke, basic):
    result, _ = rect(invoke, basic, "--xmin=20", "--ymin=0", "--xmax=5", "--ymax=10")
    assert result.exit_code == 2
    assert "--xmin (20) must not exceed --xmax (5)" in result.output
    result, _ = rect(invoke, basic, "--xmin=0", "--ymin=9", "--xmax=5", "--ymax=1")
    assert result.exit_code == 2 and "--ymin (9) must not exceed --ymax (1)" in result.output


def test_S_CRP_10_rect_requires_all_four_bounds(invoke, basic):
    result, _ = rect(invoke, basic, "--xmin=0", "--ymin=0", "--xmax=5")
    assert result.exit_code == 2


# ---- bounds -------------------------------------------------------------------------------------

@pytest.fixture
def grid(tmp_path, builder):
    b = builder()
    for name, x, y in [("sw", -5, -5), ("se", 5, -5), ("nw", -5, 5), ("ne", 5, 5), ("on_plane", 0, 0)]:
        b.add_element(name=name, x=x, y=y)
    return b.write(tmp_path / "grid.ifc")


def test_S_CRP_10_bounds_single_plane(invoke, grid):
    result, out = run_crop(invoke, grid, "bounds", "--ymin", "0")
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert {"nw", "ne", "on_plane"} <= remaining  # exactly on the plane is kept
    assert not {"sw", "se"} & remaining


def test_S_CRP_10_bounds_max_only_and_strip(invoke, grid):
    _, out = run_crop(invoke, grid, "bounds", "--xmax=-1")
    assert names(out) >= {"sw", "nw"} and not {"se", "ne"} & names(out)
    _, out = run_crop(invoke, grid, "bounds", "--xmin=-1", "--xmax=1")
    assert "on_plane" in names(out) and not {"sw", "se", "nw", "ne"} & names(out)


def test_S_CRP_10_bounds_with_all_four_equals_rect(invoke, basic):
    _, a = run_crop(invoke, basic, "bounds", *BOX, out=Path(basic).with_name("a.ifc"))
    _, b = rect(invoke, basic)
    assert names(a) == names(b)


def test_S_CRP_10_bounds_without_any_bound_is_a_usage_error(invoke, grid):
    result, _ = run_crop(invoke, grid, "bounds")
    assert result.exit_code == 2 and "Nothing to crop" in result.output


def test_S_CRP_10_bounds_min_greater_than_max_and_equal_allowed(invoke, grid):
    result, _ = run_crop(invoke, grid, "bounds", "--ymin=5", "--ymax=-5")
    assert result.exit_code == 2
    result, _ = run_crop(invoke, grid, "bounds", "--xmin=5", "--xmax=5")
    assert result.exit_code == 0


def test_S_CRP_10_bounds_include_inside_vs_touching(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="straddles", x=-0.5, y=0)  # spans x -0.5..0.5
    b.add_element(name="above", x=3, y=0)
    path = b.write(tmp_path / "plane.ifc")
    _, out = run_crop(invoke, path, "bounds", "--xmin=0")
    assert {"straddles", "above"} <= names(out)
    _, out = run_crop(invoke, path, "bounds", "--xmin=0", "--include", "inside")
    assert "above" in names(out) and "straddles" not in names(out)


def test_S_CRP_10_bounds_in_millimetre_model_with_map_conversion(invoke, tmp_path, builder):
    b = builder(unit="MILLIMETRE")
    b.set_map_conversion(1000.0, 2000.0)
    b.add_element(name="low", x=1, y=1)
    b.add_element(name="high", x=1, y=50)
    _, out = run_crop(invoke, b.write(tmp_path / "x.ifc"), "bounds", "--ymin=2010")
    assert "high" in names(out) and "low" not in names(out)


# ---- radius -------------------------------------------------------------------------------------

@pytest.fixture
def ring(tmp_path, builder):
    b = builder()
    b.add_element(name="near", x=3, y=0)
    b.add_element(name="far", x=10, y=0)
    b.add_element(name="straddles", x=4.5, y=0)  # spans x 4.5..5.5
    b.add_element(name="nogeo_near", x=1, y=1, geometry=False)
    b.add_element(name="nogeo_far", x=50, y=50, geometry=False)
    return b.write(tmp_path / "ring.ifc")


def test_S_CRP_11_radius_basic_and_include(invoke, ring):
    args = ("--x=0", "--y=0", "--radius=5")
    _, out = run_crop(invoke, ring, "radius", *args)
    remaining = names(out)
    assert {"near", "straddles", "nogeo_near"} <= remaining
    assert not {"far", "nogeo_far"} & remaining
    _, out = run_crop(invoke, ring, "radius", *args, "--include", "inside")
    remaining = names(out)
    assert "near" in remaining and "nogeo_near" in remaining
    assert not {"straddles", "far", "nogeo_far"} & remaining


@pytest.mark.parametrize("value", ["0", "-3"])
def test_S_CRP_11_radius_must_be_positive(invoke, ring, value):
    result, _ = run_crop(invoke, ring, "radius", "--x=0", "--y=0", f"--radius={value}")
    assert result.exit_code == 2 and "greater than 0" in result.output


def test_S_CRP_11_radius_requires_all_options(invoke, ring):
    result, _ = run_crop(invoke, ring, "radius", "--x=0", "--y=0")
    assert result.exit_code == 2


def test_S_CRP_11_radius_millimetre_model_and_map_conversion(invoke, tmp_path, builder):
    b = builder(unit="MILLIMETRE")
    b.set_map_conversion(1000.0, 2000.0)
    b.add_element(name="near", x=1, y=1)
    b.add_element(name="far", x=40, y=40)
    _, out = run_crop(invoke, b.write(tmp_path / "r.ifc"), "radius", "--x=1001", "--y=2001", "--radius=3")
    assert "near" in names(out) and "far" not in names(out)


def test_S_CRP_11_radius_assembly_parts_cut_individually(invoke, tmp_path, builder):
    b = builder()
    p_in = b.add_element(name="part_in", x=1, y=0, container=False)
    p_out = b.add_element(name="part_out", x=50, y=0, container=False)
    b.add_assembly([p_in, p_out], name="assembly")
    _, out = run_crop(invoke, b.write(tmp_path / "asm.ifc"), "radius", "--x=0", "--y=0", "--radius=5")
    remaining = names(out)
    assert {"part_in", "assembly"} <= remaining and "part_out" not in remaining


# ---- polygon ------------------------------------------------------------------------------------

@pytest.fixture
def l_shape(tmp_path, builder):
    b = builder()
    for name, x, y in [("arm_low", 15, 5), ("arm_high", 5, 5), ("tower", 15, 15), ("notch", 2, 15), ("far", 100, 100)]:
        b.add_element(name=name, x=x, y=y)
    return b.write(tmp_path / "l.ifc")


L_POINTS = ["0,0", "20,0", "20,20", "10,20", "10,10", "0,10"]  # notch at x 0..10, y 10..20


def point_args(points):
    return [arg for p in points for arg in ("--point", p)]


def test_S_CRP_12_polygon_concave(invoke, l_shape):
    result, out = run_crop(invoke, l_shape, "polygon", *point_args(L_POINTS))
    assert result.exit_code == 0, result.output
    remaining = names(out)
    assert {"arm_low", "arm_high", "tower"} <= remaining
    assert not {"notch", "far"} & remaining


def test_S_CRP_12_polygon_winding_does_not_matter(invoke, l_shape):
    _, a = run_crop(invoke, l_shape, "polygon", *point_args(L_POINTS), out=Path(l_shape).with_name("a.ifc"))
    _, b = run_crop(invoke, l_shape, "polygon", *point_args(L_POINTS[::-1]), out=Path(l_shape).with_name("b.ifc"))
    assert names(a) == names(b)


def test_S_CRP_12_polygon_triangle_include_and_boundary(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="inside", x=2, y=1, size=1)
    b.add_element(name="straddles", x=9.7, y=0.1, size=1)
    b.add_element(name="on_corner", x=0, y=0, geometry=False)
    path = b.write(tmp_path / "t.ifc")
    triangle = point_args(["0,0", "10,0", "0,10"])
    _, out = run_crop(invoke, path, "polygon", *triangle)
    assert {"inside", "straddles", "on_corner"} <= names(out)
    _, out = run_crop(invoke, path, "polygon", *triangle, "--include", "inside")
    assert {"inside", "on_corner"} <= names(out) and "straddles" not in names(out)


def test_S_CRP_12_polygon_points_file(invoke, l_shape, tmp_path):
    points = tmp_path / "pts.txt"
    points.write_text("# L shape\n" + "\n".join(L_POINTS[:3]) + "\n\n" + "\n".join(L_POINTS[3:]) + "\n")
    result, out = run_crop(invoke, l_shape, "polygon", "--points-file", points)
    assert result.exit_code == 0, result.output
    assert "tower" in names(out) and "notch" not in names(out)


@pytest.mark.parametrize(
    ("points", "message"),
    [
        (["0,0", "1,1"], "at least 3"),
        (["0,0", "1,1", "2,2"], "no area"),
        (["0,0", "10,10", "10,0", "0,10"], "invalid"),
        (["0,0", "abc", "1,1"], "Invalid --point"),
    ],
)
def test_S_CRP_12_invalid_polygons_are_usage_errors(invoke, l_shape, points, message):
    result, _ = run_crop(invoke, l_shape, "polygon", *point_args(points))
    assert result.exit_code == 2 and message in result.output


def test_S_CRP_12_polygon_needs_points_and_not_both_sources(invoke, l_shape, tmp_path):
    result, _ = run_crop(invoke, l_shape, "polygon")
    assert result.exit_code == 2
    points = tmp_path / "p.txt"
    points.write_text("0,0\n1,0\n0,1\n")
    result, _ = run_crop(invoke, l_shape, "polygon", "--points-file", points, "--point", "0,0")
    assert result.exit_code == 2 and "not both" in result.output


def test_S_CRP_12_polygon_negative_coordinates_and_map_conversion(invoke, tmp_path, builder):
    b = builder()
    b.set_map_conversion(-1000.0, -2000.0)
    b.add_element(name="in1", x=1, y=1)
    b.add_element(name="out1", x=50, y=50)
    result, out = run_crop(
        invoke, b.write(tmp_path / "neg.ifc"), "polygon",
        *point_args(["-1000,-2000", "-990,-2000", "-990,-1990", "-1000,-1990"]),
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "in1" in names(out) and "out1" not in names(out)


# ---- footprint ----------------------------------------------------------------------------------

def test_S_CRP_13_diagonal_wall_bounds_vs_vertex(invoke, tmp_path, builder):
    b = builder()
    wall = b.add_element(name="diagonal", size=10)
    rotate(b, wall, 45)  # runs from (0,0) to about (7.07, 7.07)
    path = b.write(tmp_path / "diag.ifc")
    low_right = ("--xmin=5", "--ymin=0", "--xmax=10", "--ymax=2")  # its bounding box touches, the wall does not
    _, out = run_crop(invoke, path, "rect", *low_right)
    assert "diagonal" in names(out)
    _, out = run_crop(invoke, path, "rect", *low_right, "--footprint", "vertex")
    assert "diagonal" not in names(out)


def test_S_CRP_13_vertex_inside_requires_all_vertices(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="inside", x=1, y=1)
    b.add_element(name="straddles", x=9.5, y=1)
    path = b.write(tmp_path / "v.ifc")
    _, out = rect(invoke, path, *BOX, "--footprint", "vertex", "--include", "inside")
    assert "inside" in names(out) and "straddles" not in names(out)
    _, out = rect(invoke, path, *BOX, "--footprint", "vertex")
    assert {"inside", "straddles"} <= names(out)


def test_S_CRP_13_vertex_misses_element_spanning_the_region(invoke, tmp_path, builder):
    b = builder()
    b.add_element(name="long_wall", size=10)  # x 0..10, no vertex inside the strip 4..6
    path = b.write(tmp_path / "long.ifc")
    strip = ("--xmin=4", "--xmax=6")
    _, out = run_crop(invoke, path, "bounds", *strip)
    assert "long_wall" in names(out)
    _, out = run_crop(invoke, path, "bounds", *strip, "--footprint", "vertex")
    assert "long_wall" not in names(out)


def test_S_CRP_13_radius_diagonal_wall_bounds_vs_vertex(invoke, tmp_path, builder):
    b = builder()
    wall = b.add_element(name="diagonal", size=10)
    rotate(b, wall, 45)
    path = b.write(tmp_path / "diag_r.ifc")
    args = ("--x=7", "--y=0", "--radius=2")
    _, out = run_crop(invoke, path, "radius", *args)
    assert "diagonal" in names(out)
    _, out = run_crop(invoke, path, "radius", *args, "--footprint", "vertex")
    assert "diagonal" not in names(out)


# ---- assemblies ---------------------------------------------------------------------------------

def test_S_ASM_4_parts_are_cut_individually(invoke, tmp_path, builder):
    b = builder()
    p_in = b.add_element(name="part_in", x=1, y=1, container=False)
    p_out = b.add_element(name="part_out", x=100, y=100, container=False)
    b.add_assembly([p_in, p_out], name="assembly")
    _, out = rect(invoke, b.write(tmp_path / "asm.ifc"))
    remaining = names(out)
    assert {"part_in", "assembly"} <= remaining
    assert "part_out" not in remaining


def test_S_ASM_4_empty_assembly_is_removed(invoke, tmp_path, builder):
    b = builder()
    parts = [b.add_element(name=f"far{i}", x=100 + i, y=100, container=False) for i in range(2)]
    b.add_assembly(parts, name="assembly")
    result, out = rect(invoke, b.write(tmp_path / "asm_far.ifc"))
    assert "assembly" not in names(out)
    assert "Empty assemblies deleted: 1" in result.output


def test_S_ASM_4_nested_empty_assemblies_removed(invoke, tmp_path, builder):
    b = builder()
    deep = b.add_element(name="deep", x=100, y=100, container=False)
    inner = b.add_assembly([deep], name="inner", contain=False)
    b.add_assembly([inner], name="outer")
    _, out = rect(invoke, b.write(tmp_path / "nested.ifc"))
    assert not {"inner", "outer"} & names(out)


# ---- relations after removal -------------------------------------------------------------------

def test_S_CRP_6_no_dangling_relations(invoke, tmp_path, builder):
    b = builder()
    far = b.add_element(name="far_wall", x=100, y=100, psets={"P": {"A": "1"}})
    b.add_opening(far, x=100, y=100)
    b.add_element(name="near_wall", x=1, y=1)
    part_far = b.add_element(name="far_part", x=200, y=200, container=False)
    part_near = b.add_element(name="near_part", x=2, y=2, container=False)
    b.add_assembly([part_far, part_near], name="asm")
    _, out = rect(invoke, b.write(tmp_path / "rels.ifc"))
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
    result = invoke("crop", "rect", basic, *BOX)
    assert result.exit_code == 0
    assert Path(basic).with_name("basic_cropped.ifc").exists()


def test_S_CRP_8_default_output_name_when_dir_contains_dot_ifc(invoke, tmp_path, builder):
    folder = tmp_path / "proj.ifc_v2"
    folder.mkdir()
    b = builder()
    b.add_element(name="in1", x=1, y=1)
    source = b.write(folder / "model.ifc")
    result = invoke("crop", "rect", source, *BOX)
    assert result.exit_code == 0, result.output
    assert (folder / "model_cropped.ifc").exists()


# ---- legacy positional form ---------------------------------------------------------------------

def legacy(invoke, source, p1, p2, *extra):
    out = Path(source).with_name("legacy.ifc")
    return invoke("crop", source, p1, p2, "-o", out, *extra), out


def test_S_CRP_14_legacy_form_works_and_warns(invoke, basic):
    result, out = legacy(invoke, basic, "0 0", "10 10")
    assert result.exit_code == 0, result.output
    assert "Deprecated" in result.output
    _, expected = rect(invoke, basic)
    assert names(out) == names(expected)


def test_S_CRP_14_legacy_reversed_negative_whitespace_and_commas(invoke, basic):
    _, out = legacy(invoke, basic, "10 10", "0 0")
    assert "in1" in names(out)
    result, out = legacy(invoke, basic, "-60 -5", "-40 10")
    assert result.exit_code == 0, result.output
    assert "out2" in names(out) and "in1" not in names(out)
    _, out = legacy(invoke, basic, "0   0", " 10  10 ")
    assert "in1" in names(out)
    _, out = legacy(invoke, basic, "0,0", "10;10")
    assert "in1" in names(out)


def test_S_CRP_14_legacy_invalid_points_clean_error(invoke, basic):
    result, _ = legacy(invoke, basic, "abc", "10 10")
    assert result.exit_code == 2
    assert "Traceback" not in result.output


def test_S_CRP_14_legacy_accepts_new_options(invoke, basic):
    result, out = legacy(invoke, basic, "0 0", "10 10", "--include", "inside", "-v")
    assert result.exit_code == 0, result.output
    assert {"in1", "in2"} <= names(out)


def test_S_CRP_14_unknown_subcommand_is_a_usage_error(invoke, basic):
    result = invoke("crop", "circle", basic)
    assert result.exit_code == 2
