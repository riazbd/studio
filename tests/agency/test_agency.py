"""The agency (16 Nov 2026; the owner: "transform the existing software into a complete, autonomous, multi-channel
YouTube agency"): what is measured of each published film, what it is taken to mean, what is kept as a lesson, where the
channel stands for the Partner Program, what its viewers write, and how all of it reaches the next film."""
import json
from datetime import datetime, timezone

import pytest
from conftest import TOPIC

from studio.agency import analytics, community, cycle, diagnose, memory, monetization
from studio.core import jsonio
from studio.providers import youtube

NOW = datetime(2026, 11, 20, 12, tzinfo=timezone.utc)


def _published(store, pid, video, at, seconds=800.0, title="T"):
    p = store.create(pid, {**TOPIC, "name": pid}, title)
    p.status = "published"
    p.steps = {"voice": {"seconds": seconds}, "upload": {"video_id": video}, "publish": {"at": at}}
    store.save(p)
    return p


# --- what is measured ------------------------------------------------------------------------------------------------

def test_impressions_and_click_rate_come_from_the_reach_reports_youtube_already_sends(channel):
    folder = channel.data / "reports" / "channel_reach_basic_a1"
    folder.mkdir(parents=True)
    head = "date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
    (folder / "a.csv").write_text(head + "20261113,C,v1,1000,0.04\n20261113,C,v2,10,0.0\n", encoding="utf-8")
    (folder / "b.csv").write_text(head + "20261114,C,v1,3000,0.02\n", encoding="utf-8")
    got = analytics.reach(channel)
    assert got["v1"] == {"impressions": 4000, "ctr": 0.025, "days": 2} and got["v2"]["impressions"] == 10


def test_a_film_is_measured_from_youtube_and_what_youtube_cannot_give_is_named(store, monkeypatch):
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00")
    monkeypatch.setattr(youtube, "video_stats", lambda ch, ids, a, b: {"v1": {"views": 41, "minutes": 129, "avg_seconds": 250, "avg_percent": 31.3,
                                                                              "subs_gained": 2, "subs_lost": 0, "likes": 2, "comments": 0, "shares": 0}})
    monkeypatch.setattr(youtube, "traffic", lambda ch, vid, a, b: {"RELATED_VIDEO": 23, "YT_SEARCH": 9})
    monkeypatch.setattr(youtube, "retention", lambda ch, vid, a, b: {"views": 41, "avg_seconds": 250, "avg_percent": 31.3,
                                                                      "curve": [[i / 100, 1 - i / 150, 0.4] for i in range(0, 101, 5)]})
    got = analytics.measure(store, NOW)
    v = got["videos"][0]
    assert v["views"] == 41 and v["traffic"]["RELATED_VIDEO"] == 23 and 0 < v["kept_at_30s"] < 1 and v["age_days"] == 8.0
    assert v["impressions"] is None and "impressions and click rate" in " ".join(got["unavailable"])
    assert json.loads((store.channel.data / "agency" / "analytics.json").read_text())["videos"][0]["id"] == "v1"


def test_a_film_youtube_will_not_answer_for_is_kept_with_what_was_measured(store, monkeypatch):
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00")
    monkeypatch.setattr(youtube, "video_stats", lambda *a: {})
    monkeypatch.setattr(youtube, "traffic", lambda *a: (_ for _ in ()).throw(RuntimeError("500")))
    monkeypatch.setattr(youtube, "retention", lambda *a: {"curve": []})
    got = analytics.measure(store, NOW)
    assert got["videos"][0]["views"] == 0 and got["videos"][0]["traffic"] == {}


# --- what it is taken to mean ----------------------------------------------------------------------------------------

BASE = {"views": 500, "minutes": 2000, "avg_seconds": 300, "avg_percent": 38.0, "subs_gained": 4, "subs_lost": 0, "likes": 10,
        "comments": 1, "shares": 1, "traffic": {"RELATED_VIDEO": 300, "YT_SEARCH": 100}, "kept_at_30s": 0.8, "drops": [],
        "impressions": 10000, "ctr": 0.05, "age_days": 10.0, "seconds": 800.0}


