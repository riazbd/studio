from datetime import datetime, timedelta, timezone

from studio.core import jsonio, runtime
from studio.discovery import topics
from studio.providers import llm, wikipedia, youtube_public

NOW = datetime(2026, 11, 7, tzinfo=timezone.utc)


def vid(title, views, days=30, seconds=600):
    return {"title": title, "views": views, "seconds": seconds, "published": NOW - timedelta(days=days)}


def subject(**kw):
    base = {"name": "Suez Canal", "demand": 100_000, "broke_out": 3, "best_ratio": 7.0, "days_since": 400, "crowd": 0.0, "fit": 1.0}
    return {**base, **kw}


def test_a_breakout_is_measured_against_its_own_channel_not_against_the_world():
    small = [vid("a", 100), vid("b", 100), vid("c", 100), vid("big for them", 900)]
    large = [vid("d", 900_000), vid("e", 1_000_000), vid("f", 1_100_000)]
    assert [v["title"] for v in topics.breakouts(small)] == ["big for them"]
    assert topics.breakouts(large) == []


def test_shorts_neither_break_out_nor_set_the_channels_median():
    vids = [vid("short", 90_000, seconds=40)] + [vid(t, 100) for t in "abc"] + [vid("real", 500)]
    assert [v["title"] for v in topics.breakouts(vids)] == ["real"]


def test_a_channel_with_too_few_videos_says_nothing():
    assert topics.breakouts([vid("a", 10), vid("b", 9000)]) == []


def test_the_score_rises_with_demand_repeatability_freshness_and_fit():
    base = topics.gap(subject(demand=10_000, broke_out=1, days_since=30, fit=.5))
    assert topics.gap(subject(demand=1_000_000, broke_out=1, days_since=30, fit=.5)) > base
    assert topics.gap(subject(demand=10_000, broke_out=3, days_since=30, fit=.5)) > base
    assert topics.gap(subject(demand=10_000, broke_out=1, days_since=300, fit=.5)) > base
    assert topics.gap(subject(demand=10_000, broke_out=1, days_since=30, fit=1)) > base


def test_a_crowded_subject_pays_for_it():
    assert topics.gap(subject(crowd=.3)) < topics.gap(subject(crowd=0))


def test_nothing_nobody_looks_up_or_nobody_watched_scores_above_nothing():
    assert topics.gap(subject(demand=0)) <= 0
    assert topics.gap(subject(broke_out=0)) <= 0


def test_the_reason_can_be_read_and_names_the_evidence():
    why = topics.reason(subject())
    assert "3 channels" in why and "7.0x" in why and "100,000" in why and "400 days" in why


def test_sensitive_subjects_are_out_before_any_scoring():
    for flag in ("war", "casualties", "partisan", "living_person", "crime"):
        assert not topics.allowed({flag: True})
    assert topics.allowed({k: False for k in topics.SENSITIVE})
    assert not topics.allowed({})  # a model that did not answer has not cleared anything


def ranked(*names):
    return [{"name": n, "score": 9 - i, "why": "w", "explore": False} for i, n in enumerate(names)]


def test_four_in_five_take_the_best_subject_not_yet_made():
    assert topics.pick(ranked("a", "b", "c"), made=["a"], explore=[])["name"] == "b"


def test_every_fifth_goes_exploring_when_there_is_somewhere_to_go():
    far = [{"name": "far", "score": 1, "why": "w", "explore": True}]
    assert topics.pick(ranked("a"), made=["x", "y", "z", "w"], explore=far)["name"] == "far"
    assert topics.pick(ranked("a"), made=["x", "y", "z"], explore=far)["name"] == "a"
    assert topics.pick(ranked("a"), made=["x", "y", "z", "w"], explore=[])["name"] == "a"


def test_with_nothing_left_it_makes_nothing_rather_than_inventing_a_topic():
    assert topics.pick([], made=[], explore=[]) is None
    assert topics.pick([], made=[], explore=ranked("one channel"))["name"] == "one channel"  # better than making nothing
    assert topics.pick(ranked("a"), made=["a"], explore=[]) is None


