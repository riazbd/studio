"""The agency's next departments (16 Nov 2026; the owner: "continue the actual agency build"): topic intelligence, thumbnail
intelligence, competitor and market intelligence, strategy with series and a calendar, experiments, and business."""
from datetime import datetime, timedelta, timezone

import pytest
from conftest import TOPIC

from studio.agency import advice, business, experiments, market, memory, strategy
from studio.core import jsonio, lessons
from studio.providers import llm, youtube_public

NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


def _film(store, pid, name, status="published", video=None, at="2026-11-12T12:00:00+00:00"):
    p = store.create(pid, {**TOPIC, "name": name, "wikipedia": name}, name)
    p.status = status
    if video:
        p.steps = {"upload": {"video_id": video}, "publish": {"at": at}, "voice": {"seconds": 800}}
    store.save(p)
    return p


def _measured(store, rows):
    jsonio.write(store.channel.data / "agency" / "analytics.json", {"at": NOW.isoformat(), "videos": rows})


def _topic(name, score=5.0, **kw):
    return {"name": name, "wikipedia": name, "score": score, "demand": 50_000, "why": "2 channels broke out on this", **kw}


# --- 1. topic intelligence -------------------------------------------------------------------------------------------

def test_a_subject_near_a_film_that_did_well_rises_but_a_weak_signal_moves_it_only_a_little(store):
    _film(store, "byd", "BYD electric vehicles", video="v1")
    _film(store, "debt", "US national debt", video="v2")
    _film(store, "rock", "BlackRock", video="v3")
    rows = [{"id": "v1", "project": "byd", "views": 129, "age_days": 2.7}, {"id": "v2", "project": "debt", "views": 47, "age_days": 1.7},
            {"id": "v3", "project": "rock", "views": 11, "age_days": 0.6}]
    _measured(store, rows)
    found = {"topics": [_topic("Chinese electric vehicles exports", 5.0), _topic("Swiss banking secrecy", 5.0)], "explore": []}
    got = advice.advise(store.channel, found, store.all(), NOW)["topics"]
    ev = next(t for t in got if t["name"].startswith("Chinese"))
    assert ev["agency"]["signal"] == "weak" and 1.0 < ev["score"] / 5.0 <= 1.0 + advice.MEDIUM and any("BYD" in r for r in ev["agency"]["reasons"])
    assert next(t for t in got if t["name"].startswith("Swiss"))["agency"]["signal"] == "none"


def test_a_subject_too_close_to_one_already_made_falls_and_says_why(store):
    _film(store, "debt", "US national debt", status="ready")
    found = {"topics": [_topic("US national debt ceiling", 6.0), _topic("Japanese yen carry trade", 5.0)], "explore": []}
    got = advice.advise(store.channel, found, store.all(), NOW)["topics"]
    assert got[0]["name"].startswith("Japanese") and any("close to" in r for r in got[1]["agency"]["reasons"])


def test_a_subject_with_no_source_article_cannot_be_made_and_is_dropped(store):
    found = {"topics": [{**_topic("Rumoured merger"), "wikipedia": ""}, _topic("Panama Canal")], "explore": []}
    got = advice.advise(store.channel, found, store.all(), NOW)
    assert [t["name"] for t in got["topics"]] == ["Panama Canal"] and got["dropped"][0]["why"].startswith("no source article")


def test_the_advice_is_kept_with_its_reasons_for_the_owner(store):
    advice.advise(store.channel, {"topics": [_topic("Panama Canal")], "explore": []}, store.all(), NOW)
    kept = jsonio.read(store.channel.data / "agency" / "topics.json", {})
    assert kept["topics"][0]["name"] == "Panama Canal" and kept["topics"][0]["agency"]["reasons"]


def test_the_planner_picks_from_the_agencys_order(store, monkeypatch):
    from studio.pipeline import planner
    _film(store, "debt", "US national debt", status="published")
    monkeypatch.setattr(planner, "_clone_verdict", lambda ch, now: store.channel.niches[0] if store.channel.niches else object())
    monkeypatch.setattr(planner, "_topics", lambda *a, **k: {"topics": [_topic("US national debt ceiling", 9.0), _topic("Japanese yen carry trade", 5.0)], "explore": []})
    assert planner.plan(store.channel, NOW) == "started japanese-yen-carry-trade"


