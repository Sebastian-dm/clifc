import importlib.util
import re
from pathlib import Path

from clifc._version import __version__
from clifc.helpers.directory import DirectoryHelper

ROOT = Path(__file__).resolve().parents[1]


def test_version_option_format(invoke):
    result = invoke("--version")
    assert result.exit_code == 0
    assert result.output.strip() == f"clifc, version {__version__}"
    assert re.fullmatch(r"\d+\.\d{8}\.\d+", __version__)


def test_all_commands_have_help(invoke):
    for command in ("crop", "merge", "propcheck", "valueextract"):
        result = invoke(command, "--help")
        assert result.exit_code == 0, command


def load_bump_module():
    spec = importlib.util.spec_from_file_location("bump_version", ROOT / "scripts" / "bump_version.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bump_version_increments_build_and_resets_on_new_date(tmp_path, monkeypatch, capsys):
    bump = load_bump_module()
    version_file = tmp_path / "_version.py"
    version_file.write_text(
        'MAJOR = 2\nBUILD_DATE = "20000101"\nBUILD = 7\n__version__ = "2.20000101.7"\n', encoding="utf-8"
    )
    monkeypatch.setattr(bump, "VERSION_FILE", version_file)

    class FakeDate:
        @staticmethod
        def today():
            import datetime

            return datetime.date(2026, 12, 15)

    monkeypatch.setattr(bump, "date", FakeDate)
    bump.main()
    assert '__version__ = "2.20261215.1"' in version_file.read_text(encoding="utf-8")
    bump.main()
    assert '__version__ = "2.20261215.2"' in version_file.read_text(encoding="utf-8")


def test_S_MRG_9_collect_ifc_files(tmp_path):
    (tmp_path / "sub" / "deeper").mkdir(parents=True)
    (tmp_path / "a.ifc").write_text("x")
    (tmp_path / "sub" / "B.IFC").write_text("x")
    (tmp_path / "sub" / "deeper" / "c.ifc").write_text("x")
    (tmp_path / "notes.txt").write_text("x")
    found = DirectoryHelper().collect_ifc_file_paths([str(tmp_path), str(tmp_path / "a.ifc"), str(tmp_path / "notes.txt")])
    names = sorted(Path(p).name.lower() for p in found)
    assert names.count("a.ifc") == 2  # once via directory, once explicit
    assert "b.ifc" in names and "c.ifc" in names
    assert "notes.txt" not in names
