"""The pages Chromium draws must at least parse: a syntax error leaves a blank frame, and no test that stubs the browser sees it
(on 9 November 2026 a comment swallowed the end of a line in thumb.html and the first film's thumbnail step failed)."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGES = Path(__file__).resolve().parents[2] / "src" / "studio" / "production" / "page"


@pytest.mark.skipif(not shutil.which("node"), reason="node is needed to parse the pages' scripts")
@pytest.mark.parametrize("name", ["thumb.html", "reel.html"])
def test_every_page_script_parses(name, tmp_path):
    html = (PAGES / name).read_text(encoding="utf-8")
    scripts = html.split("<script>")[1:]
    assert scripts
    for k, part in enumerate(scripts):
        js = tmp_path / f"{k}.js"
        js.write_text(re.sub(r"__[A-Z]+__", "{}", part.split("</script>")[0]), encoding="utf-8")
        res = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
