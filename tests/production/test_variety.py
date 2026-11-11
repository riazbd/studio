"""Variety, enforced by code (the owner, 10 Nov 2026: a risk is solved by code). YouTube penalises films that are one
template repeated; each film must mix its kinds, and never sit on one picture."""
import pytest

from studio.core.errors import CheckFailed
from studio.production import variety


def st(kind, a, b, **kw):
    return {"kind": kind, "start": a, "end": b, "overlays": [], **kw}


BARS3 = {"title": "t", "unit": "%", "bars": [{"label": "a", "value": 3}, {"label": "b", "value": 2}, {"label": "c", "value": 1}]}


def test_the_same_kind_twice_in_a_row_is_reported():
    got = variety.problems([st("map", 0, 4, places=["A"]), st("map", 4, 8, places=["B"]), st("title", 8, 12, text="x")], 12)
    assert any("map" in p and "in a row" in p for p in got)


def test_one_kind_over_a_quarter_of_the_film_is_reported_once_the_film_is_a_minute_long():
    states = [st(k, i * 4.0, i * 4.0 + 4) for i, k in enumerate(["counter", "title", "counter", "map", "counter", "bars"] * 3)]  # 72 s, counter half
    assert any("counter" in p and "50%" in p for p in variety.problems(states, 72))
    assert not any("%" in p for p in variety.problems(states[:5], 20))


def test_a_full_minute_needs_four_kinds_and_a_short_film_is_not_judged_per_minute():
    kinds = ["map", "title", "counter"] * 7
    long = [st(k, i * 3.0, i * 3.0 + 3) for i, k in enumerate(kinds)]  # 63 s, three kinds
    assert any("kinds" in p and "minute" in p for p in variety.problems(long, 63))
    short = [st(k, i * 3.0, i * 3.0 + 3) for i, k in enumerate(kinds[:15])]  # 45 s
    assert not any("minute" in p for p in variety.problems(short, 45))


def test_a_hold_over_eight_seconds_is_reported():
    assert any("holds" in p for p in variety.problems([st("map", 0, 9, places=["A"]), st("title", 9, 12, text="x")], 12))


def test_fix_converts_a_repeat_where_the_data_allows():
    got = variety.fix([st("bars", 0, 4, **BARS3), st("bars", 4, 8, **BARS3), st("title", 8, 12, text="x")])
    assert [s["kind"] for s in got] == ["bars", "ranking", "title"] and got[1]["items"] == BARS3["bars"]
    two = {"title": "t", "unit": "%", "bars": [{"label": "a", "value": 3}, {"label": "b", "value": 2}]}
    got = variety.fix([st("bars", 0, 4, **two), st("bars", 4, 8, **two)])
    assert [s["kind"] for s in got] == ["bars", "counter"] and got[1]["value"] == 2
    tl = {"events": [{"date": "1990", "text": "joined", "at": 1}, {"date": "1992", "text": "left", "at": 6}]}
    got = variety.fix([st("timeline", 0, 4, **tl), st("timeline", 4, 8, **tl)])
    assert got[1]["kind"] == "versus" and got[1]["left"]["name"] == "1990"


def test_fix_joins_a_repeat_it_cannot_convert_and_never_loops():
    got = variety.fix([st("title", 0, 4, text="a"), st("title", 4, 6, text="b"), st("title", 6, 9, text="c")])
    assert len(got) == 1 and got[0]["end"] == 9


def test_layouts_never_repeat_for_one_kind_in_a_row():
    states = [st("bars", 0, 4, **BARS3), st("map", 4, 8), st("bars", 8, 12, **BARS3), st("title", 12, 16), st("bars", 16, 20, **BARS3)]
    variety.layouts(states)
    assert [s["layout"] for s in states if s["kind"] == "bars"] == [0, 1, 2]


def test_what_code_cannot_fix_never_stops_the_film():
    """The owner, 11 Nov 2026: the code makes the video by the rules; nothing after it refuses the plan."""
    plan = [st(k, i * 3.0, i * 3.0 + 3) for i, k in enumerate(["map", "title", "portrait"] * 7)]
    assert variety.settle(plan, 63)


