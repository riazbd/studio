import pytest
from conftest import write_channel

from studio import formats
from studio.core import channel as channels
from studio.core.production import ProductionStore
from studio.formats.base import Format, Step
from studio.pipeline import scheduler
from studio.providers import notify


@pytest.fixture
def fake_format(monkeypatch):
    calls = []
    monkeypatch.setitem(formats.REGISTRY, "fake", Format("fake", (Step("one", lambda s, p: calls.append(f"{s.channel.slug}/{p.id}") or {}),
                                                                  Step("two", lambda s, p: {}))))
    monkeypatch.setattr(notify, "send", lambda t: None)
    return calls


def production(rt, slug, pid):
    d = write_channel(rt.cfg().channels_dir, slug)
    (d / "productions" / pid).mkdir(parents=True)
    (d / "productions" / pid / "production.toml").write_text('title = "T"\n', encoding="utf-8")


def test_a_folder_with_a_production_file_becomes_a_production(rt, fake_format):
    production(rt, "one", "a-film")
    out = scheduler.run_once()
    assert out.startswith("did") and fake_format == ["one/a-film"]
    assert ProductionStore(channels.get("one")).get("a-film").status == "working"


def test_channels_take_turns(rt, fake_format):
    production(rt, "one", "a-film")
    production(rt, "two", "b-film")
    scheduler.run_once()
    scheduler.run_once()
    assert fake_format == ["one/a-film", "two/b-film"]


def test_a_paused_channel_makes_nothing(rt, fake_format):
    production(rt, "one", "a-film")
    p = rt.cfg().channels_dir / "one" / "channel.toml"
    p.write_text(p.read_text(encoding="utf-8").replace('format = "fake"', 'format = "fake"\nactive = false'), encoding="utf-8")
    assert scheduler.run_once().startswith("idle")
    assert not fake_format


def test_one_channel_waiting_does_not_block_another(rt, monkeypatch):
    from studio.core.errors import QuotaExhausted

    def out(s, p):
        raise QuotaExhausted("out")
    done = []
    monkeypatch.setitem(formats.REGISTRY, "stuck", Format("stuck", (Step("one", out),)))
    monkeypatch.setitem(formats.REGISTRY, "fake", Format("fake", (Step("one", lambda s, p: done.append(1) or {}), Step("two", lambda s, p: {}))))
    d = write_channel(rt.cfg().channels_dir, "a-stuck", format="stuck")
    (d / "productions" / "x").mkdir(parents=True)
    (d / "productions" / "x" / "production.toml").write_text("", encoding="utf-8")
    production(rt, "b-free", "y")
    assert scheduler.run_once().startswith("did") and done == [1]


def test_nothing_to_make_is_idle(rt, fake_format):
    write_channel(rt.cfg().channels_dir, "one")
    assert scheduler.run_once().startswith("idle")