def _codes(v, others=()):
    return {f["code"] for f in diagnose.findings({**BASE, **v}, diagnose.baseline([{**BASE, **o} for o in others]))}


def test_too_few_views_is_said_before_anything_is_concluded():
    got = diagnose.findings({**BASE, "views": 1, "age_days": 1.0}, diagnose.baseline([]))
    assert got[0]["code"] == "too_early" and all(f["confidence"] == "low" for f in got)


def test_seen_but_not_clicked_points_at_the_title_and_thumbnail():
    assert "packaging" in _codes({"impressions": 20000, "ctr": 0.012})
    assert "packaging" not in _codes({"impressions": 20000, "ctr": 0.06})


def test_few_impressions_points_at_the_subject_and_its_discovery():
    assert "few_impressions" in _codes({"impressions": 300, "views": 40}, others=[{"impressions": 9000}, {"impressions": 12000}, {"impressions": 8000}])


def test_clicked_but_left_early_points_at_the_opening_and_names_what_was_said():
    got = diagnose.findings({**BASE, "kept_at_30s": 0.5, "drops": [{"at": 12.0, "lost": 9.0, "said": "Back in 1971"}]}, diagnose.baseline([]))
    opening = next(f for f in got if f["code"] == "weak_opening")
    assert "Back in 1971" in opening["evidence"] and opening["change"] == "opening"


def test_watched_but_not_subscribed_points_at_what_the_channel_promises():
    assert "weak_conversion" in _codes({"views": 2000, "subs_gained": 1})


def test_no_click_rate_known_means_no_word_about_packaging():
    assert "packaging" not in _codes({"impressions": None, "ctr": None})


# --- what is kept ------------------------------------------------------------------------------------------------------

def test_a_finding_is_kept_once_and_updated_and_the_brief_marks_thin_evidence(channel):
    f = {"code": "weak_opening", "confidence": "low", "evidence": "52% at 0:30", "hypothesis": "h", "change": "opening"}
    memory.learn(channel, "v1", "Why X", [f], NOW)
    memory.learn(channel, "v1", "Why X", [{**f, "evidence": "55% at 0:30"}], NOW)
    kept = memory.read(channel)
    assert len(kept["lessons"]) == 1 and kept["lessons"][0]["evidence"] == "55% at 0:30"
    text = memory.brief(channel)
    assert "Why X" in text and "thin" in text


def test_a_channel_with_no_lessons_gives_no_brief(channel):
    assert memory.brief(channel) == ""


