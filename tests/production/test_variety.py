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


def test_what_code_cannot_fix_holds_the_film():
    with pytest.raises(CheckFailed, match="minute"):
        variety.settle([st(k, i * 3.0, i * 3.0 + 3) for i, k in enumerate(["map", "title", "portrait"] * 7)], 63)


def test_a_counter_made_from_bars_keeps_its_currency_in_front():
    two = {"title": "t", "unit": "$bn", "bars": [{"label": "a", "value": 3}, {"label": "b", "value": 2}]}
    assert variety.fix([st("bars", 0, 4, **two), st("bars", 4, 8, **two)])[1]["number"] == "$2bn"
