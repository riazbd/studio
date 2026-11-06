import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import deploy  # noqa: E402


def test_bundle_has_safe_permissions_and_no_secrets():
    tar = tarfile.open(fileobj=io.BytesIO(deploy.bundle()), mode="r:gz")
    members = tar.getmembers()
    assert members and all(m.uid == 0 and m.gid == 0 for m in members)
    for m in members:
        if m.isdir():
            assert m.mode == 0o755, m.name
        elif m.name.startswith("secrets/"):
            assert m.mode == 0o600, m.name
        else:
            assert m.mode == 0o644, m.name
    names = tar.getnames()
    assert "src/studio/cli.py" in names and "channels/why-here/channel.toml" in names
    assert not any(n.endswith(".env") or n.startswith("data/") for n in names)
