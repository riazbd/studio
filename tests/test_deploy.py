import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import deploy  # noqa: E402


def test_bundle_has_safe_permissions():
    tar = tarfile.open(fileobj=io.BytesIO(deploy.bundle()), mode="r:gz")
    members = tar.getmembers()
    assert members and all(m.uid == 0 and m.gid == 0 for m in members)
    for m in members:
        if m.isdir():
            assert m.mode == 0o755, m.name
        elif m.name.startswith("data/"):
            assert m.mode == 0o600, m.name
        else:
            assert m.mode == 0o644, m.name
    assert "sf/producer.py" in tar.getnames() and not any(n.endswith(".env") for n in tar.getnames())
