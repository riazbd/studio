"""The server runs the installed package, not the source tree: a file the page needs that the package leaves out
exists only on this PC. The icons were left out, and the first server pilot of 10 Nov 2026 stopped on building-bank.svg."""
import fnmatch
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_file_the_page_needs_is_in_the_installed_package():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["package-data"]["studio.production"]
    page = ROOT / "src" / "studio" / "production"
    left_out = [str(f.relative_to(page)).replace("\\", "/") for f in (page / "page").rglob("*") if f.is_file()
                and not any(fnmatch.fnmatch(str(f.relative_to(page)).replace("\\", "/"), pat) for pat in data)]
    assert left_out == []
