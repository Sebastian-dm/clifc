import ifcopenshell

from clifc.services.propagate_service import PropagateService


def pset_names(obj, qtos=False):
    names = set()
    for rel in obj.IsDefinedBy or []:
        if rel.is_a("IfcRelDefinesByProperties"):
            d = rel.RelatingPropertyDefinition
            if d.is_a("IfcPropertySet") or qtos:
                names.add(d.Name)
    return names


def values(obj, name):
    for rel in obj.IsDefinedBy or []:
        d = rel.RelatingPropertyDefinition
        if d.Name == name:
            return {p.Name: p.NominalValue.wrappedValue for p in d.HasProperties}


def build(tmp_path, builder, psets=None):
    b = builder()
    a = b.add_element(name="a", container=False)
    c = b.add_element(name="c", container=False)
    psets = psets or {"KKU": {"Id": "A"}, "Lok": {"L": "1"}}
    b.add_assembly([a, c], psets=psets)
    path = b.write(tmp_path / "m.ifc")
    return b, path


def run(path, **kw):
    ifc = ifcopenshell.open(str(path))
    stats = PropagateService(**kw).propagate_file(ifc)
    return ifc, stats


def by_name(ifc, name):
    return next(e for e in ifc.by_type("IfcRoot") if e.Name == name)


def test_S_PPG_1_all_psets_propagated_shared(tmp_path, builder):
    _, path = build(tmp_path, builder)
    ifc, stats = run(path)
    asm = by_name(ifc, "Assembly")
    for n in ("a", "c"):
        assert pset_names(by_name(ifc, n)) == {"KKU", "Lok"}
    assert pset_names(asm) == {"KKU", "Lok"}
    assert stats.psets_assigned == 4
    assert len(ifc.by_type("IfcPropertySet")) == 2  # shared, not copied
    assert all(r.RelatedObjects for r in ifc.by_type("IfcRelDefinesByProperties"))


def test_S_PPG_2_pset_filter_and_unknown_name(tmp_path, builder):
    _, path = build(tmp_path, builder)
    ifc, stats = run(path, psets={"KKU", "Nope"})
    assert pset_names(by_name(ifc, "a")) == {"KKU"}
    assert stats.missing_psets == ["Nope"]


def test_S_PPG_3_conflict_skip_and_overwrite(tmp_path, builder):
    b = builder()
    a = b.add_element(name="a", container=False, psets={"KKU": {"Id": "own"}})
    b.add_assembly([a], psets={"KKU": {"Id": "asm"}})
    path = b.write(tmp_path / "m.ifc")

    ifc, stats = run(path)
    assert values(by_name(ifc, "a"), "KKU") == {"Id": "own"}
    assert stats.skipped_conflict == 1

    ifc, _ = run(path, on_conflict="overwrite")
    assert values(by_name(ifc, "a"), "KKU") == {"Id": "asm"}
    assert len(ifc.by_type("IfcPropertySet")) == 1


def test_S_PPG_4_nested_recursive_and_not(tmp_path, builder):
    b = builder()
    deep = b.add_element(name="deep", container=False)
    inner = b.add_assembly([deep], name="inner", contain=False)
    b.add_assembly([inner], name="outer", psets={"KKU": {"Id": "A"}})
    path = b.write(tmp_path / "m.ifc")

    ifc, _ = run(path)
    assert pset_names(by_name(ifc, "inner")) == {"KKU"}
    assert pset_names(by_name(ifc, "deep")) == {"KKU"}

    ifc, _ = run(path, recursive=False)
    assert pset_names(by_name(ifc, "inner")) == {"KKU"}
    assert pset_names(by_name(ifc, "deep")) == set()


def test_S_PPG_5_idempotent(tmp_path, builder):
    _, path = build(tmp_path, builder)
    ifc, _ = run(path)
    out = tmp_path / "once.ifc"
    ifc.write(str(out))
    _, stats = run(out)
    assert stats.psets_assigned == 0 and stats.parts_touched == 0


def test_S_PPG_6_quantities_opt_in(tmp_path, builder):
    b = builder()
    a = b.add_element(name="a", container=False)
    asm = b.add_assembly([a])
    b.add_qto(asm, "Qto_X", {"Length": 2.0})
    path = b.write(tmp_path / "m.ifc")

    ifc, _ = run(path)
    assert pset_names(by_name(ifc, "a"), qtos=True) == set()
    ifc, _ = run(path, include_quantities=True)
    assert pset_names(by_name(ifc, "a"), qtos=True) == {"Qto_X"}


def test_S_PPG_7_dry_run_changes_nothing(tmp_path, builder):
    _, path = build(tmp_path, builder)
    ifc, stats = run(path, dry_run=True)
    assert stats.psets_assigned == 4
    assert pset_names(by_name(ifc, "a")) == set()


def test_S_PPG_8_cli_default_output_dry_run_and_dir_error(tmp_path, builder, invoke):
    _, path = build(tmp_path, builder)
    assert invoke("propagate", path, "--dry-run").exit_code == 0
    assert not (tmp_path / "m_propagated.ifc").exists()

    result = invoke("propagate", path, "--pset", "KKU,Lok")
    assert result.exit_code == 0, result.output
    out = ifcopenshell.open(str(tmp_path / "m_propagated.ifc"))
    assert pset_names(by_name(out, "a")) == {"KKU", "Lok"}

    assert invoke("propagate", tmp_path, "-o", tmp_path / "x.ifc").exit_code == 2


def test_S_PPG_9_assembly_without_psets_or_parts_is_noop(tmp_path, builder):
    b = builder()
    b.add_assembly([b.add_element(name="a", container=False)])
    path = b.write(tmp_path / "m.ifc")
    _, stats = run(path)
    assert stats.psets_assigned == 0
