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
    monkeypatch.setattr(housekeeping, "agency", lambda now: None)  # its own test below; it asks YouTube and a model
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


def test_youtubes_report_files_are_kept_before_youtube_deletes_them_and_never_fetched_twice(store, monkeypatch):
    from studio.core import jsonio
    from studio.providers import youtube
    files = [{"type": "channel_reach_basic_a1", "created": "2026-11-09T10:00:00Z", "start": "2026-11-07T07:00:00Z", "url": "u1"},
             {"type": "channel_basic_a3", "created": "2026-11-09T11:00:00Z", "start": "2026-11-07T07:00:00Z", "url": "u2"}]
    asked = []
    monkeypatch.setattr(youtube, "new_reports", lambda ch, since: asked.append(dict(since)) or [f for f in files if f["created"] > since.get(f["type"], "")])
    monkeypatch.setattr(youtube, "download_report", lambda ch, url: f"date,views\n{url}".encode())
    assert housekeeping.reports(store.channel, SATURDAY) == 2
    kept = store.channel.data / "reports" / "channel_reach_basic_a1" / "2026-11-07--2026-11-09T100000.csv"
    assert kept.read_bytes().endswith(b"u1")
    assert housekeeping.reports(store.channel, SATURDAY + timedelta(hours=1)) == 0 and len(asked) == 1  # twice a day at most
    assert housekeeping.reports(store.channel, SATURDAY + timedelta(hours=13)) == 0
    assert asked[1] == {"channel_reach_basic_a1": "2026-11-09T10:00:00Z", "channel_basic_a3": "2026-11-09T11:00:00Z"}


def test_a_failed_report_fetch_changes_nothing_and_tries_again_next_tick(store, monkeypatch):
    from studio.providers import youtube

    def boom(ch, since):
        raise RuntimeError("quota")
    monkeypatch.setattr(youtube, "new_reports", boom)
    assert housekeeping.reports(store.channel, SATURDAY) == 0
    monkeypatch.setattr(youtube, "new_reports", lambda ch, since: [])
    assert housekeeping.reports(store.channel, SATURDAY + timedelta(minutes=10)) == 0


def _ready(store, pid, uploaded):
    v = store.create(pid, TOPIC, pid)
    store.mark(v, "upload", video_id=f"yt-{pid}", at=uploaded.isoformat(), extras={})
    v.status = "ready"
    store.save(v)
    return v


def test_a_channel_set_to_publish_by_itself_puts_its_oldest_ready_film_out_once_a_day(store, monkeypatch):
    """The owner, 14 Nov 2026: "I do not want to publish either. I want to do nothing." """
    from dataclasses import replace

    from studio.core.state import ProductionStore
    from studio.publishing import approval
    ch = replace(store.channel, auto_publish=True)
    store = ProductionStore(ch)
    out = []
    monkeypatch.setattr(approval, "approve", lambda s, p: out.append(p.id) or (setattr(p, "status", "published"), s.mark(p, "publish", at=SATURDAY.isoformat())))
    _ready(store, "older", SATURDAY - timedelta(days=2))
    _ready(store, "newer", SATURDAY - timedelta(days=1))
    morning = SATURDAY.replace(hour=housekeeping.PUBLISH_HOUR - 1)
    assert housekeeping.publish(ch, morning) == "not yet" and out == []
    assert housekeeping.publish(ch, SATURDAY) == "published older" and out == ["older"]
    assert housekeeping.publish(ch, SATURDAY + timedelta(hours=3)) == "not yet"  # one a day
    assert housekeeping.publish(ch, SATURDAY + timedelta(days=1)) == "published newer"


def test_a_channel_not_set_to_publish_by_itself_waits_for_the_owner(store, monkeypatch):
    from studio.publishing import approval
    monkeypatch.setattr(approval, "approve", lambda s, p: (_ for _ in ()).throw(AssertionError("published")))
    _ready(store, "a-film", SATURDAY - timedelta(days=1))
    assert housekeeping.publish(store.channel, SATURDAY) == "owner"