# --- 2. thumbnail intelligence ---------------------------------------------------------------------------------------

def test_the_thumbnail_director_is_told_each_past_thumbnails_click_rate_and_that_the_title_shares_it(store):
    p = _film(store, "byd", "BYD electric vehicles", video="v1")
    jsonio.write(store.workdir(p) / "thumb.json", {"words": "FROM SCRAPPED TO DOMINANT", "family": "split"})
    _measured(store, [{"id": "v1", "project": "byd", "title": "Why BYD Terrifies", "views": 129, "impressions": 2100, "ctr": 0.028}])
    text = lessons.thumbnails(store)
    assert "FROM SCRAPPED TO DOMINANT" in text and "2.8%" in text and "split" in text and "title" in text


def test_the_thumbnail_judge_checks_the_promise_against_the_title_and_the_film():
    from studio.production import thumb
    assert "promise" in thumb.JUDGE and "{summary}" in thumb.JUDGE and "{history}" in thumb.DIRECTOR


# --- 3. competitor and market intelligence -----------------------------------------------------------------------------

def _census(tmp_path, at, videos):
    jsonio.write(tmp_path / f"census-{at}.json", {"at": f"{at}T00:00:00+00:00", "queries": ["economics explained"], "ids": list(videos), "videos": videos})


def _vids(n, views, title="Why the economy {i} collapsed", days=5):
    return [{"id": f"x{i}", "title": title.format(i=i), "published": (NOW - timedelta(days=days * (i + 1))).isoformat(), "views": views[i % len(views)], "seconds": 900}
            for i in range(n)]


def test_the_market_is_read_from_public_uploads_and_what_breaks_out_is_named_without_keeping_others_titles(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "_folder", lambda: tmp_path)
    monkeypatch.setattr(youtube_public, "suggestions", lambda q: [f"{q} 2026", "why is the dollar falling"])
    big = _vids(10, [1000]) + [{"id": "b", "title": "How China Broke the Dollar", "published": (NOW - timedelta(days=3)).isoformat(), "views": 90000, "seconds": 1200}]
    _census(tmp_path, "2026-11-14", {"UC1": big, "UC2": _vids(10, [500])})
    got = market.study(NOW, ["economics explained"])
    assert got["channels"] == 2 and got["breakouts"] == 1 and got["leaders"][0]["id"] == "UC1"
    assert got["formats"]["breakouts"]["starts_how_why"] == 1.0 and "why is the dollar falling" in got["questions"]
    assert "How China Broke the Dollar" not in str(got)  # other channels' titles stay only in the census, deleted after 30 days


def test_the_market_says_what_changed_since_the_last_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "_folder", lambda: tmp_path)
    monkeypatch.setattr(youtube_public, "suggestions", lambda q: [])
    _census(tmp_path, "2026-11-11", {"UC1": _vids(3, [100], days=20)})
    _census(tmp_path, "2026-11-14", {"UC1": _vids(9, [100], days=3), "UC9": _vids(5, [100])})
    got = market.study(NOW, [])
    assert got["changes"]["new_channels"] == 1 and got["changes"]["busier"][0]["id"] == "UC1"


def test_no_census_means_the_market_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "_folder", lambda: tmp_path)
    assert market.study(NOW, [])["unavailable"]


# --- 4. strategy, series and the calendar ---------------------------------------------------------------------------------

def test_pillars_and_series_are_the_channels_own_and_the_calendar_turns_between_them(store, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: {
        "pillars": [{"name": "Money systems", "promise": "how money works", "keywords": ["dollar", "debt", "yen", "bank"]},
                    {"name": "Companies", "promise": "how firms win", "keywords": ["byd", "blackrock", "company"]}],
        "series": [{"name": "Currencies under pressure", "pillar": "Money systems", "idea": "one currency a film"}]})
    advised = [_topic("Japanese yen carry trade"), _topic("Dollar debt spiral"), _topic("Apple company margins")]
    got = strategy.run(store.channel, advised, store.all(), NOW)
    assert [p["name"] for p in got["pillars"]] == ["Money systems", "Companies"] and got["series"][0]["name"] == "Currencies under pressure"
    pillars = [s["pillar"] for s in got["calendar"]]
    assert pillars[:2] == ["Money systems", "Companies"]  # never the same pillar twice running while another has a subject
    assert got["calendar"][0]["at"].startswith("2026-11-20T15:00") and len({s["at"] for s in got["calendar"]}) == len(got["calendar"])


