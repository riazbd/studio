"""The edit's rhythm (visuals v5, 15 Nov 2026): a scene holds as long as what it shows has something to say, and a long
hold is cut only with something the film has to show for those words. No count of scenes, kinds or shares decides
what is on screen; the old counts filled films with the place's map and repeated quotes (dry plan of the dollar)."""
import pytest

from studio.core.errors import CheckFailed
from studio.production import variety


def st(kind, a, b, **kw):
    return {"kind": kind, "start": a, "end": b, "overlays": [], **kw}


BARS3 = {"title": "t", "unit": "%", "bars": [{"label": "a", "value": 3}, {"label": "b", "value": 2}, {"label": "c", "value": 1}]}


def test_the_same_kind_twice_in_a_row_is_reported():
    got = variety.problems([st("map", 0, 4, places=["A"]), st("map", 4, 8, places=["B"]), st("title", 8, 12, text="x")], 12)
    assert any("map" in p and "in a row" in p for p in got)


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


def test_a_cut_timeline_keeps_its_events_inside_what_is_left():
    got = variety.fix([st("timeline", 0, 12, events=[{"date": "1990", "text": "a", "at": 1.0}, {"date": "1991", "text": "b", "at": 5.0},
                                                     {"date": "1992", "text": "c", "at": 10.0}])], place="London")
    t = got[0]
    assert all(t["start"] <= e["at"] <= t["end"] - 0.5 for e in t["events"]) and [e["at"] for e in t["events"]] == sorted(e["at"] for e in t["events"])


def test_the_parts_of_a_cut_scene_never_share_their_elements():
    """A lab plan's bars cut around a photograph arrived at 13.7 s in a part that ended at 9.6 s: both parts held the same
    list, and timing the second moved the first (10 Nov 2026)."""
    bars = {**BARS3, "bars": [{"label": "a", "value": 3, "at": 1.0}, {"label": "b", "value": 2, "at": 9.5}]}
    doc = {"kind": "document", "fact": "E1", "mark": "m", "quote": "m", "source": "s"}
    got = variety.fix([st("bars", 0, 24, **bars)], place="", fill=lambda a, b, around: dict(doc))
    first, last = got[0], got[-1]
    assert last["kind"] == "document" and all(first["start"] <= x["at"] <= first["end"] for x in first["bars"])


def _pic(n, a, b):
    return {"kind": "picture", "picture": f"P{n}", "image": f"assets/picture_{n:02d}.jpg", "start": a, "end": b, "overlays": []}


def test_two_different_photographs_in_a_row_are_a_cut_not_a_repeat():
    got = variety.problems([_pic(1, 0, 4), _pic(2, 4, 8)], 8.0)
    assert not any("in a row" in x for x in got)
    assert any("in a row" in x for x in variety.problems([_pic(1, 0, 4), _pic(1, 4, 8)], 8.0))


# --- visuals v5: how long a scene holds follows what it shows ------------------------------------------------------

def test_how_long_a_scene_may_hold_follows_what_it_shows():
    assert variety.hold(st("title", 0, 1, text="x")) < variety.hold(st("counter", 0, 1, value=3)) < variety.hold(_pic(1, 0, 1))
    late = st("bars", 0, 20, **{**BARS3, "bars": [{"label": "a", "value": 3, "at": 1.0}, {"label": "b", "value": 2, "at": 8.0}]})
    assert variety.hold(late) >= 8.0 + variety.SETTLE  # a chart still drawing is still saying something


def test_no_count_of_scenes_kinds_or_shares_is_asked_of_the_planner():
    """One photograph may carry three sentences: eight 7.5 s scenes in a minute, half of them photographs, is a film."""
    slow = [(_pic(i, i * 7.5, i * 7.5 + 7.5) if i % 2 == 0 else st(("map", "bars", "document", "timeline")[i // 2], i * 7.5, i * 7.5 + 7.5, places=["A"]))
            for i in range(8)]
    assert variety.problems(slow, 60) == []


def test_a_photograph_may_carry_several_sentences():
    assert [(s["start"], s["end"]) for s in variety.fix([_pic(1, 0, 11)], place="London")] == [(0, 11)]


def test_a_long_hold_is_cut_only_with_what_the_film_has_to_show_and_never_with_its_place():
    """The dollar's dry plan of 15 Nov 2026: the same orange map of the United States 18 times, as the filler of holds."""
    nothing = lambda a, b, around: None  # noqa: E731
    got = variety.fix([st("counter", 0, 22, value=3)], place="United States", fill=nothing)
    assert [s["kind"] for s in got] == ["counter"] and got[0]["end"] == 22
    got = variety.fix([st("counter", 0, 22, value=3)], place="United States", fill=lambda a, b, around: _pic(4, a, b))
    assert [s["kind"] for s in got][:2] == ["counter", "picture"] and not any(s["kind"] == "map" for s in got)


def test_a_photograph_held_past_its_time_gets_a_second_look_not_a_card():
    got = variety.fix([{**_pic(1, 0, 22), "frame": "full", "move": "push"}], place="London", fill=lambda a, b, around: None)
    assert [s["kind"] for s in got] == ["picture", "picture"] and {s["picture"] for s in got} == {"P1"}
    assert got[0]["move"] != got[1]["move"] and got[1].get("again") and all(s["end"] - s["start"] <= variety.hold(s) for s in got)


def test_one_photograph_is_never_cut_to_itself_more_than_once_in_a_row():
    """The dollar's replayed plan cut the same $500 note four times running and a nickel five: a jump cut to the same
    picture again and again (contact sheet, 15 Nov 2026). One second look, then the camera keeps moving on it."""
    got = variety.fix([{**_pic(1, 0, 50), "frame": "full", "move": "push"}], place="", fill=lambda a, b, around: None)
    assert len(got) == 2 and got[0]["picture"] == got[1]["picture"] == "P1" and got[-1]["end"] == 50


def test_a_counter_counts_from_its_first_second_never_an_empty_bar_waiting_for_its_number():
    """The dollar's replayed plan showed "CURRENCY IN CIRCULATION" over an empty bar for ten seconds (15 Nov 2026)."""
    got = variety.inside(st("counter", 10.0, 22.0, value=3, number="3%", at=19.5))
    assert got["at"] <= 10.0 + variety.COUNT_WAIT
    near = variety.inside(st("counter", 10.0, 22.0, value=3, number="3%", at=11.2))
    assert near["at"] == 11.2  # a number said soon after the scene opens lands on its words


def test_the_last_part_of_a_comparison_arrives_with_time_left_to_read_it():
    """The Panama Canal's comparison showed its right side 0.6 s before the scene ended: at a third and two thirds of
    the scene only the left was there (16 Nov 2026)."""
    got = variety.fix([{"kind": "versus", "start": 928.2, "end": 935.6, "overlays": [], "left": {"name": "a", "at": 928.2}, "right": {"name": "b", "at": 935.0}},
                       {**_pic(1, 935.6, 944.0), "frame": "full", "move": "push"}], fill=lambda a, b, around: None)
    vs, pic = got[0], got[1]
    assert abs(vs["right"]["at"] - 935.0) < 1e-6  # still on its words
    assert vs["end"] - vs["right"]["at"] >= variety.READ - 1e-6 and pic["start"] == vs["end"] and pic["end"] - pic["start"] >= variety.KEEP
