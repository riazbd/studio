import pytest
from conftest import TOPIC
from PIL import Image, ImageDraw

from studio.core import jsonio
from studio.core.errors import LLMError
from studio.production import thumb
from studio.providers import llm

SCRIPT = {"title": "The Day One Man Broke the Bank of England", "chapters": [{"title": "One", "sentences": [{"text": "On 16 September 1992 Britain lost."}]}]}
PACK = [{"id": "E1", "quote": "The pound fell from 2.95 to 2.47 Deutschmarks."}, {"id": "E2", "quote": "Rates were promised at 15% on one day."}]
SHOTS = [{"kind": "photo", "image": "assets/p0.jpg", "caption": "George Soros"}, {"kind": "photo", "image": "assets/p1.jpg", "caption": "John Major"},
         {"kind": "photo", "image": "assets/gone.jpg", "caption": "lost", "gone": True},
         {"kind": "chart", "title": "Pound", "unit": " DM", "bars": [{"label": "1990", "value": 2.95}, {"label": "1992", "value": 2.47}]},
         {"kind": "stat", "number": "15%", "label": "rates"}, {"kind": "question", "text": "Why?"}]


def film(store):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "assets").mkdir()
    for n in ("p0", "p1"):
        Image.new("RGB", (1600, 900), "#336699").save(wd / "assets" / f"{n}.jpg")
    jsonio.write(wd / "shots.json", {"seconds": 5, "shots": SHOTS})
    jsonio.write(wd / "script.json", SCRIPT)
    jsonio.write(wd / "evidence.json", PACK)
    return p, wd


def mats(wd):
    return {m["id"]: m for m in thumb.material({"shots": SHOTS}, wd)}


def test_the_material_is_every_picture_map_chart_and_number_the_film_really_has(store):
    _, wd = film(store)
    got = mats(wd)
    assert sorted(got) == ["C1", "P1", "P2", "S1"] and got["P1"]["about"] == "George Soros"


def test_a_number_on_the_thumbnail_must_be_in_the_facts(store):
    _, wd = film(store)
    ok = thumb.design({"layout": "photo", "use": ["P1"], "words": "FELL TO 2.47", "stress": "2.47"}, mats(wd), PACK, "T")
    made_up = thumb.design({"layout": "photo", "use": ["P1"], "words": "LOST 30 BILLION", "stress": "30"}, mats(wd), PACK, "T")
    assert ok["words"] == ["FELL", "TO", "2.47"] and ok["stress"] == 2 and made_up is None


def test_more_than_four_words_or_the_title_again_is_refused(store):
    _, wd = film(store)
    assert thumb.design({"layout": "photo", "use": ["P1"], "words": "ONE TWO THREE FOUR FIVE"}, mats(wd), PACK, "T") is None
    assert thumb.design({"layout": "photo", "use": ["P1"], "words": "the day"}, mats(wd), PACK, "The Day") is None


def test_a_layout_without_its_material_is_refused(store):
    _, wd = film(store)
    m = mats(wd)
    assert thumb.design({"layout": "split", "use": ["P1"], "words": "WHO WON", "labels": ["A", "B"]}, m, PACK, "T") is None
    assert thumb.design({"layout": "map", "use": ["P1"], "words": "WHERE"}, m, PACK, "T") is None
    assert thumb.design({"layout": "split", "use": ["P1", "P2"], "words": "WHO WON", "labels": ["GOVERNMENT OF BRITAIN", "SOROS"]}, m, PACK, "T") is None
    assert thumb.design({"layout": "split", "use": ["P1", "P2"], "words": "WHO WON", "labels": ["1990", "AFTER"]}, m, PACK, "T") is None  # 1990 is in no fact
    assert thumb.design({"layout": "split", "use": ["P1", "P2"], "words": "WHO WON", "labels": ["BEFORE", "after"]}, m, PACK, "T")["labels"] == ["BEFORE", "AFTER"]