def fake_world(monkeypatch, groups):
    uploads = {"c1": [vid("Why Suez matters", 9000, days=250)] + [vid(f"x{i}", 100) for i in range(4)],
               "c2": [vid("The Suez problem", 8000, days=200)] + [vid(f"y{i}", 100) for i in range(4)],
               "c3": [vid(f"z{i}", 100) for i in range(5)] + [vid("How a war began", 7000)]}
    monkeypatch.setattr(youtube_public, "search_channels", lambda q, after, order="date": {"c1", "c2", "c3"})
    monkeypatch.setattr(youtube_public, "channels", lambda ids: [{"id": i, "created": NOW - timedelta(days=999), "uploads": i} for i in ids])
    monkeypatch.setattr(youtube_public, "deep_uploads", lambda ch: uploads[ch])
    monkeypatch.setattr(wikipedia, "monthly_views", lambda title, now: 50_000)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: groups)


class Niche:
    name = "geography"
    queries = ("one query",)


GROUPS = {"subjects": [
    {"name": "Suez Canal", "wikipedia": "Suez Canal", "titles": ["Why Suez matters", "The Suez problem"], "fit": .9, "war": False, "casualties": False, "partisan": False, "living_person": False, "crime": False, "advice": False},
    {"name": "A war", "wikipedia": "A war", "titles": ["How a war began"], "fit": .9, "war": True, "casualties": True, "partisan": False, "living_person": False, "crime": False, "advice": False}]}


def test_a_run_ranks_real_subjects_and_leaves_out_the_sensitive_ones(monkeypatch):
    fake_world(monkeypatch, GROUPS)
    got = topics.run("why-here", Niche, now=NOW)
    assert [t["name"] for t in got["topics"]] == ["Suez Canal"]
    t = got["topics"][0]
    assert t["score"] > 0 and "2 channels" in t["why"]
    assert got["left_out"] == ["A war"]


def test_the_shared_question_behind_the_breakouts_is_kept_as_the_angle(monkeypatch):
    fake_world(monkeypatch, {"subjects": [{**GROUPS["subjects"][0], "angle": "why it matters so much"}]})
    assert topics.run("why-here", Niche, now=NOW)["topics"][0]["angle"] == "why it matters so much"


def test_a_run_keeps_no_other_channels_ids_or_titles_in_what_it_saves(monkeypatch):
    fake_world(monkeypatch, GROUPS)
    topics.run("why-here", Niche, now=NOW)
    saved = (runtime.cfg().data_dir / "channels" / "why-here" / "topics.json").read_text(encoding="utf-8")
    assert "c1" not in saved and "Why Suez matters" not in saved
    assert jsonio.read(runtime.cfg().data_dir / "channels" / "why-here" / "topics.json", {})["topics"][0]["name"] == "Suez Canal"


def test_a_title_the_model_made_up_counts_for_nothing(monkeypatch):
    made_up = {"subjects": [{**GROUPS["subjects"][0], "titles": ["A title nobody wrote"]}]}
    fake_world(monkeypatch, made_up)
    assert topics.run("why-here", Niche, now=NOW)["topics"] == []


def test_personal_financial_advice_is_never_a_topic():
    """YouTube does not monetize AI voices giving financial guidance or investment tips (Partner Program policy, 2026)."""
    clean = {k: False for k in topics.SENSITIVE}
    assert topics.allowed(clean) and not topics.allowed({**clean, "advice": True})
    assert "advice" in topics.PROMPT


def test_a_subject_that_pulls_clicks_by_itself_ranks_higher_than_the_same_subject_that_does_not(monkeypatch):
    """The thumbnail research: a known face, brand or place is what wins the click, more than any design."""
    strong = {**GROUPS["subjects"][0], "pull": 1.0}
    fake_world(monkeypatch, {"subjects": [strong]})
    high = topics.run("why-here", Niche, now=NOW)["topics"][0]["score"]
    for f in (runtime.cfg().data_dir / "discovery").glob("groups-*.json"):
        f.unlink()  # a day's answers are kept; this is another answer
    fake_world(monkeypatch, {"subjects": [{**strong, "pull": 0.0}]})
    low = topics.run("why-here", Niche, now=NOW)["topics"][0]["score"]
    assert high > low > 0 and abs(low / high - 0.6) < 0.01


def test_every_breakout_is_grouped_best_first_not_only_the_first_400_by_alphabet(monkeypatch):
    """14 Nov 2026: 1,707 breakouts, but only the first 400 by alphabet went to the model in one call; four subjects came
    back and the line stood idle. Every breakout now goes, the strongest first, a batch a call."""
    monkeypatch.setattr(topics, "BATCH", 10)
    n = 25
    uploads = {f"c{i}": [vid(f"Title {i:04d}", 1000 + i)] + [vid(f"o{i}-{k}", 100) for k in range(4)] for i in range(n)}
    monkeypatch.setattr(youtube_public, "search_channels", lambda q, after, order="viewCount": set(uploads))
    monkeypatch.setattr(youtube_public, "deep_uploads", lambda ch: uploads[ch])
    monkeypatch.setattr(wikipedia, "monthly_views", lambda title, now: 50_000)
    seen = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: seen.append(prompt.split("Titles:\n", 1)[1].splitlines()) or {"subjects": []})
    topics.run("why-here", Niche, now=NOW)
    assert len(seen) == 3 and sum(map(len, seen)) == n
    assert seen[0][0] == f"Title {n - 1:04d}"  # the biggest breakout first


