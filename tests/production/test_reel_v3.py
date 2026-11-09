"""The drawn scene kinds of visuals v3 (10 Nov 2026), measured in a real browser as the film is drawn: each one stays
inside the frame in every layout, settles on its true values and arrives on time."""
import pytest

pytest.importorskip("playwright")

INSIDE = """(() => { const bad = [];
  for (const e of document.querySelectorAll('.scene .v3')) { const r = e.getBoundingClientRect();
    if (r.width && (r.left < -1 || r.top < -1 || r.right > 1921 || r.bottom > 1081)) bad.push(e.className + ' ' + [r.left, r.top, r.right, r.bottom].map(Math.round)); }
  return bad; })()"""

SCENES = {
    "counter": {"kind": "counter", "number": "$24 billion", "value": 24, "unit": "$billion", "label": "reserves spent in a day"},
    "bars": {"kind": "bars", "title": "Rates jumped in one day", "unit": "%", "bars": [{"label": "Morning", "value": 10}, {"label": "11am", "value": 12}, {"label": "2pm", "value": 15}]},
    "ranking": {"kind": "ranking", "title": "Biggest losers", "unit": "$bn", "items": [{"label": "Treasury", "value": 3.3}, {"label": "Banks", "value": 2}, {"label": "Savers", "value": 1}]},
    "line": {"kind": "line", "title": "The pound in Deutsche Marks", "unit": "", "points": [{"label": "1990", "value": 2.95}, {"label": "Aug 1992", "value": 2.8},
                                                                                         {"label": "Sep 1992", "value": 2.5}, {"label": "1993", "value": 2.4}], "mark": 2},
    "versus": {"kind": "versus", "title": "Who won, who lost", "left": {"name": "George Soros", "number": "$1 billion", "note": "profit"},
               "right": {"name": "The Treasury", "number": "£3.3 billion", "note": "lost"}},
    "timeline": {"kind": "timeline", "events": [{"date": "October 1990", "text": "Britain joins the ERM", "at": 1.0}, {"date": "16 September 1992", "text": "Black Wednesday", "at": 2.5},
                                                {"date": "1997", "text": "The Bank of England is made independent", "at": 4.0}]},
    "flow": {"kind": "flow", "source": {"name": "Bank of England", "icon": "building-bank"}, "target": {"name": "Traders", "icon": "users"}, "amount": "$24 billion", "label": "reserves sold"},
    "icons": {"kind": "icons", "actors": [{"name": "Traders", "icon": "users"}, {"name": "The pound", "icon": "currency-pound"}, {"name": "Bank of England", "icon": "building-bank"}], "action": "sell"},
    "document": {"kind": "document", "fact": "E1", "mark": "raise base rates", "quote": "…a promise later the same day to raise base rates again to 15%, dealers kept selling…", "source": "Wikipedia"},
    "title": {"kind": "title", "text": "So why did the pound fall?"},
}


def film(kind, layout=0, start=0.0, end=6.0, **extra):
    return [{**SCENES[kind], "start": start, "end": end, "layout": layout, "overlays": [], **extra}]


@pytest.mark.parametrize("kind", sorted(SCENES))
@pytest.mark.parametrize("layout", [0, 1, 2])
def test_every_kind_in_every_layout_draws_inside_the_frame(page, kind, layout):
    at = page(film(kind, layout))
    assert at(5.9, INSIDE) == []
    assert at(5.9, "document.querySelectorAll('.scene .v3').length") > 0


def test_a_counter_settles_on_its_number(page):
    at = page(film("counter"))
    assert at(5.9, "document.querySelector('.k-counter .n').textContent") == "$24 billion"


def test_bars_grow_to_their_values_in_order(page):
    at = page(film("bars"))
    js = "[...document.querySelectorAll('.k-bar')].map(b => Math.round(b.getBoundingClientRect().height))"
    early, late = at(0.9, js), at(5.9, js)
    assert early[0] > 0 and early[2] == 0
    assert late[0] / late[2] == pytest.approx(10 / 15, abs=.02) and late[1] / late[2] == pytest.approx(12 / 15, abs=.02)


def test_a_ranking_lists_biggest_first(page):
    at = page(film("ranking"))
    assert at(5.9, "[...document.querySelectorAll('.k-row .lab')].map(e => e.textContent)") == ["Treasury", "Banks", "Savers"]


def test_a_line_is_drawn_to_its_last_point_and_marks_its_turn(page):
    at = page(film("line"))
    assert at(1.0, "parseFloat(document.querySelector('.k-line').style.strokeDashoffset)") > 1
    assert at(5.9, "parseFloat(document.querySelector('.k-line').style.strokeDashoffset)") < 0.5
    assert at(5.9, "document.querySelector('.k-mark-val').textContent") == "2.5"


def test_versus_shows_both_sides_with_their_numbers(page):
    at = page(film("versus"))
    assert at(5.9, "[...document.querySelectorAll('.k-side .num')].map(e => e.textContent)") == ["$1 billion", "£3.3 billion"]


def test_timeline_events_arrive_on_their_words(page):
    at = page(film("timeline"))
    js = "[...document.querySelectorAll('.k-event')].map(e => Math.round(parseFloat(getComputedStyle(e).opacity) * 100))"
    assert at(2.0, js)[:2] == [100, 0] and at(4.6, js) == [100, 100, 100]


def test_money_flows_from_source_to_target(page):
    at = page(film("flow"))
    js = "document.querySelector('.k-dot').getBoundingClientRect().left"
    xs = [at(t, js) for t in (2.0, 2.2)]
    src, dst = at(2.0, "[...document.querySelectorAll('.k-end')].map(e => e.getBoundingClientRect().left)")
    assert src < dst and xs[0] != xs[1]
    assert at(5.9, "document.querySelector('.k-amount').textContent") == "$24 billion"


def test_icons_are_inline_vectors_never_fetched_images(page):
    at = page(film("icons"))
    assert at(5.9, "document.querySelectorAll('.k-actor svg').length") == 3 and at(5.9, "document.querySelectorAll('.scene img').length") == 0
    assert at(5.9, "document.querySelector('.k-verb').textContent").lower() == "sell"


def test_a_document_marks_its_words(page):
    at = page(film("document"))
    assert at(5.9, "[...document.querySelectorAll('.k-doc .w')].map(e => e.textContent).join(' ')") == "raise base rates"


def test_a_drawn_scene_cites_the_source_of_its_numbers_never_its_actor(page):
    """A flow's "source" is the actor sending the money: the first contact sheet printed "Source: [object Object]"."""
    at = page([{**SCENES["flow"], "cite": "Economics Help", "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert at(5.9, "document.querySelector('.credit').textContent") == "Source: Economics Help"


@pytest.mark.parametrize("kind", sorted(SCENES))
@pytest.mark.parametrize("pair", ["press", "modern"])
def test_every_kind_fits_in_every_type_pairing(page, kind, pair):
    from studio.production import look
    for layout in (0, 1, 2):
        at = page(film(kind, layout), look=look.look("plum", pair))
        assert at(5.9, INSIDE) == []


def test_the_films_look_is_applied_before_drawing(page):
    from studio.production import look
    at = page(film("bars"), look=look.look("forest", "press"))
    assert at(5.9, "getComputedStyle(document.documentElement).getPropertyValue('--accent2').trim()") == "#2e8b6e"
    assert "Lora" in at(5.9, "getComputedStyle(document.querySelector('.k-title')).fontFamily")
    assert at(5.9, "document.fonts.check('700 40px \"Oswald\"')") is True
