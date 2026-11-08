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


def test_channel_numbers_are_fetched_at_most_every_six_hours_and_a_failure_changes_nothing(store, monkeypatch):
    from studio.core import jsonio
    from studio.providers import youtube
    calls = []
    monkeypatch.setattr(youtube, "channel_stats", lambda ch: calls.append(ch.slug) or {"subscribers": 120, "views": 4500, "videos": 3})
    housekeeping.stats(store.channel, SATURDAY)
    housekeeping.stats(store.channel, SATURDAY + timedelta(hours=5))
    assert calls == [store.channel.slug]
    saved = jsonio.read(store.channel.data / "stats.json", {})
    assert saved["subscribers"] == 120 and saved["at"] == SATURDAY.isoformat(timespec="seconds")

    def boom(ch):
        raise RuntimeError("quota")
    monkeypatch.setattr(youtube, "channel_stats", boom)
    housekeeping.stats(store.channel, SATURDAY + timedelta(hours=7))
    assert jsonio.read(store.channel.data / "stats.json", {})["subscribers"] == 120


def test_branding_is_sent_once_when_it_changes_and_waits_out_a_day_without_quota(store, monkeypatch):
    from studio.core import runtime
    from studio.providers import youtube
    folder = runtime.cfg().channels_dir / store.channel.slug / "brand"
    folder.mkdir(parents=True)
    (folder / "about.txt").write_text("About us\n", encoding="utf-8")
    (folder / "keywords.txt").write_text("economics money", encoding="utf-8")
    sent, quota = [], [True]

    def set_branding(ch, about, keywords, banner):
        if quota[0]:
            raise RuntimeError("quota")
        sent.append((about, keywords, banner))
    monkeypatch.setattr(youtube, "set_branding", set_branding)
    assert housekeeping.brand(store.channel, SATURDAY) == "waiting"
    quota[0] = False
    assert housekeeping.brand(store.channel, SATURDAY) == "sent now" and sent == [("About us", "economics money", None)]
    assert housekeeping.brand(store.channel, SATURDAY) == "sent"
    (folder / "about.txt").write_text("New words", encoding="utf-8")
    assert housekeeping.brand(store.channel, SATURDAY) == "sent now" and len(sent) == 2


class _Niche:
    def __init__(self, name, control=False):
        self.name, self.control, self.queries = name, control, ("q",)


def _rows(econ, geo):
    return {"rows": [{"name": "economics", "control": False, "channels": 300, "escaped": econ},
                     {"name": "geography", "control": False, "channels": 300, "escaped": geo},
                     {"name": "clones", "control": True, "channels": 300, "escaped": 0.02}]}


def test_the_monthly_niche_check_never_changes_the_channel_and_speaks_once_when_another_niche_wins(store, monkeypatch):
    from dataclasses import replace

    from studio.discovery import clone_test
    ch = replace(store.channel, niches=(_Niche("economics"), _Niche("geography"), _Niche("clones", True)), niche="economics")
    told = []
    monkeypatch.setattr(notify, "send", told.append)
    monkeypatch.setattr(clone_test, "run", lambda niches, now=None: _rows(0.088, 0.061))
    assert housekeeping.watch(ch, SATURDAY) == "fine" and told == []
    monkeypatch.setattr(clone_test, "run", lambda niches, now=None: _rows(0.05, 0.12))
    december = SATURDAY + timedelta(days=30)
    assert housekeeping.watch(ch, december) == "told now" and "geography did clearly better" in told[0] and "stays in its niche" in told[0]
    assert housekeeping.watch(ch, december + timedelta(minutes=10)) == "told" and len(told) == 1


def test_a_fixed_niche_must_be_one_of_the_channels_candidates(rt):
    import pytest
    from conftest import write_channel

    from studio.core import channel as channels
    d = write_channel(rt.cfg().channels_dir)
    toml = (d / "channel.toml").read_text(encoding="utf-8").replace("[channel]\n", '[channel]\nniche = "cooking"\n', 1)
    (d / "channel.toml").write_text(toml, encoding="utf-8")
    with pytest.raises(channels.ChannelError):
        channels.get("test-channel")
