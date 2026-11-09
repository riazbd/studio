import pytest
from PIL import Image

from studio.core import runtime
from studio.core.ledger import Ledger
from studio.core.settings import Settings
from studio.production import render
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


# A real browser on the film page, for the tests that measure what it draws.
@pytest.fixture
def page(tmp_path):
    from playwright.sync_api import sync_playwright
    (tmp_path / "assets").mkdir()
    Image.new("RGB", (1600, 900), "#884422").save(tmp_path / "assets" / "photo.jpg")
    (tmp_path / "assets" / "clip").mkdir()
    for n in range(1, 4):
        Image.new("RGB", (1920, 1080), (n * 40, 0, 0)).save(tmp_path / "assets" / "clip" / f"{n:05d}.jpg")
    browser = {}  # one browser per test, a fresh page for each film: Playwright's sync API runs one instance at a time

    def open_(shots, seconds=10, look=None):
        f = render.build_page(tmp_path, {"seconds": seconds, "shots": shots, **({"look": look} if look else {})}, [])
        if not browser:
            browser["pw"] = sync_playwright().start()
            browser["b"] = browser["pw"].chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
        pg = browser["b"].new_page(viewport={"width": 1920, "height": 1080})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f.as_uri())
        pg.evaluate("window.ready")

        def at(t, js):
            pg.evaluate(f"window.seek({t})")
            assert not errors, errors
            return pg.evaluate(js)
        return at
    yield open_
    if browser:
        browser["b"].close()
        browser["pw"].stop()
