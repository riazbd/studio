from datetime import datetime, timedelta, timezone

import pytest
from conftest import write_channel

from studio.core import channel as channels
from studio.core.production import ProductionStore
from studio.pipeline import publisher
from studio.providers import notify, youtube


def make(rt, mode="slots", audited="true", slug="one"):
    d = write_channel(rt.cfg().channels_dir, slug, audited=audited)
    p = d / "channel.toml"
    p.write_text(p.read_text(encoding="utf-8") + f'mode = "{mode}"\nslots = [[5, 15]]\n', encoding="utf-8")
    ch = channels.get(slug)
    store = ProductionStore(ch)
    v = store.create("a-film")
    v.status = "ready"
    store.mark(v, "package", title="T", description="", tags=[])
    return ch, store


SATURDAY = datetime(2026, 11, 7, 16, 0, tzinfo=timezone.utc)


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(notify, "send", lambda t: None)
    calls = []
    monkeypatch.setattr(youtube, "publish", lambda store, p, progress=None: calls.append(p.id) or True)
    return calls


def test_a_due_slot_publishes(rt, quiet):
    ch, _ = make(rt)
    assert publisher.publish_due(ch, SATURDAY) == "a-film" and quiet == ["a-film"]


def test_never_before_the_audit(rt, quiet):
    ch, _ = make(rt, audited="false")
    assert publisher.publish_due(ch, SATURDAY) is None and not quiet


def test_approve_mode_waits_for_the_owner(rt, quiet):
    ch, _ = make(rt, mode="approve")
    assert publisher.publish_due(ch, SATURDAY) is None and not quiet


def test_a_slot_missed_too_long_ago_waits_for_the_next(rt, quiet):
    ch, _ = make(rt)
    assert publisher.publish_due(ch, SATURDAY + timedelta(days=2)) is None


def test_one_video_per_slot(rt, quiet):
    ch, store = make(rt)
    done = store.create("b-film")
    done.status = "published"
    store.mark(done, "upload", at=(SATURDAY - timedelta(minutes=30)).isoformat(), video_id="x")
    assert publisher.publish_due(ch, SATURDAY) is None


def test_old_published_work_is_cleared_but_its_record_stays(rt, quiet):
    ch, store = make(rt)
    v = store.create("old-film")
    v.status = "published"
    store.mark(v, "upload", at=(SATURDAY - timedelta(days=30)).isoformat(), video_id="x")
    wd = store.workdir(v)
    (wd / "cache").mkdir()
    (wd / "final.mp4").write_bytes(b"x")
    publisher.cleanup(ch, SATURDAY)
    assert not (wd / "cache").exists() and not (wd / "final.mp4").exists() and store.get("old-film").status == "published"


def test_ready_work_is_never_cleared(rt, quiet):
    ch, store = make(rt)
    wd = store.workdir("a-film")
    (wd / "final.mp4").write_bytes(b"x")
    publisher.cleanup(ch, SATURDAY)
    assert (wd / "final.mp4").exists()


def test_the_summary_goes_once_a_day_and_names_every_channel(rt, monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "send", lambda t: sent.append(t))
    ch, _ = make(rt)
    assert publisher.summary([ch], SATURDAY) is True
    assert publisher.summary([ch], SATURDAY) is False
    assert ch.name in sent[0] and "1 ready" in sent[0]
