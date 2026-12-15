import csv
from pathlib import Path

import pytest
from conftest import rule


def run_propcheck(invoke, tmp_path, ifcs, rules_path, *extra, out_name="out"):
    ifcs = [ifcs] if not isinstance(ifcs, (list, tuple)) else list(ifcs)
    outdir = tmp_path / out_name
    outdir.mkdir(exist_ok=True)
    result = invoke("propcheck", *ifcs, "-r", rules_path, "-o", outdir, "-c", "-a", *extra)
    stem = Path(ifcs[0]).stem if len(ifcs) == 1 else "propcheck_report"
    csv_path = outdir / f"{stem}.csv"
    rows = []
    if csv_path.exists():
        with open(csv_path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    return result, rows, outdir


def severity(rows, name, rule_id="R1"):
    matches = [r for r in rows if r["name"] == name and r["rule"] == rule_id]
    assert matches, f"no row for {name!r}/{rule_id}; rows={[r['name'] for r in rows]}"
    assert len(matches) == 1, f"{name!r} reported {len(matches)} times"
    return matches[0]["severity"]


PATTERN = {"pattern": "^[A-Z][0-9]{2}$"}


# ---- S-PRP-1/2/3, S-REP-1: property resolution -------------------------------------------------

def test_S_PRP_1_occurrence_property(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert severity(rows, "wall_ok") == "pass"
    assert severity(rows, "wall_bad") == "fail"
    assert severity(rows, "wall_missing") == "fail"


def test_S_PRP_2_type_property_is_found(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert severity(rows, "wall_typed") == "pass"


def test_S_PRP_3_occurrence_wins_over_type(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(allowedValues=["A02"])])
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "wall_override") == "pass"


def test_S_REP_1_element_without_representation_is_checked(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    row = next(r for r in rows if r["name"] == "wall_nogeo")
    assert row["severity"] == "pass"
    assert row["layer"] == ""


def test_S_REP_6_layers_on_representation_and_on_items(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert next(r for r in rows if r["name"] == "wall_ok")["layer"] == "LAYER_REP"
    assert next(r for r in rows if r["name"] == "wall_bad")["layer"] == "LAYER_ITEMS"


def test_S_PRP_8_danish_names_and_values_round_trip(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(prop="kku.BEMÆRKNING", allowedValues=["Ændring på åben væg"])])
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "Væg æøå") == "pass"


def test_S_PRP_8_case_sensitive_default_override(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(prop="kku.identifikation", **PATTERN)], defaults={"case_sensitive": True})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "wall_ok") == "fail"


def test_S_PRP_10_attribute_paths(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(prop="#attr:Name", allowedValues=["wall_ok"])])
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "wall_ok") == "pass"
    assert severity(rows, "wall_bad") == "fail"
    rules = write_rules([rule(prop="#attr:Description", required=True)], name="rules2.yaml")
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules, out_name="out2")
    assert severity(rows, "wall_ok") == "fail"


def test_S_PRP_11_pattern_is_fullmatch(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(pattern="A")]))
    assert severity(rows, "wall_ok") == "fail"


def test_S_PRP_11_invalid_regex_fails_not_crashes(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    result, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(pattern="(")]))
    assert result.exit_code == 1
    assert severity(rows, "wall_ok") == "fail"


@pytest.mark.parametrize(
    "policy,expected_missing",
    [("fail", "fail"), ("warn", "warn"), ("skip", "pass")],
)
def test_S_PRP_12_missing_property_policy(invoke, tmp_path, messy_model, write_rules, policy, expected_missing):
    path, _ = messy_model
    rules = write_rules([rule(**PATTERN)], defaults={"when_missing_property": policy})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "wall_missing") == expected_missing


# ---- S-ASM: parents / assemblies ---------------------------------------------------------------

def test_S_ASM_1_parent_not_inherited_by_default(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(**PATTERN)]))
    assert severity(rows, "part_a") == "fail"