def test_the_director_is_given_the_agencys_lessons(store, monkeypatch):
    from studio.production import direction
    from studio.providers import llm
    memory.learn(store.channel, "v1", "Why X", [{"code": "weak_opening", "confidence": "medium", "evidence": "52% at 0:30",
                                                   "hypothesis": "the opening did not hold", "change": "opening"}], NOW)
    seen = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: seen.append(prompt) or {})
    direction.direct(store.channel, {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": "x"}]}]}, [])
    assert "the opening did not hold" in seen[0]


def test_every_channel_keeps_its_own_lessons(rt):
    from conftest import write_channel
    from studio.core import channel as channels
    write_channel(rt.cfg().channels_dir, "one")
    write_channel(rt.cfg().channels_dir, "two")
    memory.learn(channels.get("one"), "v1", "Why X", [{"code": "packaging", "confidence": "high", "evidence": "1%", "hypothesis": "h", "change": "packaging"}], NOW)
    assert memory.read(channels.get("two"))["lessons"] == [] and memory.read(channels.get("one"))["lessons"]


# --- the Partner Program -----------------------------------------------------------------------------------------------

def test_progress_toward_the_partner_program_is_measured_never_promised():
    got = monetization.progress(subscribers=120, long_hours=300.0, short_views=50_000, uploads_90d=3)
    full = next(t for t in got["tiers"] if t["name"] == "full")
    assert full["met"] is False and 0 < full["percent"] < 100
    assert "date" not in json.dumps(got).lower()  # never a date of eligibility
    assert monetization.progress(subscribers=1200, long_hours=4100, short_views=0, uploads_90d=5)["tiers"][-1]["met"] is True


# --- the audience ----------------------------------------------------------------------------------------------------

def test_viewers_questions_are_gathered_and_a_reply_is_only_ever_a_draft(channel, monkeypatch):
    monkeypatch.setattr(youtube, "comments", lambda ch, most=100: [
        {"video": "v1", "text": "What about the yen?", "likes": 3, "at": "2026-11-13T00:00:00Z", "id": "c1"},
        {"video": "v1", "text": "Great video", "likes": 0, "at": "2026-11-13T00:00:00Z", "id": "c2"}])
    monkeypatch.setattr(community.llm, "complete", lambda prompt, **kw: {"replies": [{"id": "c1", "reply": "A film on the yen is a good idea."}]})
    got = community.digest(channel, NOW)
    assert [q["id"] for q in got["questions"]] == ["c1"] and got["drafts"][0]["status"] == "draft: needs the owner's approval"
    assert not hasattr(community, "post")  # nothing here ever writes to YouTube


# --- the cycle ---------------------------------------------------------------------------------------------------------

def test_one_cycle_measures_diagnoses_learns_and_reports_for_every_channel_even_a_paused_one(store, monkeypatch):
    monkeypatch.setattr(community.llm, "complete", lambda prompt, **kw: {})  # strategy and business ask a model: never in a test
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00", title="Why X")
    monkeypatch.setattr(youtube, "video_stats", lambda *a: {"v1": {**{k: BASE[k] for k in ("views", "minutes", "avg_seconds", "avg_percent",
                                                                                          "subs_gained", "subs_lost", "likes", "comments", "shares")}}})
    monkeypatch.setattr(youtube, "traffic", lambda *a: {"RELATED_VIDEO": 300})
    monkeypatch.setattr(youtube, "retention", lambda *a: {"curve": [[i / 100, 1 - i / 120, 0.4] for i in range(0, 101, 5)], "avg_percent": 38})
    monkeypatch.setattr(youtube, "channel_stats", lambda ch: {"subscribers": 12, "views": 500, "videos": 1})
    monkeypatch.setattr(youtube, "channel_totals", lambda ch, a, b: {"long_minutes": 2000, "short_views": 0, "uploads": 1})
    monkeypatch.setattr(youtube, "comments", lambda ch, most=100: [])
    got = cycle.run(store.channel, NOW)
    report = jsonio.read(store.channel.data / "agency" / "report.json", {})
    assert got["videos"] == 1 and report["videos"][0]["findings"] is not None and report["monetization"]["tiers"]
    assert report["health"] in ("early", "growing", "needs attention")


def test_a_department_that_fails_never_stops_the_others(store, monkeypatch):
    monkeypatch.setattr(community.llm, "complete", lambda prompt, **kw: {})  # strategy and business ask a model: never in a test
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00")
    monkeypatch.setattr(youtube, "video_stats", lambda *a: (_ for _ in ()).throw(RuntimeError("quota")))
    monkeypatch.setattr(youtube, "channel_stats", lambda ch: {"subscribers": 12, "views": 500, "videos": 1})
    monkeypatch.setattr(youtube, "channel_totals", lambda ch, a, b: {"long_minutes": 20, "short_views": 0, "uploads": 1})
    monkeypatch.setattr(youtube, "comments", lambda ch, most=100: [])
    got = cycle.run(store.channel, NOW)
    assert "analytics" in got["failed"] and got["monetization"]


def test_the_writer_is_given_the_lessons_about_openings_and_stories_not_about_thumbnails(store, monkeypatch):
    from studio.core import lessons
    for code, change, hyp in (("weak_opening", "opening", "the opening did not hold"), ("packaging", "packaging", "the thumbnail missed")):
        memory.learn(store.channel, f"v-{code}", "Why X", [{"code": code, "confidence": "medium", "evidence": "e", "hypothesis": hyp, "change": change}], NOW)
    text = lessons.brief(store.channel, ("opening", "story", "positioning"))
    assert "the opening did not hold" in text and "thumbnail" not in text


def test_what_the_owner_reads_off_youtube_studio_fills_what_the_api_cannot_give_and_says_where_it_came_from(store, monkeypatch):
    """The owner's screenshots of YouTube Studio, 15 Nov 2026: impressions and click rate the API refuses, and counts
    fresher than the API's, which lags two or three days (129 views in Studio, 41 through the API)."""
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00")
    jsonio.write(store.channel.data / "agency" / "studio.json", {"source": "YouTube Studio, read by the owner", "at": "2026-11-15T05:45:00+00:00",
                 "videos": {"v1": {"views": 129, "impressions": 2100, "ctr": 0.028, "avg_percent": 31.0, "subs_gained": 3, "traffic": {"RELATED_VIDEO": 100}}}})
    monkeypatch.setattr(youtube, "video_stats", lambda *a: {"v1": {"views": 41, "minutes": 129, "avg_seconds": 250, "avg_percent": 31.3,
                                                                   "subs_gained": 2, "subs_lost": 0, "likes": 2, "comments": 0, "shares": 0}})
    monkeypatch.setattr(youtube, "traffic", lambda *a: {"RELATED_VIDEO": 23})
    monkeypatch.setattr(youtube, "retention", lambda *a: {"curve": []})
    v = analytics.measure(store, NOW)["videos"][0]
    assert v["impressions"] == 2100 and v["ctr"] == 0.028 and v["views"] == 129 and v["subs_gained"] == 3 and v["traffic"] == {"RELATED_VIDEO": 100}
    assert "YouTube Studio" in v["source"] and v["minutes"] == 129  # what Studio did not give stays the API's


def test_an_older_studio_reading_never_replaces_fresher_api_counts(store, monkeypatch):
    _published(store, "a-film", "v1", "2026-11-12T12:00:00+00:00")
    jsonio.write(store.channel.data / "agency" / "studio.json", {"source": "YouTube Studio", "at": "2026-11-13T00:00:00+00:00",
                 "videos": {"v1": {"views": 10, "impressions": 300, "ctr": 0.02}}})
    monkeypatch.setattr(youtube, "video_stats", lambda *a: {"v1": {"views": 400, "minutes": 1, "avg_seconds": 1, "avg_percent": 30.0,
                                                                   "subs_gained": 1, "subs_lost": 0, "likes": 0, "comments": 0, "shares": 0}})
    monkeypatch.setattr(youtube, "traffic", lambda *a: {})
    monkeypatch.setattr(youtube, "retention", lambda *a: {"curve": []})
    v = analytics.measure(store, NOW)["videos"][0]
    assert v["views"] == 400 and v["impressions"] == 300  # the API's counts are fresher; impressions only Studio has


def test_the_title_writer_reads_what_the_click_rate_taught(store, monkeypatch):
    from studio.packaging import package
    memory.learn(store.channel, "v1", "Why X", [{"code": "packaging", "confidence": "medium", "evidence": "2.8% of 2100 impressions clicked",
                                                   "hypothesis": "people saw it and did not click", "change": "packaging"}], NOW)
    text = package.TITLES.format(niche="n", thumb="t", title="T", phrases="p", opening="o", pitch="", lessons=__import__("studio.core.lessons", fromlist=["x"]).brief(store.channel, ("packaging", "subject")))
    assert "2.8% of 2100 impressions clicked" in text


def test_a_young_film_is_compared_by_its_impressions_a_day_not_its_total():
    """BlackRock, 0.6 days old, was told it had few impressions against films two and three days old (15 Nov 2026)."""
    others = [{"impressions": 1100, "age_days": 1.7}, {"impressions": 2100, "age_days": 2.7}, {"impressions": 1500, "age_days": 2.0}]
    assert "few_impressions" not in _codes({"impressions": 380, "age_days": 0.6}, others=others)
    assert "few_impressions" in _codes({"impressions": 380, "age_days": 6.0}, others=others)


def test_a_lesson_the_films_newer_numbers_no_longer_show_is_dropped(channel):
    f = {"code": "few_impressions", "confidence": "low", "evidence": "e", "hypothesis": "h", "change": "subject"}
    memory.learn(channel, "v1", "Why X", [f], NOW)
    memory.learn(channel, "v2", "Why Y", [{**f, "code": "packaging", "change": "packaging"}], NOW)
    memory.learn(channel, "v1", "Why X", [{"code": "too_early", "confidence": "low", "evidence": "e", "hypothesis": "h", "change": ""}], NOW)
    assert [x["video"] for x in memory.read(channel)["lessons"]] == ["v2"]