def test_a_counter_made_from_bars_keeps_its_currency_in_front():
    two = {"title": "t", "unit": "$bn", "bars": [{"label": "a", "value": 3}, {"label": "b", "value": 2}]}
    assert variety.fix([st("bars", 0, 4, **two), st("bars", 4, 8, **two)])[1]["number"] == "$2bn"


def test_a_long_hold_is_cut_and_its_second_half_goes_back_to_the_storys_place():
    """Review, 10 Nov 2026: only repeats were fixed by code, so a beat dropped by its check left a long hold that held
    the film. The story's place is always there to draw."""
    got = variety.fix([st("title", 0, 12, text="x")], place="London")
    assert [(s["kind"], s["start"], s["end"]) for s in got] == [("title", 0, 6.0), ("map", 6.0, 12)] and got[1]["places"] == ["London"]


def test_a_hold_twice_too_long_alternates_with_the_place():
    got = variety.fix([st("counter", 0, 14, value=3)], place="London")
    assert [s["kind"] for s in got] == ["counter", "map", "counter"] and all(s["end"] - s["start"] <= variety.LONGEST for s in got)


def test_a_long_hold_is_left_to_the_planner_when_cutting_would_put_a_map_beside_a_map():
    for states, place in (([st("title", 0, 12, text="x"), st("map", 12, 15, places=["A"])], "London"), ([st("title", 0, 12, text="x")], ""),
                          ([st("map", 0, 12, places=["A"])], "London")):
        assert [s["end"] - s["start"] for s in variety.fix(states, place=place)][0] == 12


def test_a_cut_timeline_keeps_its_events_inside_what_is_left():
    got = variety.fix([st("timeline", 0, 12, events=[{"date": "1990", "text": "a", "at": 1.0}, {"date": "1991", "text": "b", "at": 5.0},
                                                     {"date": "1992", "text": "c", "at": 10.0}])], place="London")
    t = got[0]
    assert all(t["start"] <= e["at"] <= t["end"] - 0.5 for e in t["events"]) and [e["at"] for e in t["events"]] == sorted(e["at"] for e in t["events"])


def test_the_place_is_not_drawn_again_within_half_a_minute_of_its_last_map():
    """The tenth pilot showed one London map at 0 s, 41 s and 50 s: twice as the filler of a long hold."""
    got = variety.fix([st("title", 0, 10, text="x"), st("counter", 10, 13, value=3), st("bars", 13, 23, **{**BARS3, "bars": BARS3["bars"][:2]})], place="London")
    maps = [s for s in got if s["kind"] == "map"]
    assert len(maps) == 1 and maps[0]["start"] == 5.0


def test_a_minute_with_too_few_scenes_is_reported():
    """Fewer than SCENES_PER_MINUTE (ten, what scenes of at most six seconds make) is reported for the planner."""
    slow = [st(k, i * 7.5, i * 7.5 + 7.5) for i, k in enumerate(["map", "title", "counter", "bars", "icons", "flow", "line", "versus"])]
    assert any("scenes" in p and "minute 1" in p for p in variety.problems(slow, 60))
    quick = [st(k, i * 4.6, i * 4.6 + 4.6) for i, k in enumerate(["map", "title", "counter", "bars", "icons", "flow", "line", "versus", "document", "ranking", "map", "title", "counter"])]
    assert not any("scenes" in p for p in variety.problems(quick, 60))


def test_a_long_hold_is_cut_with_what_the_film_offers_for_those_seconds_before_its_place():
    """The lab pilot of 10 Nov 2026 was held: the words judge dropped two wrong scenes, a counter carried on for 12.9 s,
    and London had been drawn 20 s before. A film has more to show than its place: its photographs, its sources."""
    asked = []

    def fill(a, b, around):
        asked.append((a, b, len(around)))
        return {"kind": "document", "fact": "E1", "mark": "m", "quote": "q m", "source": "BBC"}
    got = variety.fix([st("map", 0, 3, places=["London"]), st("counter", 3, 14, value=3)], place="London", fill=fill)
    assert [(s["kind"], s["start"], s["end"]) for s in got] == [("map", 0, 3), ("counter", 3, 8.5), ("document", 8.5, 14)]
    assert asked == [(8.5, 14, 2)] and got[2]["overlays"] == [] and not got[2]["dissolve"]