def test_a_chart_ends_on_its_last_value_with_its_unit(store):
    _, wd = film(store)
    d = thumb.design({"layout": "chart", "use": ["C1"], "words": "IT BROKE"}, mats(wd), PACK, "T")
    assert d["chart"]["end"] == "2.47 DM"
    assert thumb.fmt(10.25, "$B") == "$10.25B" and thumb.fmt(12, "%") == "12%" and thumb.fmt(3200000, "people") == "3,200,000"


def test_the_words_go_in_the_calmest_corner_and_never_on_the_timestamp(store):
    _, wd = film(store)
    busy = Image.new("RGB", (1920, 1080), "#808080")
    draw = ImageDraw.Draw(busy)
    for x in range(0, 1920, 12):  # stripes everywhere but the top right
        draw.line((x, 0 if x < 1000 else 600, x, 1080), fill="#000000", width=4)
    busy.save(wd / "assets" / "busy.jpg")
    assert thumb.corner({"family": "photo", "bg": "assets/busy.jpg"}, wd) == "tr"
    assert "br" not in thumb.CORNERS


def test_words_too_small_for_a_phone_or_on_the_timestamp_fail():
    assert thumb.readable({"x": 72, "y": 80, "w": 600, "h": 400, "size": 200}, ["A"])
    assert not thumb.readable({"x": 72, "y": 80, "w": 600, "h": 400, "size": 120}, ["A"])
    assert not thumb.readable({"x": 900, "y": 700, "w": 800, "h": 300, "size": 200}, ["A"])


def fake(monkeypatch, designs, scores, sizes=None):
    """A director that proposes these, a judge that gives these scores, and a page that draws a plain picture."""
    def complete(prompt, **k):
        if prompt.startswith("You are the art director"):
            if designs is LLMError:
                raise LLMError("down")
            return {"designs": designs}
        return {"scores": [{"n": n + 1, "score": s, "defect": ""} for n, s in enumerate(scores)]}

    def shoot(html, wd, out):
        Image.new("RGB", (thumb.W, thumb.H), "#123456").save(out)
        return {"x": 72, "y": 80, "w": 600, "h": 400, "size": (sizes or {}).get(out.stem, 200)}
    monkeypatch.setattr(llm, "complete", complete)
    monkeypatch.setattr(thumb, "shoot", shoot)


FOUR = [{"layout": "photo", "use": ["P1"], "words": "MADE A BILLION", "stress": "BILLION"},
        {"layout": "photo", "use": ["P2"], "words": "HE LOST", "stress": "LOST"},
        {"layout": "number", "use": ["S1", "P1"], "words": "ONE DAY", "stress": "DAY"},
        {"layout": "chart", "use": ["C1"], "words": "IT BROKE", "stress": "BROKE"}]


def test_the_best_is_the_thumbnail_and_two_more_in_other_layouts_are_kept_for_test_and_compare(store, monkeypatch):
    p, wd = film(store)
    fake(monkeypatch, FOUR, [6, 9, 7, 5])
    got = thumb.run(store, p)
    meta = jsonio.read(wd / "thumb.json", {})
    assert got == {"words": "HE LOST", "family": "photo", "others": 2}
    assert [k["family"] for k in meta["kept"]] == ["photo", "number", "chart"]
    assert all((wd / n).exists() for n in ("thumb.jpg", "thumb_2.jpg", "thumb_3.jpg")) and not list(wd.glob(".cand*"))
    assert Image.open(wd / "thumb.jpg").size == (1920, 1080)


def test_a_layout_the_last_films_used_gives_way_to_an_equal_one(store, monkeypatch):
    for n in ("old-1", "old-2"):
        q = store.create(n, {**TOPIC, "name": n}, n)
        jsonio.write(store.workdir(q) / "thumb.json", {"family": "photo"})
    p, wd = film(store)
    fake(monkeypatch, FOUR, [8, 8, 8, 5])
    assert thumb.run(store, p)["family"] == "number"


def test_a_candidate_whose_words_would_not_read_on_a_phone_is_dropped(store, monkeypatch):
    p, wd = film(store)
    fake(monkeypatch, FOUR, [9, 1, 1], sizes={".cand0": 120})
    assert thumb.run(store, p)["words"] != "MADE A BILLION"


