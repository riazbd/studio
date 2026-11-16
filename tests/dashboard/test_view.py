from datetime import datetime, timezone

from conftest import TOPIC

from studio.core import jsonio, runtime
from studio.dashboard import view

NOW = datetime(2026, 11, 8, 8, 0, tzinfo=timezone.utc)  # 14:00 in Bangladesh


def _tick(slug, plan, at="2026-11-08T07:50:00+00:00"):
    jsonio.write(runtime.cfg().data_dir / "tick.json", {"last": {"at": at, "plans": {slug: plan}}})


def _topics(store, rows):
    jsonio.write(store.channel.data / "topics.json", {"at": "2026-11-08T07:00:00+00:00", "niche": "geography", "topics": rows, "explore": []})


def test_every_page_has_the_menu_and_the_machines_state_in_short(store):
    _tick(store.channel.slug, "waiting: YouTube channels quota is used up for today")
    for p in ("dashboard", "content", "production", "topics", "system"):
        text = view.page(NOW, {"p": p})
        assert 'class="side"' in text and "?p=topics" in text and "কোটা" in text and "১৩:৫০" in text


def test_an_unknown_page_falls_back_to_the_dashboard(store):
    assert 'aria-current="page" href="?p=dashboard' in view.page(NOW, {"p": "../../etc"})


def test_a_tick_that_never_ran_is_said_plainly(store):
    assert "চেক হয়নি" in view.page(NOW)


def test_the_dashboard_shows_the_channels_own_numbers_or_a_dash_before_they_arrive(store):
    assert "সাবস্ক্রাইবার" in view.page(NOW) and "—" in view.page(NOW)
    jsonio.write(store.channel.data / "stats.json", {"at": "2026-11-08T06:00:00+00:00", "subscribers": 12345, "views": 987654, "videos": 7})
    text = view.page(NOW)
    assert "১২,৩৪৫" in text and "৯,৮৭,৬৫৪" in text  # grouped the way Bangladesh writes numbers


