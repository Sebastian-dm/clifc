"""Bump the build version in src/clifc/_version.py.

Version format: MAJOR.YYYYMMDD.BUILD
- MAJOR is edited manually in _version.py.
- BUILD_DATE is today's date; BUILD increments on the same date and resets to 1 on a new date.

Usage: python scripts/bump_version.py
"""
import re
from datetime import date
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parents[1] / "src" / "clifc" / "_version.py"


def read(name: str, text: str) -> str:
    return re.search(rf'^{name} = "?([^"\n]+)"?$', text, re.MULTILINE).group(1)


def main() -> None:
    text = VERSION_FILE.read_text(encoding="utf-8")
    major = int(read("MAJOR", text))
    today = date.today().strftime("%Y%m%d")
    build = int(read("BUILD", text)) + 1 if read("BUILD_DATE", text) == today else 1
    VERSION_FILE.write_text(
        f'MAJOR = {major}\nBUILD_DATE = "{today}"\nBUILD = {build}\n'
        f'__version__ = "{major}.{today}.{build}"\n',
        encoding="utf-8",
    )
    print(f"{major}.{today}.{build}")


if __name__ == "__main__":
    main()