def test_with_the_models_down_a_plain_thumbnail_is_still_made(store, monkeypatch):
    p, wd = film(store)
    fake(monkeypatch, LLMError, [])
    got = thumb.run(store, p)
    assert got["words"] == "THE DAY ONE MAN" and (wd / "thumb.jpg").exists()


def test_a_missing_script_stops_the_step(store):
    p = store.create("a-film", TOPIC, "T")
    with pytest.raises(Exception):
        thumb.run(store, p)


def test_a_big_number_without_a_photo_stands_on_the_films_map_not_on_an_empty_colour(store):
    """The first film had no photos: its number thumbnail was a flat colour, and the judge still ranked it first."""
    _, wd = film(store)
    Image.new("RGB", (1920, 1080), "#224466").save(wd / "assets" / "m0.jpg")
    shots = [{"kind": "map", "still": "assets/m0.jpg", "pins": [{"name": "London", "x": 1200, "y": 600}]}, {"kind": "stat", "number": "15%", "label": "rates"}]
    m = {x["id"]: x for x in thumb.material({"shots": shots}, wd)}
    d = thumb.design({"layout": "number", "use": ["S1"], "words": "RATES HIT"}, m, PACK, "T")
    assert d["bg"] == "assets/m0.jpg" and d["plate"]


def test_a_big_number_with_no_picture_at_all_is_not_a_design(store):
    _, wd = film(store)
    m = {x["id"]: x for x in thumb.material({"shots": [{"kind": "stat", "number": "15%", "label": "rates"}]}, wd)}
    assert thumb.design({"layout": "number", "use": ["S1"], "words": "RATES HIT"}, m, PACK, "T") is None


def test_drawn_scenes_are_thumbnail_material(store):
    _, wd = film(store)
    shots = [{"kind": "bars", "title": "Rates jumped", "unit": "%", "bars": [{"label": "a", "value": 10}, {"label": "b", "value": 15}]},
             {"kind": "ranking", "title": "Losers", "unit": "$bn", "items": [{"label": "a", "value": 3}, {"label": "b", "value": 2}, {"label": "c", "value": 1}]},
             {"kind": "counter", "number": "$24 billion", "value": 24, "unit": "$billion", "label": "reserves"}]
    got = {m["id"]: m for m in thumb.material({"shots": shots}, wd)}
    assert sorted(got) == ["C1", "C2", "S1"] and got["S1"]["number"] == "$24 billion" and got["C2"]["bars"][0]["value"] == 3


def test_the_films_own_photographs_of_the_event_are_thumbnail_material(store):
    """Step 3 (10 Nov 2026) gave films photographs Wikipedia's editors chose; the thumbnail could not see them."""
    _, wd = film(store)
    got = thumb.material({"shots": [{"kind": "picture", "picture": "P1", "image": "assets/p0.jpg", "caption": "Bank of England"}]}, wd)
    assert got == [{"id": "P1", "kind": "photo", "path": "assets/p0.jpg", "about": "Bank of England"}]


def test_the_words_of_a_big_number_never_name_another_number(store):
    """A lab thumbnail of 10 Nov 2026 set "FIFTEEN PERCENT PANIC" beside a big 12%."""
    _, wd = film(store)
    for words in ("FIFTEEN PERCENT PANIC", "UP TO 15%", "TWELVE PERCENT"):
        assert thumb.design({"layout": "number", "use": ["S1", "P1"], "words": words}, mats(wd), PACK, "T") is None, words
    assert thumb.design({"layout": "number", "use": ["S1", "P1"], "words": "PURE PANIC"}, mats(wd), PACK, "T")["number"] == "15%"


def test_a_number_spelled_in_words_must_be_in_the_facts_like_one_in_digits(store):
    _, wd = film(store)
    assert thumb.design({"layout": "photo", "use": ["P1"], "words": "THIRTY BILLION LOST"}, mats(wd), PACK, "T") is None
    assert thumb.design({"layout": "photo", "use": ["P1"], "words": "FIFTEEN PERCENT"}, mats(wd), PACK, "T") is not None
    assert thumb.design({"layout": "photo", "use": ["P1"], "words": "ONE MAN WON"}, mats(wd), PACK, "T") is not None  # "one" is how English says "a"
