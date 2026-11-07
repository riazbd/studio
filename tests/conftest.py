import pytest

from studio.core import runtime
from studio.core.ledger import Ledger
from studio.core.settings import Settings
from studio.providers import sources

CHANNEL = """
[channel]
name = "{name}"
youtube_id = "UCtest{name}"
format = "{format}"
google_client = "studio"

[voice]
name = "Puck"
direction = "Clear and warm."
models = ["m-one", "m-two"]

[publish]
category = "27"
"""

TOPIC = {"score": 7.5, "why": "three channels broke out on this; nothing newer than 2024 ranks"}


def write_channel(root, slug="test-channel", format="fake", **kw):
    d = root / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "channel.toml").write_text(CHANNEL.format(name=kw.get("name", slug), format=format), encoding="utf-8")
    return d


@pytest.fixture(autouse=True)
def rt(tmp_path):
    """Every test gets its own settings, data dir and ledger; nothing touches the real .env, data or network."""
    cfg = Settings(root=tmp_path, channels_dir=tmp_path / "channels", data_dir=tmp_path / "data", secrets_dir=tmp_path / "secrets",
                   cf_account="acc", cf_token="tok", gemini_key="")
    (tmp_path / "channels").mkdir()
    led = Ledger(tmp_path / "data" / "ledger.json")
    runtime.set(cfg=cfg, ledger=led)
    sources._web = lambda q: []  # no test ever searches the web
    yield runtime
    runtime.set(cfg=None, ledger=None)


@pytest.fixture
def channel(rt):
    from studio.core import channel as ch
    write_channel(rt.cfg().channels_dir)
    return ch.get("test-channel")


@pytest.fixture
def store(channel):
    from studio.core.state import ProductionStore
    return ProductionStore(channel)
