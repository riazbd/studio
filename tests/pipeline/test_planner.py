from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from conftest import TOPIC

from studio.core import jsonio, runtime
from studio.core.errors import QuotaExhausted
from studio.discovery import clone_test, topics
from studio.pipeline import planner

NOW = datetime(2026, 11, 8, 12, tzinfo=timezone.utc)


class Niche:
    def __init__(self, name, control=False):
        self.name, self.control, self.queries = name, control, ("q",)


@pytest.fixture
def world(monkeypatch, store):
    calls = {"clone": 0, "topics": 0, "channel": replace(store.channel, niches=(Niche("geography"), Niche("clones", control=True)))}

    def fake_clone(candidates, now=None):
        calls["clone"] += 1
        return {"chosen": "geography", "rows": []}

    def fake_topics(slug, niche, now=None):
        calls["topics"] += 1
        out = {"at": (now or NOW).isoformat(), "scored": topics.SCORED, "topics": [{**TOPIC, "name": "Suez Canal", "wikipedia": "Suez Canal"}], "explore": []}
        jsonio.write(_topics_path(slug), out)
        return out
    monkeypatch.setattr(clone_test, "run", fake_clone)
    monkeypatch.setattr(topics, "run", fake_topics)
    return calls


def _topics_path(slug):
    p = runtime.cfg().data_dir / "channels" / slug / "topics.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def test_with_nothing_in_progress_the_best_subject_starts_by_itself(world, store):
    out = planner.plan(world["channel"], NOW)
    assert out == "started suez-canal"
    p = store.get("suez-canal")
    assert p.topic["name"] == "Suez Canal" and p.title == "Suez Canal" and p.status == "draft"


def test_a_film_in_progress_means_no_new_one(world, store):
    store.create("a-film", TOPIC, "T")
    assert planner.plan(world["channel"], NOW) == "busy"
    assert (world["clone"], world["topics"]) == (0, 0)


def test_enough_waiting_for_approval_means_no_new_one(world, store):
    for i in range(planner.MAX_WAITING):
        p = store.create(f"film-{i}", TOPIC, "T")
        p.status = "ready"
        store.save(p)
    assert planner.plan(world["channel"], NOW) == "enough waiting"


def test_a_film_waiting_to_try_again_does_not_stop_the_line(world, store):
    from datetime import timedelta
    p = store.create("failing", {**TOPIC, "name": "Failing"}, "T")
    p.status, p.retry_after = "working", (NOW + timedelta(minutes=30)).isoformat()
    store.save(p)
    assert planner.plan(world["channel"], NOW) == "started suez-canal"


def test_only_a_few_films_are_made_at_once(world, store):
    from datetime import timedelta
    for i in range(planner.MAX_UNFINISHED):
        p = store.create(f"failing-{i}", {**TOPIC, "name": f"F{i}"}, "T")
        p.status, p.retry_after = "working", (NOW + timedelta(minutes=30)).isoformat()
        store.save(p)
    assert planner.plan(world["channel"], NOW) == "busy"


def test_a_held_film_does_not_stop_the_line(world, store):
    p = store.create("stuck", {**TOPIC, "name": "Stuck"}, "T")
    p.status = "held"
    store.save(p)
    assert planner.plan(world["channel"], NOW) == "started suez-canal"


def test_a_subject_already_made_is_not_made_again(world, store):
    p = store.create("suez-canal", {**TOPIC, "name": "Suez Canal"}, "T")
    p.status = "published"
    store.save(p)
    assert planner.plan(world["channel"], NOW) == "nothing to make"


def test_the_clone_test_runs_once_a_month_and_topics_once_a_week(world, store, monkeypatch):
    planner.plan(world["channel"], NOW)
    assert (world["clone"], world["topics"]) == (1, 1)
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": "geography"})
    monkeypatch.setattr(planner, "_busy", lambda s, now: False)
    planner.plan(world["channel"], NOW + timedelta(hours=12))
    assert (world["clone"], world["topics"]) == (1, 1)
    planner.plan(world["channel"], NOW + timedelta(days=8))
    assert (world["clone"], world["topics"]) == (1, 2)


def test_out_of_youtube_quota_it_waits_for_tomorrow_without_failing(world, store, monkeypatch):
    def out(*a, **k):
        raise QuotaExhausted("search")
    monkeypatch.setattr(clone_test, "run", out)
    assert planner.plan(world["channel"], NOW).startswith("waiting")
    assert store.all() == []


def test_a_test_that_chooses_nothing_stops_new_films_and_says_so(world, store, monkeypatch):
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": None, "rows": []})
    assert planner.plan(world["channel"], NOW) == "no niche passed the clone test"
    assert store.all() == []


def test_a_saved_test_with_no_choice_is_judged_again_by_the_current_rule(world, store):
    rows = [{"name": "geography", "control": False, "channels": 300, "escaped": 0.09},
            {"name": "clones", "control": True, "channels": 300, "escaped": 0.01}]
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": None, "rows": rows})
    assert planner.plan(world["channel"], NOW) == "started suez-canal"
    assert world["clone"] == 0  # no searches spent again


def test_a_channel_fixed_to_its_niche_starts_films_in_it_without_waiting_for_the_monthly_test(world, store):
    ch = replace(world["channel"], niches=(Niche("geography"), Niche("economics"), Niche("clones", control=True)), niche="economics")
    assert planner.plan(ch, NOW).startswith("started") and world["clone"] == 0


def test_a_used_up_list_is_found_afresh_the_next_day_not_after_a_week(world, store, monkeypatch):
    """14 Nov 2026: every subject on the list was made and the line stood idle for days waiting for the weekly refresh."""
    monkeypatch.setattr(planner, "_busy", lambda s, now: False)
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": "geography"})
    assert planner.plan(world["channel"], NOW).startswith("started")
    assert world["topics"] == 1
    assert planner.plan(world["channel"], NOW + timedelta(hours=3)) == "nothing to make"
    assert world["topics"] == 1  # not asked again the same day
    planner.plan(world["channel"], NOW + timedelta(days=1, hours=1))
    assert world["topics"] == 2


def test_a_new_subject_never_takes_the_place_of_a_film_already_made(world, store, monkeypatch):
    """Two names that make the same folder name would overwrite the first film's record."""
    monkeypatch.setattr(planner, "_busy", lambda s, now: False)
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": "geography"})
    first = store.create("suez-canal", {**TOPIC, "name": "Old name", "wikipedia": "Old"}, "Old")
    first.status = "published"
    store.save(first)
    assert planner.plan(world["channel"], NOW) == "nothing to make"
    assert store.get("suez-canal").title == "Old"


def test_a_list_scored_by_an_older_rule_is_found_afresh_at_once(world, store, monkeypatch):
    """16 Nov 2026: the first film after the everyday weight came from a list scored two days before it."""
    jsonio.write(_topics_path(world["channel"].slug), {"at": NOW.isoformat(), "topics": [{**TOPIC, "name": "Old", "wikipedia": "Old"}], "explore": []})
    jsonio.write(runtime.cfg().data_dir / "discovery" / f"clone_test-{NOW:%Y-%m}.json", {"chosen": "geography"})
    planner.plan(world["channel"], NOW + timedelta(hours=1))
    assert world["topics"] == 1 and store.all()[0].topic["name"] == "Suez Canal"