def test_with_nothing_to_offer_the_place_is_drawn_and_with_neither_the_hold_stays_for_the_planner():
    nothing = lambda a, b, around: None  # noqa: E731
    got = variety.fix([st("title", 0, 12, text="x")], place="London", fill=nothing)
    assert [s["kind"] for s in got] == ["title", "map"]
    got = variety.fix([st("map", 0, 3, places=["London"]), st("counter", 3, 16, value=3)], place="London", fill=nothing)
    assert [s["end"] - s["start"] for s in got] == [3, 13]


def test_a_hold_three_times_too_long_gets_a_different_filler_each_time():
    shown = iter([{"kind": "picture", "picture": "P1"}, {"kind": "document", "fact": "E1", "mark": "m", "quote": "m", "source": "s"}])
    got = variety.fix([st("counter", 0, 30, value=3)], place="", fill=lambda a, b, around: next(shown, None))
    assert [s["kind"] for s in got] == ["counter", "picture", "counter", "document", "counter"] and all(s["end"] - s["start"] <= variety.LONGEST for s in got)


def test_the_pace_is_the_top_channels_a_cut_every_four_to_five_seconds():
    """They cut 13 to 15 times a minute (measured 10 Nov 2026). The lab pilot held drawn scenes 7 to 8 s and they
    measured 20 to 33% moving against the channels' 75%."""
    twelve = [st(k, i * 5.0, i * 5.0 + 5) for i, k in enumerate(["map", "title", "counter", "bars", "icons", "flow", "line", "versus", "document", "ranking", "map", "title"])]
    assert not any("minute 1 has" in p for p in variety.problems(twelve, 60))  # twelve a minute is the pace; no hold past 6 s is the rule
    assert any("holds 6.5s" in p for p in variety.problems([st("title", 0, 6.5, text="x"), st("map", 6.5, 9, places=["A"])], 9))
    assert not variety.problems([st("title", 0, 6.0, text="x"), st("map", 6, 9, places=["A"])], 9)


def test_a_long_map_is_cut_with_what_the_film_offers_and_comes_back_landed():
    """The lab plan of 10 Nov 2026 opened on a 12 s map and was held: a map was never cut, so nothing could break it."""
    doc = {"kind": "document", "fact": "E1", "mark": "m", "quote": "m", "source": "s"}
    got = variety.fix([st("map", 0, 15, places=["London"])], place="London", fill=lambda a, b, around: dict(doc))
    assert [s["kind"] for s in got] == ["map", "document", "map"] and got[2]["again"] and not got[0].get("again")
    assert variety.fix([st("map", 0, 15, places=["London"])], place="London", fill=lambda a, b, around: None)[0]["end"] == 15  # never a map beside a map


def test_the_parts_of_a_cut_scene_never_share_their_elements():
    """A lab plan's bars cut around a photograph arrived at 13.7 s in a part that ended at 9.6 s: both parts held the same
    list, and timing the second moved the first (10 Nov 2026)."""
    bars = {**BARS3, "bars": [{"label": "a", "value": 3, "at": 1.0}, {"label": "b", "value": 2, "at": 9.5}]}
    doc = {"kind": "document", "fact": "E1", "mark": "m", "quote": "m", "source": "s"}
    got = variety.fix([st("bars", 0, 13, **bars)], place="", fill=lambda a, b, around: dict(doc))
    first, last = got[0], got[-1]
    assert first["bars"] is not last["bars"] and all(first["start"] <= x["at"] <= first["end"] for x in first["bars"])


