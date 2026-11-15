"""The rules in docs/ARCHITECTURE.md, enforced. A shortcut that breaks one fails here, not in six months."""
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "studio"
ORDER = {"core": 0, "providers": 1, "discovery": 2, "writing": 2, "production": 2, "packaging": 2, "publishing": 2, "learning": 2,
         "agency": 2.5,  # it measures, diagnoses and remembers over the departments below; the pipeline and dashboard use it
         "cloud": 3, "pipeline": 3, "dashboard": 4}


def imports(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "studio":
            parts = node.module.split(".")
            if len(parts) > 1:
                yield parts[1]
            else:
                yield from (n.name for n in node.names)
        elif isinstance(node, ast.Import):
            for n in node.names:
                if n.name.split(".")[0] == "studio" and "." in n.name:
                    yield n.name.split(".")[1]


@pytest.mark.parametrize("path", [p for p in SRC.rglob("*.py") if p.parent != SRC], ids=lambda p: str(p.relative_to(SRC)))
def test_dependencies_point_inward(path):
    layer = path.relative_to(SRC).parts[0]
    for dep in imports(path):
        if dep in ORDER and dep != layer:
            assert ORDER[dep] < ORDER[layer], f"{layer} must not import {dep}: {path.name}"


@pytest.mark.parametrize("path", list(SRC.rglob("*.py")), ids=lambda p: str(p.relative_to(SRC)))
def test_no_channel_is_named_in_the_engine(path):
    text = path.read_text(encoding="utf-8")
    for d in (ROOT / "channels").iterdir():
        toml = d / "channel.toml"
        if toml.exists():
            assert d.name not in text, f"{path.name} names the channel {d.name}"
            assert "UCdfXWMa4en8" not in text


def test_only_settings_reads_secrets():
    import re
    for path in SRC.rglob("*.py"):
        if path.name != "settings.py":
            text = path.read_text(encoding="utf-8")
            assert not re.search(r"environ.*(KEY|TOKEN|SECRET|PASSWORD)", text), path.name
            assert '".env"' not in text and "'.env'" not in text, path.name


def test_no_stage_reaches_into_another_stage():
    """Discovery, writing and the rest pass data through the production's folder, so each can be rebuilt alone."""
    stages = {"discovery", "writing", "production", "packaging", "publishing", "learning"}
    for path in SRC.rglob("*.py"):
        if path.parent != SRC and path.relative_to(SRC).parts[0] in stages:
            layer = path.relative_to(SRC).parts[0]
            assert not (set(imports(path)) & stages) - {layer}, path.name


def test_no_secret_is_tracked_by_git():
    import subprocess
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    assert not [t for t in tracked if t.startswith(("secrets/", "data/")) or t.endswith((".env", "client_secret.json", "token.json"))]