def test_a_film_in_making_shows_every_step_with_what_each_finished_step_found(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    store.mark(p, "evidence", facts=41, sources=9)
    store.mark(p, "script", attempts=2, cut=1, title="Why <Ships> Avoid Suez")
    text = view.page(NOW, {"p": "production"})
    assert "Why &lt;Ships&gt; Avoid Suez" in text
    assert "৪১টা তথ্য" in text and "৯টা উৎস" in text
    assert text.count('class="step done"') == 2 and text.count('class="step now"') == 1
    assert "Why &lt;Ships&gt; Avoid Suez" in view.page(NOW)  # the dashboard shows it too


def test_a_failing_step_shows_the_error_and_when_it_tries_again(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    p.status, p.note, p.retry_after = "working", "voice failed: 429 Too Many Requests", "2026-11-08T08:30:00+00:00"
    store.save(p)
    text = view.page(NOW, {"p": "production"})
    assert "voice failed: 429" in text and "১৪:৩০" in text


def test_render_shows_how_much_of_the_film_is_drawn(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    for s in ("evidence", "script", "voice", "shots", "assets"):
        store.mark(p, s)
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"seconds": 300.0, "shots": []})  # 9024 frames: 6 chunks
    (wd / "render").mkdir()
    for n in (0, 1800):
        (wd / "render" / f"{n:07d}.mp4").write_bytes(b"x")
    (wd / "render" / "0003600.part.mp4").write_bytes(b"x")  # half drawn: does not count
    assert "২/৬ অংশ" in view.page(NOW, {"p": "production"})


def test_the_topics_page_shows_each_subjects_measurements(store):
    _topics(store, [{"name": "Suez <Canal>", "angle": "why ships turn back", "score": 8.2, "why": "3 channels broke out",
                     "broke_out": 3, "best_ratio": 6.2, "demand": 210000, "crowd": 0.04, "days_since": 40}])
    text = view.page(NOW, {"p": "topics"})
    assert "Suez &lt;Canal&gt;" in text and "why ships turn back" in text and "3 channels broke out" in text
    assert "২,১০,০০০" in text and "৬.২×" in text


def test_subjects_already_made_are_not_listed_as_next(store):
    store.create("suez-canal", {**TOPIC, "name": "Suez Canal"}, "Suez Canal")
    _topics(store, [{"name": "Suez Canal", "score": 8, "why": "w"}, {"name": "Panama Canal", "score": 7, "why": "w"}])
    table = view.page(NOW, {"p": "topics"}).split("<table")[1]
    assert "Panama Canal" in table and "Suez Canal" not in table


def test_the_content_page_lists_every_film_with_its_status(store):
    store.create("a-film", TOPIC, "First Film")
    b = store.create("b-film", TOPIC, "Second Film")
    b.status, b.note = "dropped", "map wrong"
    store.save(b)
    text = view.page(NOW, {"p": "content"})
    assert "First Film" in text and "Second Film" in text and "তৈরি হচ্ছে" in text and "বাদ" in text and "map wrong" in text


def test_the_system_page_shows_the_free_credit_left_and_the_last_decision(store):
    _tick(store.channel.slug, "waiting: YouTube channels quota is used up for today")
    text = view.page(NOW, {"p": "system"})
    assert "Modal" in text and "Cloudflare" in text and "YouTube channels quota is used up" in text


def test_a_fault_reads_as_one_short_line_with_its_details_folded_away(store):
    """The owner saw walls of rule text and took the studio for broken (11 Nov 2026)."""
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    p.status, p.note, p.retry_after = "working", "shots: the shot plan breaks the variety rules: " + "minute 2 has 12 scenes; " * 20, "2026-11-08T08:30:00+00:00"
    store.save(p)
    text = view.page(NOW, {"p": "production"})
    assert "<details" in text and "দৃশ্য পরিকল্পনা" in text and "১৪:৩০" in text
    summary = text.split("<summary>")[1].split("</summary>")[0]
    assert "minute" not in summary


def test_a_film_trying_again_says_so_plainly(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    p.status, p.note = "working", "trying again (last time: shots: the shot plan breaks the variety rules: x)"
    store.save(p)
    summary = view.page(NOW, {"p": "production"}).split("<summary>")[1].split("</summary>")[0]
    assert "আবার চেষ্টা চলছে" in summary


# --- the agency page (16 Nov 2026; the owner: "present complex information in plain language") ------------------------

REPORT = {"at": "2026-11-08T07:00:00+00:00", "health": "early", "failed": [],
          "unavailable": ["impressions and click rate: the reach reports have not covered these films yet"],
          "videos": [{"id": "v1", "title": "Why BYD Terrifies", "views": 41, "avg_percent": 31.3, "kept_at_30s": 0.74, "subs_gained": 2,
                      "impressions": None, "ctr": None, "age_days": 3.0,
                      "findings": [{"code": "too_early", "confidence": "low", "change": "", "evidence": "41 views in 3.0 days", "hypothesis": "h"},
                                   {"code": "weak_opening", "confidence": "low", "change": "opening", "evidence": "52% at 0:30", "hypothesis": "h"}]}],
          "monetization": {"subscribers": 2, "watch_hours_12m": 2.2, "short_views_90d": 0, "uploads_90d": 3,
                           "tiers": [{"name": "fan funding", "met": False, "percent": 0.1, "parts": {"subscribers": 0.4, "watch": 0.1, "uploads": 100.0}},
                                     {"name": "full", "met": False, "percent": 0.1, "parts": {"subscribers": 0.2, "watch": 0.1}}]},
          "community": {"comments": 0, "questions": [], "drafts": []}, "lessons": []}


def test_the_agency_page_says_in_plain_words_how_the_channel_is_doing_and_what_is_not_known(store):
    jsonio.write(store.channel.data / "agency" / "report.json", REPORT)
    text = view.page(NOW, {"p": "agency"})
    assert "?p=agency" in text and "Why BYD Terrifies" in text
    assert "এখনো খুব কম" in text  # too early: said before anything is concluded
    assert "শুরুর" in text  # the opening, as a hint
    assert "পার্টনার প্রোগ্রাম" in text and "তারিখ" not in text  # progress, never a date
    assert "ইমপ্রেশন" in text  # what YouTube has not given yet is named


def test_before_the_agency_has_run_the_page_says_so(store):
    assert "এখনো চলেনি" in view.page(NOW, {"p": "agency"})


def test_the_agency_page_shows_the_calendar_the_market_the_experiments_and_the_business_view(store):
    jsonio.write(store.channel.data / "agency" / "report.json", {**REPORT,
        "strategy": {"pillars": [{"name": "Money systems", "promise": "how money works", "keywords": []}],
                     "series": [{"name": "Currencies under pressure", "pillar": "Money systems", "idea": "one currency a film"}],
                     "calendar": [{"at": "2026-11-20T15:00", "subject": "Japanese yen carry trade", "pillar": "Money systems", "why": "2 channels broke out"}]},
        "market": {"channels": 300, "breakouts": 412, "formats": {"breakouts": {"question": 0.1, "starts_how_why": 0.4, "number": 0.3, "median_length": 52},
                                                                   "others": {"question": 0.1, "starts_how_why": 0.2, "number": 0.3, "median_length": 55}},
                   "phrases": [["rise and", 12]], "questions": ["why is the dollar falling"], "changes": {}, "unavailable": []},
        "experiments": [{"id": "e1", "video": "v1", "kind": "title", "hypothesis": "h", "variants": ["A", "B"], "status": "awaiting the owner's approval"}],
        "business": {"ready": False, "why": "not yet: 3 subscribers", "categories": [{"kind": "budgeting apps", "fit": 4}], "disclosure": ["Tick paid promotion"]}})
    text = view.page(NOW, {"p": "agency"})
    assert "Japanese yen carry trade" in text and "Money systems" in text and "Currencies under pressure" in text
    assert "why is the dollar falling" in text and "৩০০" in text
    assert "অনুমোদন" in text and "budgeting apps" in text and "এখনো নয়" in text


def test_a_film_on_youtube_only_is_linked_from_the_dashboard(store):
    """No film on the server and none in Drive (the owner, 16 Nov 2026): the dashboard links its YouTube upload."""
    from studio.dashboard import view
    from conftest import TOPIC
    p = store.create("a-film", TOPIC, "T")
    store.mark(p, "upload", video_id="LONG1abc", at="2026-11-16T00:00:00+00:00", extras={})
    assert "https://youtu.be/LONG1abc" in view._approval(store, p)
