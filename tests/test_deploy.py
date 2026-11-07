import io
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import deploy  # noqa: E402


def test_with_no_env_file_here_the_servers_own_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(deploy, "ROOT", tmp_path)
    assert deploy._env_file() is None
    (tmp_path / ".env").write_text("A=1")
    assert deploy._env_file() == tmp_path / ".env"
    (tmp_path / ".env.server").write_text("A=2")
    assert deploy._env_file() == tmp_path / ".env.server"


def test_a_key_is_preferred_and_a_password_is_only_used_when_given(monkeypatch):
    monkeypatch.delenv("VPS_PASS", raising=False)
    monkeypatch.setenv("VPS_KEY", "/k")
    assert deploy._auth() == {"key_filename": "/k", "look_for_keys": False, "allow_agent": False}
    monkeypatch.delenv("VPS_KEY")
    assert deploy._auth() == {}
    monkeypatch.setenv("VPS_PASS", "p")
    assert deploy._auth() == {"password": "p"}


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