def test_a_kind_over_its_share_gives_its_longest_scenes_to_what_the_film_offers():
    """The Argentina pilot was held: icons filled 36% of its minute after three plans (11 Nov 2026)."""
    kinds = ["icons", "map", "icons", "counter", "icons", "title", "icons", "bars", "icons", "flow", "icons", "versus", "icons", "line"]
    states = [st(k, round(i * 4.6, 3), round(i * 4.6 + 4.6, 3), places=["X"]) for i, k in enumerate(kinds)]
    def offered(a, b, around):  # the film's photographs while they last, then its sources, as scenes.filler gives them
        used = sum(1 for x in around if x["kind"] == "picture")
        return {"kind": "picture", "picture": f"P{used}"} if used < 2 else {"kind": "document", "fact": "E1", "mark": "m", "quote": "m", "source": "s"}
    got = variety.fix(states, place="", fill=offered)
    icons = sum(s["end"] - s["start"] for s in got if s["kind"] == "icons")
    assert icons / 64.4 <= variety.MAX_SHARE and not any(a["kind"] == b["kind"] for a, b in zip(got, got[1:]))
    assert not variety.problems(got, 64.4)


def test_a_near_miss_and_a_real_break_both_go_on():
    """The Argentina pilot was held for a 6.4 s quote and counters at 28% after three plans (11 Nov 2026): no viewer is
    served by holding a film for that. The planner is still asked for the strict limits."""
    kinds = ["counter", "map", "counter", "title", "counter", "bars", "document", "flow", "icons", "versus", "line", "ranking", "icons", "timeline"]
    ok = [st(k, round(i * 4.6, 3), round(i * 4.6 + 4.6, 3), places=["X"], value=1) for i, k in enumerate(kinds)]
    ok[6]["end"] = ok[7]["start"] = round(ok[6]["start"] + 6.4, 3)  # a 6.4 s quote
    ok[0]["end"] = ok[1]["start"] = 5.6  # counters at about 28%
    assert variety.problems(ok, 64.4)  # still a broken rule for the planner
    variety.settle(ok, 64.4)  # but not a held film
    bad = [dict(s) for s in ok]
    bad[6]["end"] = bad[7]["start"] = round(bad[6]["start"] + 9.0, 3)
    assert variety.settle(bad, 64.4)  # cut by code where it can be, never a stopped film


# 11 Nov 2026: the planner gave 17-19 beats a minute, but the truth checks and the joining of alike neighbours left 11-12,
# and every full-length film failed "13 scenes in every minute", try after try. Code fills the count, as it cuts a hold.

def _photo(a, b, around):
    return {"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg"}


def test_a_minute_short_of_scenes_is_filled_with_the_films_own_material(monkeypatch):
    monkeypatch.setattr(variety, "SCENES_PER_MINUTE", 13)  # the mechanism, at a count above what the holds give
    cycle = ["bars", "map", "line", "ranking", "timeline"]
    states = [st(cycle[i % 5], i * 6.0, i * 6.0 + 6, **(BARS3 if cycle[i % 5] == "bars" else {})) for i in range(11)]  # 10 a minute
    assert any("minute 1 has" in x for x in variety.problems(states, 66))
    out = variety.fix(states, "", _photo)
    assert not any("minute 1 has" in x for x in variety.problems(out, 66))
    assert not any(variety._repeat(a, b) for a, b in zip(out, out[1:]))
    assert out[0]["start"] == 0 and out[-1]["end"] == 66 and all(a["end"] == b["start"] for a, b in zip(out, out[1:]))
    assert min(s["end"] - s["start"] for s in out) >= variety.SHORTEST


def test_with_nothing_of_its_own_to_show_a_short_minute_is_left_for_the_planner(monkeypatch):
    monkeypatch.setattr(variety, "SCENES_PER_MINUTE", 13)  # the mechanism, at a count above what the holds give
    cycle = ["bars", "line", "ranking", "timeline"]
    states = [st(cycle[i % 4], i * 6.0, i * 6.0 + 6, **(BARS3 if cycle[i % 4] == "bars" else {})) for i in range(11)]
    out = variety.fix(states, "", None)
    assert any("minute 1 has" in x for x in variety.problems(out, 66))


def test_a_film_whose_scenes_never_hold_past_six_seconds_has_the_pace_it_needs():
    """Ten a minute is what scenes of at most LONGEST make: the count asks for no more than the holds already do."""
    assert variety.SCENES_PER_MINUTE <= 60 / variety.LONGEST
