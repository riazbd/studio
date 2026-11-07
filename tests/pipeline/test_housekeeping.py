from datetime import datetime, timedelta, timezone

from conftest import TOPIC

from studio.pipeline import housekeeping
from studio.providers import notify

SATURDAY = datetime(2026, 11, 7, 16, 0, tzinfo=timezone.utc)


def test_old_published_work_is_cleared_but_its_record_stays(store):
    """The script, evidence and decisions are what an appeal needs, so only the bulky files go."""
    v = store.create("old-film", TOPIC)
    v.status = "published"
    store.mark(v, "publish", at=(SATURDAY - timedelta(days=30)).isoformat())
    wd = store.workdir(v)
    (wd / "cache").mkdir()
    (wd / "final.mp4").write_bytes(b"x")
    (wd / "script.json").write_text("{}")
    housekeeping.cleanup(store.channel, SATURDAY)
    assert not (wd / "cache").exists() and not (wd / "final.mp4").exists()
    assert (wd / "script.json").exists() and store.get("old-film").status == "published"


def test_recently_published_work_stays(store):
    v = store.create("new-film", TOPIC)
    v.status = "published"
    store.mark(v, "publish", at=(SATURDAY - timedelta(days=2)).isoformat())
    (store.workdir(v) / "final.mp4").write_bytes(b"x")
    housekeeping.cleanup(store.channel, SATURDAY)
    assert (store.workdir(v) / "final.mp4").exists()


def test_ready_work_is_never_cleared(store):
    v = store.create("a-film", TOPIC)
    v.status = "ready"
    store.save(v)
    (store.workdir(v) / "final.mp4").write_bytes(b"x")
    housekeeping.cleanup(store.channel, SATURDAY)
    assert (store.workdir(v) / "final.mp4").exists()


def test_each_tick_leaves_what_it_decided_for_the_dashboard(store, monkeypatch):
    from studio.core import jsonio, runtime
    from studio.pipeline import planner
    monkeypatch.setattr(notify, "send", lambda t: None)
    monkeypatch.setattr(planner, "plan", lambda ch, now: "waiting: quota")
    housekeeping.run(SATURDAY)
    last = jsonio.read(runtime.cfg().data_dir / "tick.json", {})["last"]
    assert last == {"at": SATURDAY.isoformat(timespec="seconds"), "plans": {store.channel.slug: "waiting: quota"}}


def test_the_summary_goes_once_a_day_and_names_every_channel(store, monkeypatch):
    sent = []
    monkeypatch.setattr(notify, "send", lambda t: sent.append(t))
    v = store.create("a-film", TOPIC)
    v.status = "ready"
    store.save(v)
    assert housekeeping.summary([store.channel], SATURDAY) is True
    assert housekeeping.summary([store.channel], SATURDAY) is False
    assert store.channel.name in sent[0] and "1 waiting for approval" in sent[0]