def test_a_film_youtube_will_not_make_public_is_tried_again_next_tick(store, monkeypatch):
    from dataclasses import replace

    from studio.core.state import ProductionStore
    from studio.publishing import approval
    ch = replace(store.channel, auto_publish=True)

    def no(s, p):
        raise RuntimeError("quota")
    monkeypatch.setattr(approval, "approve", no)
    _ready(ProductionStore(ch), "a-film", SATURDAY - timedelta(days=1))
    assert housekeeping.publish(ch, SATURDAY).startswith("waiting")


def test_a_film_already_in_the_owners_drive_keeps_nothing_bulky_on_the_server(store):
    """The owner, 14 Nov 2026: the server is no place to keep films or their parts."""
    v = store.create("kept-film", TOPIC)
    v.status = "ready"
    store.mark(v, "keep", drive="f1")
    wd = store.workdir(v)
    (wd / "audio").mkdir()
    (wd / "audio" / "voice.wav").write_bytes(b"x")
    (wd / "shots.json").write_text("{}")
    (wd / "script.json").write_text("{}")
    housekeeping.cleanup(store.channel, SATURDAY)
    assert not (wd / "audio").exists() and not (wd / "shots.json").exists() and (wd / "script.json").exists()


def test_the_daily_summary_names_a_stuck_film_and_a_publish_that_keeps_failing(store, monkeypatch):
    """The owner may not look for a month (14 Nov 2026): the one message they get each day says what needs a hand."""
    from dataclasses import replace

    from studio.core.state import ProductionStore
    from studio.publishing import approval
    ch = replace(store.channel, auto_publish=True)
    store = ProductionStore(ch)
    sent = []
    monkeypatch.setattr(notify, "send", lambda t: sent.append(t))
    stuck = store.create("stuck-film", TOPIC, "Stuck")
    stuck.status, stuck.fails, stuck.note = "working", 5, "render failed: a broken page"
    store.save(stuck)
    _ready(store, "a-film", SATURDAY - timedelta(days=1))
    monkeypatch.setattr(approval, "approve", lambda s, p: (_ for _ in ()).throw(RuntimeError("invalid_grant: token expired")))
    housekeeping.publish(ch, SATURDAY)
    assert housekeeping.summary([ch], SATURDAY) is True
    assert "stuck-film" in sent[0] and "a broken page" in sent[0]
    assert "invalid_grant" in sent[0]


def test_the_agency_turns_once_a_day_for_every_channel_a_paused_one_too_and_a_failure_stops_nothing(store, monkeypatch):
    """The owner, 16 Nov 2026: "implement a continuous operating cycle ... a real operational workflow." Measuring what
    is published makes nothing, so it runs while production is paused."""
    from studio.agency import cycle
    from studio.core import jsonio
    turns = []
    monkeypatch.setattr(housekeeping.agency_cycle, "run", lambda ch, now: turns.append(ch.slug) or {"videos": 0})
    housekeeping.agency(SATURDAY)
    housekeeping.agency(SATURDAY + timedelta(hours=3))
    assert turns == [store.channel.slug]
    jsonio.write(store.channel.data / "agency" / "report.json", {"at": SATURDAY.isoformat()})
    housekeeping.agency(SATURDAY + timedelta(days=1, minutes=1))
    assert turns == [store.channel.slug] * 2
    monkeypatch.setattr(housekeeping.agency_cycle, "run", lambda ch, now: (_ for _ in ()).throw(RuntimeError("quota")))
    housekeeping.agency(SATURDAY + timedelta(days=3))  # a failure is printed, never raised


def test_a_channel_with_publishing_days_puts_films_out_only_on_them(store, monkeypatch):
    """Three films a week, Monday, Wednesday and Friday (16 Nov 2026), in place of one every day."""
    from dataclasses import replace

    from studio.core.state import ProductionStore
    from studio.publishing import approval
    ch = replace(store.channel, auto_publish=True, publish_days=("mon", "wed", "fri"))
    store = ProductionStore(ch)
    out = []
    monkeypatch.setattr(approval, "approve", lambda s, p: out.append(p.id) or (setattr(p, "status", "published"), s.mark(p, "publish", at=SATURDAY.isoformat())))
    _ready(store, "a-film", SATURDAY - timedelta(days=2))
    assert housekeeping.publish(ch, SATURDAY) == "not a publishing day" and out == []
    monday = SATURDAY + timedelta(days=2)
    assert housekeeping.publish(ch, monday) == "published a-film"
