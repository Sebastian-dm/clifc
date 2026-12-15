import openpyxl
import pytest

from clifc.services.value_extract_service import (
    ValueExtractService,
    _parse_property_name,
    _property_string_treatment,
    load_css_hovedbegreb_lookup,
    match_and_concat,
)

XFAIL_06 = lambda why: pytest.mark.xfail(strict=True, reason=f"spec 06: {why}")


def extract(path, prop="KKU.Identifikation", **kwargs):
    kwargs.setdefault("dedupe", True)
    kwargs.setdefault("skip_empty", True)
    kwargs.setdefault("normalize_wrapped_values", False)
    return ValueExtractService(property_name=prop, **kwargs).extract_values([str(path)])


def test_S_PRP_1_values_from_occurrences(messy_model):
    path, _ = messy_model
    values = extract(path)
    assert {"A01", "A02", "A03", "B01", "C01", "wrong"} <= set(values)
    assert values == sorted(values)


@XFAIL_06("type properties are not read")
def test_S_PRP_2_type_properties_are_included(messy_model):
    path, _ = messy_model
    assert {"T01", "T02"} <= set(extract(path))


@XFAIL_06("quantities are not read")
def test_S_PRP_7_quantities_are_included(tmp_path, builder):
    b = builder()
    wall = b.add_element(name="q")
    b.add_qto(wall, "Qto_WallBaseQuantities", {"Length": 4.5})
    path = b.write(tmp_path / "qto.ifc")
    assert extract(path, "Qto_WallBaseQuantities.Length") == ["4.5"]


def test_S_PRP_8_danish_value(messy_model):
    path, _ = messy_model
    assert extract(path, "KKU.Bemærkning") == ["Ændring på åben væg"]


def test_S_PRP_6_list_values_joined(tmp_path, builder):
    b = builder()
    wall = b.add_element(name="l")
    b.add_list_property(wall, "P", "Tags", ["a", "b"])
    path = b.write(tmp_path / "list.ifc")
    assert extract(path, "P.Tags") == ["a;b"]


def test_S_VAL_2_dedupe_and_skip_empty_flags(tmp_path, builder, invoke):
    b = builder()
    for i, v in enumerate(["X", "X", ""]):
        b.add_element(name=f"w{i}", psets={"P": {"V": v}})
    path = b.write(tmp_path / "dups.ifc")
    assert extract(path, "P.V") == ["X"]
    assert extract(path, "P.V", dedupe=False) == ["X", "X"]
    assert extract(path, "P.V", skip_empty=False) == ["", "X"]

    out = tmp_path / "out.txt"
    assert invoke("valueextract", path, "-p", "P.V", "-o", out, "--no-dedupe", "--no-skip-empty").exit_code == 0
    assert out.read_text(encoding="utf-8").splitlines() == ["", "X", "X"]


def test_S_VAL_5_corrupt_file_is_skipped(tmp_path, messy_model, capsys):
    path, _ = messy_model
    corrupt = tmp_path / "corrupt.ifc"
    corrupt.write_text("not an ifc", encoding="utf-8")
    values = ValueExtractService(
        "KKU.Identifikation", dedupe=True, normalize_wrapped_values=False
    ).extract_values([str(corrupt), str(path)])
    assert "A01" in values
    assert "Failed to open" in capsys.readouterr().err


def test_parse_property_name():
    assert _parse_property_name(" Pset . Prop ") == ("Pset", "Prop")
    for bad in ["", "NoDot", ".Prop", "Pset."]:
        with pytest.raises(ValueError):
            _parse_property_name(bad)


def test_S_VAL_4_property_string_treatment_characterisation():
    # Characterises current behaviour of the CCS-style normalisation.
    assert _property_string_treatment("AB12.3[L]%") == "AB"
    assert _property_string_treatment("A") == "A"


def make_xlsx(path, sheets):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        for row in rows:
            ws.append(row)
    wb.save(path)
    return path


def test_S_VAL_3_lookup_loading(tmp_path):
    xlsx = make_xlsx(
        tmp_path / "lookup.xlsx",
        {
            "S1": [["CCS", "Hovedbegreb"], [" A1 ", "Alpha"], ["B2", ""], ["", "Orphan"]],
            "S2": [["CCS", "Hovedbegreb"], ["A1", "Other"], ["B2", "Beta"]],
            "NoCols": [["foo", "bar"], ["x", "y"]],
            "Empty": [],
        },
    )
    lookup = load_css_hovedbegreb_lookup(xlsx)
    assert lookup["A1"] == "Alpha"  # whitespace trimmed, first mapping wins
    assert lookup["B2"] == ""  # first sheet stored empty, later non-empty not used
    assert "" not in lookup


def test_S_VAL_3_match_and_concat():
    lookup = {"A": "Alpha", "B": ""}
    assert match_and_concat("A", lookup) == ("A Alpha", "Alpha")
    assert match_and_concat("A", lookup, sep="|") == ("A|Alpha", "Alpha")
    assert match_and_concat("B", lookup) == ("B", None)
    assert match_and_concat("B", lookup, default_hovedbegreb="?") == ("B ?", "?")
    assert match_and_concat(" A ", lookup)[1] == "Alpha"
    assert match_and_concat("Z", lookup) == ("Z", None)


def test_S_VAL_3_cli_with_lookup(tmp_path, invoke, messy_model):
    path, _ = messy_model
    xlsx = make_xlsx(tmp_path / "l.xlsx", {"S": [["CCS", "Hovedbegreb"], ["A01", "Alpha"]]})
    out = tmp_path / "o.txt"
    result = invoke(
        "valueextract", path, "-p", "KKU.Identifikation", "-o", out,
        "--ccs-xlsx", xlsx, "--default-hovedbegreb", "Unknown", "--concat-separator", "|", "--no-normalize-wrapped",
    )
    assert result.exit_code == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    assert "A01|Alpha" in lines
    assert "A02|Unknown" in lines


def test_cli_invalid_property_name_exit_code(tmp_path, invoke, messy_model):
    path, _ = messy_model
    assert invoke("valueextract", path, "-p", "NoDot", "-o", tmp_path / "o.txt").exit_code == 2