def test_one_subject_found_in_two_batches_is_one_subject_with_both_channels(monkeypatch):
    fake_world(monkeypatch, {})
    halves = iter([{"subjects": [{**GROUPS["subjects"][0], "titles": ["Why Suez matters"]}]},
                   {"subjects": [{**GROUPS["subjects"][0], "name": "The Suez Canal", "titles": ["The Suez problem"]}]}])
    monkeypatch.setattr(topics, "BATCH", 1)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: next(halves, {"subjects": []}))
    got = topics.run("why-here", Niche, now=NOW)["topics"]
    assert len(got) == 1 and got[0]["broke_out"] == 2


def test_a_subject_sensitive_in_any_batch_stays_out(monkeypatch):
    fake_world(monkeypatch, {})
    halves = iter([{"subjects": [{**GROUPS["subjects"][0], "titles": ["Why Suez matters"]}]},
                   {"subjects": [{**GROUPS["subjects"][0], "titles": ["The Suez problem"], "partisan": True}]}])
    monkeypatch.setattr(topics, "BATCH", 1)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: next(halves, {"subjects": []}))
    got = topics.run("why-here", Niche, now=NOW)
    assert got["topics"] == [] and got["explore"] == []


def test_a_title_the_model_copied_with_its_spacing_or_case_changed_still_counts(monkeypatch):
    fake_world(monkeypatch, {"subjects": [{**GROUPS["subjects"][0], "titles": ["why  suez Matters ", "The Suez problem"]}]})
    assert topics.run("why-here", Niche, now=NOW)["topics"][0]["broke_out"] == 2


def test_a_subject_already_made_under_another_name_is_not_made_again():
    """14 Nov 2026: "US National Debt and Currency" came up after "US National Debt" was made; both are one article."""
    ranked = [{"name": "US National Debt and Currency", "wikipedia": "National debt of the United States"}, {"name": "Costco", "wikipedia": "Costco"}]
    made = [{"name": "US National Debt", "wikipedia": "National debt of the United States"}]
    assert topics.pick(ranked, made=made, explore=[])["name"] == "Costco"


def test_a_subject_whose_name_holds_one_already_made_is_the_same_subject():
    """14 Nov 2026's list: "US National Debt and Treasury Bonds" (another article) after "US National Debt" was made."""
    ranked = [{"name": "US National Debt and Treasury Bonds", "wikipedia": "United States public debt"},
              {"name": "The National Debt of the US", "wikipedia": "x"}, {"name": "Costco", "wikipedia": "Costco"}]
    made = [{"name": "US National Debt", "wikipedia": "National debt of the United States"}]
    assert topics.pick(ranked, made=made, explore=[])["name"] == "Costco"
    assert topics.pick([{"name": "Apple Pay", "wikipedia": "Apple Pay"}], made=[{"name": "Apple", "wikipedia": "Apple Inc."}], explore=[])  # one word is not a subject


def test_a_mystery_from_viewers_own_lives_ranks_above_a_distant_one(monkeypatch):
    """16 Nov 2026: our BlackRock, US debt and BYD lost half their viewers in 90 seconds; Modern MBA's buffets and gyms
    are things viewers have noticed themselves. The model says how much a subject touches viewers' own lives."""
    assert "everyday" in topics.PROMPT and "buy, pay for, use or see every day" in topics.PROMPT
    near = {**GROUPS["subjects"][0], "everyday": 1.0}
    fake_world(monkeypatch, {"subjects": [near]})
    high = topics.run("why-here", Niche, now=NOW)["topics"][0]["score"]
    for f in (runtime.cfg().data_dir / "discovery").glob("groups-*.json"):
        f.unlink()
    fake_world(monkeypatch, {"subjects": [{**near, "everyday": 0.0}]})
    low = topics.run("why-here", Niche, now=NOW)["topics"][0]["score"]
    assert high > low > 0 and abs(low / high - 0.5) < 0.01