def test_S_ASM_1_part_inherits_from_parent_when_enabled(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(**PATTERN)], defaults={"inherit": ["type", "parent"]})
    result, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert result.exit_code in (0, 1)
    assert severity(rows, "part_a") == "pass"
    assert severity(rows, "part_b") == "pass"


def test_S_ASM_1_per_check_inherit_override(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    check = rule(**PATTERN)
    check["checks"][0]["inherit"] = ["parent"]
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([check]))
    assert severity(rows, "part_a") == "pass"


def test_S_ASM_3_multi_level_parent_chain(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(allowedValues=["C01"])], defaults={"inherit": ["parent"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "deep_part") == "pass"


def test_S_ASM_3_nearest_parent_wins(invoke, tmp_path, builder, write_rules):
    b = builder()
    part = b.add_element(name="p", container=False)
    inner = b.add_assembly([part], name="inner", contain=False, psets={"KKU": {"Identifikation": "B09"}})
    b.add_assembly([inner], name="outer", psets={"KKU": {"Identifikation": "C01"}})
    path = b.write(tmp_path / "nearest.ifc")
    rules = write_rules([rule(allowedValues=["B09"])], defaults={"inherit": ["parent"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "p") == "pass"


def test_S_ASM_2_rule_on_assembly_itself(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(targets=("IfcElementAssembly",), allowedValues=["B01", "C01"])])
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "assembly") == "pass"
    assert severity(rows, "outer_assembly") == "pass"
    assert severity(rows, "inner_assembly") == "fail"


# ---- S-RUL: rules engine ----------------------------------------------------------------------

def test_S_RUL_1_overlapping_targets_not_double_counted(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    _, rows, _ = run_propcheck(
        invoke, tmp_path, path, write_rules([rule(targets=("IfcElement", "IfcWall"), **PATTERN)])
    )
    severity(rows, "wall_ok")  # asserts exactly one row


def test_S_REP_5_ignored_entities_exact_match(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(targets=("IfcElement",), **PATTERN)], defaults={"ignoredEntities": ["IfcOpeningElement"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert not [r for r in rows if r["entity"] == "IfcOpeningElement"]
    assert [r for r in rows if r["entity"] == "IfcWall"]


def test_S_RUL_2_ignored_entities_cover_subtypes(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(targets=("IfcElement",), **PATTERN)], defaults={"ignoredEntities": ["IfcBuildingElement"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert not [r for r in rows if r["entity"] == "IfcWall"]


def test_S_RUL_3_unknown_entity_is_reported(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    result, _, _ = run_propcheck(invoke, tmp_path, path, write_rules([rule(targets=("IfcDoesNotExist",))]))
    assert "IfcDoesNotExist" in result.output


def test_S_RUL_4_target_entity_properties_filter(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    r = rule(**PATTERN)
    r["targetEntityProperties"] = [{"KKU.Lokation": ["L10"]}]
    _, rows, _ = run_propcheck(invoke, tmp_path, path, write_rules([r]))
    names = {row["name"] for row in rows}
    assert "wall_ok" in names and "wall_bad" in names
    assert "wall_missing" not in names  # no Lokation -> filtered out


def test_S_RUL_5_zero_matching_elements(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    result, rows, outdir = run_propcheck(invoke, tmp_path, path, write_rules([rule(targets=("IfcDoor",))]))
    assert result.exit_code == 0
    assert rows == []
    assert (outdir / "messy.html").exists()


def test_S_RUL_6_invalid_rules_exit_code(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    bad = write_rules([{"id": "R1"}])
    result, _, _ = run_propcheck(invoke, tmp_path, path, bad)
    assert result.exit_code == 3


def test_S_RUL_6_service_raises_instead_of_exiting(tmp_path, write_rules):
    from importlib.resources import files

    from clifc.services.propcheck_service import PropCheckService, RulesValidationError

    bad = write_rules([{"id": "R1"}])
    with pytest.raises(RulesValidationError):
        PropCheckService(
            [], rulesPath=str(bad),
            schemaPath=files("clifc.schemas").joinpath("propcheck.schema.json"),
            templatePath=files("clifc.templates").joinpath("propcheck.html.j2"),
        )


def test_S_RUL_7_same_filename_in_two_folders(invoke, tmp_path, builder, write_rules):
    paths = []
    for folder in ("a", "b"):
        b = builder()
        b.add_element(name="w", psets={"KKU": {"Identifikation": "bad"}})
        (tmp_path / folder).mkdir()
        paths.append(b.write(tmp_path / folder / "model.ifc"))
    _, rows, _ = run_propcheck(invoke, tmp_path, paths, write_rules([rule(**PATTERN)]))
    assert len({r["file"] for r in rows}) == 2


def test_S_RUL_8_corrupt_file_does_not_stop_valid_ones(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    corrupt = tmp_path / "corrupt.ifc"
    corrupt.write_text("ISO-10303-21;\nthis is not valid", encoding="utf-8")
    _, rows, _ = run_propcheck(invoke, tmp_path, [path, corrupt], write_rules([rule(**PATTERN)]))
    assert severity(rows, "wall_ok") == "pass"


def test_S_RUL_9_exit_codes(invoke, tmp_path, builder, write_rules):
    b = builder()
    b.add_element(name="good", psets={"KKU": {"Identifikation": "A01"}})
    good = b.write(tmp_path / "good.ifc")
    b = builder()
    b.add_element(name="none")
    missing = b.write(tmp_path / "missing.ifc")
    pass_rule = write_rules([rule(**PATTERN)])
    assert run_propcheck(invoke, tmp_path, good, pass_rule)[0].exit_code == 0
    assert run_propcheck(invoke, tmp_path, missing, pass_rule)[0].exit_code == 1
    warn_rules = write_rules([rule(**PATTERN)], defaults={"when_missing_property": "warn"}, name="w.yaml")
    assert run_propcheck(invoke, tmp_path, missing, warn_rules)[0].exit_code == 0


def test_S_RUL_10_custom_template_and_schema(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    template = tmp_path / "custom.html.j2"
    template.write_text("CUSTOM-TEMPLATE {{ summary.objects_checked }}", encoding="utf-8")
    _, _, outdir = run_propcheck(
        invoke, tmp_path, path, write_rules([rule(**PATTERN)]), "-t", template
    )
    assert (outdir / "messy.html").read_text(encoding="utf-8").startswith("CUSTOM-TEMPLATE")

    permissive = tmp_path / "permissive.json"
    permissive.write_text("{}", encoding="utf-8")
    bad_rules = write_rules([{"id": "R1"}], name="bad.yaml")
    result, _, _ = run_propcheck(invoke, tmp_path, path, bad_rules, "-s", permissive, out_name="out2")
    assert result.exit_code != 3  # schema override is honoured


# ---- unit-level checks ------------------------------------------------------------------------

@pytest.fixture
def service(tmp_path, write_rules):
    from importlib.resources import files

    from clifc.services.propcheck_service import PropCheckService

    return PropCheckService(
        [], rulesPath=str(write_rules([rule(**PATTERN)])),
        schemaPath=files("clifc.schemas").joinpath("propcheck.schema.json"),
        templatePath=files("clifc.templates").joinpath("propcheck.html.j2"),
    )


@pytest.mark.parametrize(
    "value,check,policy,expected",
    [
        (None, {"required": True}, "fail", "fail"),
        ("", {"required": True}, "warn", "warn"),
        (None, {"required": True}, "skip", None),
        ("x", {"allowedValues": ["x", "y"]}, "fail", None),
        ("z", {"allowedValues": ["x", "y"]}, "fail", "fail"),
        (None, {"allowedValues": ["x"]}, "fail", "fail"),
        ("A01", {"pattern": "[A-Z][0-9]{2}"}, "fail", None),
        ("A011", {"pattern": "[A-Z][0-9]{2}"}, "fail", "fail"),
        ("x", {"pattern": "("}, "fail", "fail"),
        (None, {}, "fail", None),
    ],
)
def test_check_value(service, value, check, policy, expected):
    assert service.check_value(value, check, policy) == expected


def test_normalize_value(service):
    assert service.normalize_value(None) is None
    assert service.normalize_value(True) == "True"
    assert service.normalize_value(3) == "3"
    assert service.normalize_value(1.5) == "1.5"
    assert service.normalize_value("  a b  ") == "a b"


def test_S_PRP_6_value_types_from_ifc(invoke, tmp_path, builder, write_rules):
    b = builder()
    b.add_element(name="t", psets={"P": {"Flag": True, "Count": 3, "Ratio": 1.5, "Text": " x "}})
    path = b.write(tmp_path / "types.ifc")
    for prop, expected in [("P.Flag", "True"), ("P.Count", "3"), ("P.Ratio", "1.5"), ("P.Text", "x")]:
        rules = write_rules([rule(prop=prop, allowedValues=[expected])], name=f"{prop}.yaml")
        _, rows, _ = run_propcheck(invoke, tmp_path, path, rules, out_name=prop)
        assert severity(rows, "t") == "pass", prop


# ---- spec 03: inherit, output location, fail-on ------------------------------------------------

def test_S_ASM_1_inherit_validation_rejects_unknown_value(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(**PATTERN)], defaults={"inherit": ["grandparent"]})
    result, _, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert result.exit_code == 3


def test_S_ASM_1_inherit_parent_only_ignores_type(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    rules = write_rules([rule(**PATTERN)], defaults={"inherit": ["parent"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert severity(rows, "wall_typed") == "fail"
    assert severity(rows, "part_a") == "pass"


def test_S_ASM_1_inherit_applies_to_target_filters(invoke, tmp_path, messy_model, write_rules):
    path, _ = messy_model
    r = rule(**PATTERN)
    r["targetEntityProperties"] = [{"KKU.Identifikation": ["B01"]}]
    rules = write_rules([r], defaults={"inherit": ["parent"]})
    _, rows, _ = run_propcheck(invoke, tmp_path, path, rules)
    assert {row["name"] for row in rows} == {"part_a", "part_b"}


def test_S_RUL_11_multiple_inputs_without_output_folder_use_current_dir(
    invoke, tmp_path, builder, write_rules, monkeypatch
):
    paths = []
    for name in ("one", "two"):
        b = builder()
        b.add_element(name="w", psets={"KKU": {"Identifikation": "A01"}})
        (tmp_path / name).mkdir()
        paths.append(b.write(tmp_path / name / "model.ifc"))
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    result = invoke("propcheck", *paths, "-r", write_rules([rule(**PATTERN)]))
    assert result.exit_code == 0, result.output
    assert (workdir / "propcheck_report.html").exists()
    assert not (tmp_path / "one" / "propcheck_report.html").exists()


def test_S_RUL_12_fail_on_option(invoke, tmp_path, builder, write_rules):
    b = builder()
    b.add_element(name="none")
    path = b.write(tmp_path / "m.ifc")
    warn = write_rules([rule(**PATTERN)], defaults={"when_missing_property": "warn"})
    fail = write_rules([rule(**PATTERN)], name="fail.yaml")
    assert run_propcheck(invoke, tmp_path, path, warn, "--fail-on", "warning")[0].exit_code == 1
    assert run_propcheck(invoke, tmp_path, path, warn, "--fail-on", "violation")[0].exit_code == 0
    assert run_propcheck(invoke, tmp_path, path, fail, "--fail-on", "never")[0].exit_code == 0
    assert run_propcheck(invoke, tmp_path, path, fail)[0].exit_code == 1
