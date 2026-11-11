import pytest
from conftest import TOPIC, write_channel

from studio.core import channel as channels
from studio.core.state import ProductionStore
from studio.pipeline import scheduler, steps
from studio.pipeline.steps import Format, Step
from studio.providers import notify


@pytest.fixture
def fake_format(monkeypatch):
    calls = []
    monkeypatch.setitem(steps.REGISTRY, "fake", Format("fake", (Step("one", lambda s, p: calls.append(f"{s.channel.slug}/{p.id}") or {}),
                                                                Step("two", lambda s, p: {}))))
    monkeypatch.setattr(notify, "send", lambda t: None)
    return calls


def production(rt, slug, pid, format="fake"):
    write_channel(rt.cfg().channels_dir, slug, format=format)
    return ProductionStore(channels.get(slug)).create(pid, TOPIC)


def test_it_advances_a_production(rt, fake_format):
    production(rt, "one", "a-film")
    assert scheduler.run_once().startswith("did") and fake_format == ["one/a-film"]
    assert ProductionStore(channels.get("one")).get("a-film").status == "working"


def test_a_folder_a_person_made_is_not_a_production(rt, fake_format):
    d = write_channel(rt.cfg().channels_dir, "one")
    (d / "productions" / "by-hand").mkdir(parents=True)
    (d / "productions" / "by-hand" / "production.toml").write_text('title = "T"\n', encoding="utf-8")
    assert scheduler.run_once().startswith("idle") and not fake_format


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
    monkeypatch.setattr(notify, "send", lambda t: None)
    monkeypatch.setitem(steps.REGISTRY, "stuck", Format("stuck", (Step("one", out),)))
    monkeypatch.setitem(steps.REGISTRY, "fake", Format("fake", (Step("one", lambda s, p: done.append(1) or {}), Step("two", lambda s, p: {}))))
    production(rt, "a-stuck", "x", format="stuck")
    production(rt, "b-free", "y")
    assert scheduler.run_once().startswith("did") and done == [1]


def test_nothing_to_make_is_idle(rt, fake_format):
    write_channel(rt.cfg().channels_dir, "one")
    assert scheduler.run_once().startswith("idle")


def test_a_film_waiting_to_try_again_lets_the_next_film_work(rt, monkeypatch):
    from datetime import datetime, timedelta, timezone
    done = []
    monkeypatch.setattr(notify, "send", lambda t: None)
    monkeypatch.setitem(steps.REGISTRY, "fake", Format("fake", (Step("one", lambda s, p: done.append(p.id) or {}), Step("two", lambda s, p: {}))))
    a = production(rt, "one", "a-film")
    store = ProductionStore(channels.get("one"))
    a.status, a.retry_after = "working", (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    store.save(a)
    store.create("b-film", TOPIC)
    assert scheduler.run_once().startswith("did") and done == ["b-film"]


def test_a_new_version_tries_every_faulted_film_again_at_once(rt, monkeypatch):
    """A deploy may hold the fix: the films waiting out a fault try at once instead of an hour later (11 Nov 2026)."""
    from datetime import datetime, timedelta, timezone
    a = production(rt, "one", "a-film")
    store = ProductionStore(channels.get("one"))
    a.status, a.fails, a.note, a.retry_after = "working", 8, "shots: x", (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    store.save(a)
    scheduler.fresh_start()
    assert store.get("a-film").retry_after == "" and store.get("a-film").fails == 8