def test_the_calendar_starts_after_the_films_already_in_the_making(store, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: {"pillars": [], "series": []})
    _film(store, "a", "A", status="working")
    _film(store, "b", "B", status="ready")
    got = strategy.run(store.channel, [_topic("Panama Canal")], store.all(), NOW)
    assert got["calendar"][0]["at"].startswith("2026-11-22T15:00")


def test_the_strategys_publish_hour_is_the_lines():
    from studio.pipeline import housekeeping
    assert strategy.PUBLISH_HOUR == housekeeping.PUBLISH_HOUR


# --- 5. experiments --------------------------------------------------------------------------------------------------------

def test_an_experiment_with_too_few_impressions_names_no_winner():
    got = experiments.compare({"impressions": 400, "clicks": 12}, {"impressions": 380, "clicks": 4})
    assert got["verdict"] == "too little data" and got["winner"] is None


def test_a_clear_difference_on_enough_impressions_names_a_winner_and_a_sequential_test_is_marked_confounded():
    got = experiments.compare({"impressions": 5000, "clicks": 100}, {"impressions": 5000, "clicks": 200}, sequential=True)
    assert got["winner"] == "b" and got["p"] < 0.05 and "time" in got["caveat"]


def test_an_experiment_is_proposed_for_the_owner_and_never_run_by_itself(channel):
    e = experiments.propose(channel, "v1", "title", "a statement title beats a question", ["Why X Fell", "X Is Falling"], NOW)
    kept = experiments.read(channel)
    assert e["status"] == "awaiting the owner's approval" and kept[0]["id"] == e["id"]
    assert not hasattr(experiments, "apply")  # nothing here changes a live video


def test_a_validated_result_becomes_a_lesson_the_title_writer_reads(channel):
    e = experiments.propose(channel, "v1", "title", "statement beats question", ["Why X Fell", "X Is Falling"], NOW)
    experiments.record(channel, e["id"], {"impressions": 5000, "clicks": 100}, {"impressions": 5000, "clicks": 200}, NOW, sequential=False)
    assert "statement beats question" in lessons.brief(channel, ("packaging",))


# --- 6. business -----------------------------------------------------------------------------------------------------------

def test_a_channel_too_small_for_sponsors_is_told_so_and_outreach_is_only_ever_a_draft(channel, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: {"categories": [{"kind": "financial education apps", "why": "viewers learn about money",
                                                                               "fit": 4, "examples": ["a budgeting app"]}]})
    got = business.run(channel, {"subscribers": 3}, {"videos": [{"views": 129}, {"views": 47}]}, NOW)
    assert got["ready"] is False and "draft" in got["outreach"]["status"] and got["categories"][0]["kind"] == "financial education apps"
    assert any("paid promotion" in d for d in got["disclosure"]) and got["media_kit"]["subscribers"] == 3
    assert not hasattr(business, "send")


def test_the_strategist_places_each_subject_in_a_pillar_and_the_calendar_uses_it(store, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: {
        "pillars": [{"name": "Money systems", "promise": "p", "keywords": ["debt"]}, {"name": "Companies", "promise": "p", "keywords": ["firm"]}],
        "series": [], "place": {"United States dollar": "Money systems", "Costco": "Companies"}})
    got = strategy.run(store.channel, [_topic("United States dollar"), _topic("Costco")], store.all(), NOW)
    assert {c["subject"]: c["pillar"] for c in got["calendar"]} == {"United States dollar": "Money systems", "Costco": "Companies"}


def test_the_market_asks_what_people_search_in_the_niche_the_channel_chose(store, tmp_path, monkeypatch):
    from studio.core.channel import Niche
    from dataclasses import replace
    ch = replace(store.channel, niches=(Niche("geography", ("why nobody lives here",)), Niche("economics", ("economics explained",))))
    jsonio.write(ch.data / "topics.json", {"niche": "economics", "topics": []})
    asked = []
    monkeypatch.setattr(market, "_folder", lambda: tmp_path)
    monkeypatch.setattr(market, "study", lambda now, queries: asked.extend(queries) or {})
    market.run(ch, NOW)
    assert asked == ["economics explained"]
