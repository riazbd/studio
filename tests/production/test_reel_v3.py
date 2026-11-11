"""The drawn scene kinds of visuals v3 (10 Nov 2026), measured in a real browser as the film is drawn: each one stays
inside the frame in every layout, settles on its true values and arrives on time."""
import pytest

pytest.importorskip("playwright")

INSIDE = """(() => { const bad = []; document.querySelectorAll('.scene .cam').forEach(s => s.style.transform = 'none');  // the layout, not the camera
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


# The longest text the planner lets through, in real words (review, 10 Nov 2026: "International Monetary Fund" in a flow
# threw in the modern type and a 23-character date in a six-event timeline threw in press, so the render failed).
NAME30 = "Chancellor of the Exchequer UK"
LONGEST = {
    "flow": {"kind": "flow", "source": {"name": NAME30, "icon": "building-bank"}, "target": {"name": "International Monetary Fund", "icon": "users"},
             "amount": "£3,300,000,000 marks", "label": "reserves sold to defend the pound sterl"},
    "icons": {"kind": "icons", "actors": [{"name": n, "icon": "users"} for n in (NAME30, "International Monetary Fund", "Deutsche Bundesbank Council", "Bank of England traders")],
              "action": "compete"},
    "timeline": {"kind": "timeline", "events": [{"date": d, "text": "The Bank of England raises rates to fifteen per c", "at": 1 + i * .5}
                                                for i, d in enumerate(["16 September 1992 night", "Wednesday 16 September", "22 September 1992 noon"] * 2)]},
    "versus": {"kind": "versus", "title": "Who won and who lost on the day the pound left the ERM",
               "left": {"name": NAME30, "number": "£3,300,000,000 marks", "note": "REPORTED LOSSES OF THE TREASURY IN 199"},
               "right": {"name": "International Monetary Fund", "number": "$1,000,000,000 profit", "note": "profit"}},
    "line": {"kind": "line", "title": "The pound in Deutsche Marks from October 1990 to January 19", "unit": "",
             "points": [{"label": "16 September 1992 am", "value": 2.95}, {"label": "Wednesday afternoon", "value": 2.8},
                        {"label": "16 September 1992 pm", "value": 2.5}, {"label": "Thursday 17 September", "value": 2.4}], "mark": 2},
    "bars": {"kind": "bars", "title": "Interest rates promised by the Bank of England on that Wedn", "unit": "%",
             "bars": [{"label": "Bank of England 1992", "value": v} for v in (10, 12, 15, 12, 10)]},
    "ranking": {"kind": "ranking", "title": "Interest rates promised by the Bank of England on that Wedn", "unit": "$bn",
                "items": [{"label": "Bank of England 1992", "value": v} for v in (6, 5, 4, 3, 2, 1)]},
    "counter": {"kind": "counter", "number": "£3,300,000,000 marks", "value": 3300000000, "unit": "£marks", "label": "REPORTED LOSSES OF THE TREASURY IN 1992"},
}


@pytest.mark.parametrize("kind", sorted(LONGEST))
def test_the_longest_text_the_planner_allows_draws_inside_the_frame_in_every_type_and_layout(page, kind):
    from studio.production import look
    for kind_of_type in ("classic", "press", "modern"):
        for layout in (0, 1, 2):
            at = page([{**LONGEST[kind], "start": 0, "end": 6, "layout": layout, "overlays": []}], look=look.look("slate", kind_of_type))
            assert at(5.9, INSIDE) == [], (kind_of_type, layout)


def test_a_ranking_label_never_runs_under_its_bar(page):
    """Seen on the contact sheet, 10 Nov 2026: "BANK OF ENGLAND 1992" ran under the bar, which starts 370 px after it."""
    from studio.production import look
    for kind_of_type in ("classic", "press", "modern"):
        at = page([{**LONGEST["ranking"], "start": 0, "end": 6, "layout": 0, "overlays": []}], look=look.look("slate", kind_of_type))
        gaps = at(5.9, """[...document.querySelectorAll('.k-row')].map(r => { const g = document.createRange(); g.selectNodeContents(r.querySelector('.lab'));
            return Math.round(r.querySelector('.bar').getBoundingClientRect().left - g.getBoundingClientRect().right); })""")
        assert min(gaps) >= 8, (kind_of_type, gaps)


def test_names_in_one_scene_share_one_size(page):
    """Seen on the contact sheet: one actor's name set tiny on one line beside others large on three."""
    at = page([{**LONGEST["icons"], "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert len(set(at(5.9, "[...document.querySelectorAll('.k-actor .name')].map(e => e.style.fontSize)"))) == 1
    at = page([{**LONGEST["timeline"], "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert len(set(at(5.9, "[...document.querySelectorAll('.k-event .date')].map(e => e.style.fontSize)"))) == 1


SEEN = """(() => { let best = 0;
  for (const e of document.querySelectorAll('.scene .v3:not(svg), .scene .card-n')) { const r = e.getBoundingClientRect(); if (r.width * r.height < 400) continue;
    let o = 1; for (let n = e; n && !n.classList.contains('stage'); n = n.parentElement) o *= parseFloat(getComputedStyle(n).opacity);
    best = Math.max(best, o); }
  return best; })()"""


@pytest.mark.parametrize("kind", sorted(SCENES))
def test_a_drawn_scene_shows_something_on_its_first_frame(page, kind):
    """The tenth pilot opened every drawn scene on half a second of empty paper: at a hard cut that reads as a gap."""
    at = page(film(kind, start=0.0, end=6.0))
    assert at(1 / 30, SEEN) >= 0.6


def test_a_person_with_no_photograph_is_drawn_as_who_they_are(page):
    at = page([{"kind": "paper", "card": "Helmut Schlesinger", "person": True, "role": "German economist (1924–2024)", "start": 0, "end": 6, "overlays": []}])
    assert at(3.0, "document.querySelector('.card-role').textContent") == "German economist (1924–2024)"
    assert at(3.0, "!!document.querySelector('.card-face svg')")
    assert at(3.0, INSIDE.replace(".scene .v3", ".scene .card-face, .scene .card-role")) == []


SCALE = "(() => { const m = new DOMMatrix(getComputedStyle(document.querySelector('.scene .cam')).transform); return m.a; })()"
COVER = "(() => { const r = document.querySelector('.scene .cam').getBoundingClientRect(); return r.left <= 0.5 && r.top <= 0.5 && r.right >= 1919.5 && r.bottom >= 1079.5; })()"


@pytest.mark.parametrize("kind", sorted(SCENES))
def test_every_scene_moves_and_never_shows_its_edge(page, kind):
    """The top channels' picture moves about 75% of the time, the tenth pilot's 18% (measured 10 Nov 2026)."""
    at = page(film(kind, start=0.0, end=6.0))
    early, late = at(0.5, SCALE), at(5.9, SCALE)
    assert late > early + 0.025  # the push starts part way in (11 Nov 2026), so the camera can drift from the first frame
    assert all(at(t, COVER) for t in (0.2, 2.5, 3.2, 4.0, 5.9))


def test_the_camera_punches_in_on_what_matters_at_the_scenes_key_moment(page):
    at = page(film("counter", start=0.0, end=6.0))
    where = "(() => { const r = document.querySelector('.k-counter .n').getBoundingClientRect(); return [r.width, Math.abs(r.left + r.width / 2 - 960)]; })()"
    before, after = at(2.5, where), at(4.5, where)
    assert after[0] > before[0] * 1.12  # the number fills more of the frame


CUT = """(() => { const bad = [];
  for (const n of document.querySelectorAll('.scene *')) {
    if (!n.offsetParent || ![...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) continue;
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect();
    if (!r.width) continue;
    const inside = r.left >= -1 && r.top >= -1 && r.right <= 1921 && r.bottom <= 1081, outside = r.right <= 0 || r.left >= 1920 || r.bottom <= 0 || r.top >= 1080;
    if (!inside && !outside) bad.push(n.textContent.slice(0, 30)); }
  return bad; })()"""


@pytest.mark.parametrize("kind", sorted(SCENES))
def test_the_camera_never_cuts_a_word_at_the_frames_edge(page, kind):
    """The eleventh render's punch-in cut the bar chart's title to "est Rate Hike"."""
    for layout in (0, 1, 2):
        at = page(film(kind, layout, start=0.0, end=6.0))
        for t in (1.0, 3.5, 4.5, 5.9):
            assert at(t, CUT) == [], (layout, t)


def test_credits_stay_still_while_the_camera_moves(page):
    at = page(film("counter", start=0.0, end=6.0, cite="BBC"))
    where = "(() => { const r = document.querySelector('.scene .credit').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.bottom)]; })()"
    assert at(1.0, where) == at(5.5, where)


SQ = "M37000 26000L39000 26000L39000 28000L37000 28000Z"
MAP = {"cam": {"a": [38000, 27000, .3], "b": [38000, 27000, .8]}, "shapes": [{"d": SQ, "lit": 1}], "names": [], "cities": [{"name": "London", "x": 38100, "y": 27100}]}
ZOOM = "(() => { const m = /scale\(([\d.]+)\)/.exec(document.querySelector('.scene svg g').getAttribute('transform')); return +m[1]; })()"


def test_a_map_keeps_moving_after_it_lands_and_one_come_back_to_moves_from_its_first_frame(page):
    """The tenth pilot's maps landed and sat still: 5-6% of their quarter seconds changed, 54% on the top channels."""
    at = page([{"kind": "map", "map": MAP, "places": ["London"], "start": 0, "end": 6, "overlays": []}])
    assert at(5.9, ZOOM) / at(3.7, ZOOM) >= 1.06
    at = page([{"kind": "map", "map": MAP, "places": ["London"], "again": True, "start": 0, "end": 6, "overlays": []}])
    assert at(5.9, ZOOM) / at(0.1, ZOOM) >= 1.08


def test_the_place_pulses_while_the_map_holds(page):
    at = page([{"kind": "map", "map": MAP, "places": ["London"], "start": 0, "end": 6, "overlays": []}])
    r = "+document.querySelector('.scene .pulse').getAttribute('r')"
    assert at(4.2, r) != at(4.6, r)


def test_each_element_arrives_at_its_own_time(page):
    bars = {**SCENES["bars"], "bars": [{"label": "Morning", "value": 10, "at": 0.0}, {"label": "11am", "value": 12, "at": 1.5}, {"label": "2pm", "value": 15, "at": 3.0}]}
    at = page([{**bars, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    js = "[...document.querySelectorAll('.k-bar')].map(b => Math.round(b.getBoundingClientRect().height))"
    early = at(2.5, js)
    assert early[1] > 0 and early[2] == 0 and at(3.6, js)[2] > 0
    icons = {**SCENES["icons"], "actors": [{**a, "at": t} for a, t in zip(SCENES["icons"]["actors"], (0.0, 2.0, 4.0))]}
    at = page([{**icons, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    op = "[...document.querySelectorAll('.k-actor')].map(a => +getComputedStyle(a).opacity)"
    assert at(3.0, op)[1] > .9 and at(3.0, op)[2] == 0
    vs = {**SCENES["versus"], "left": {**SCENES["versus"]["left"], "at": 0.0}, "right": {**SCENES["versus"]["right"], "at": 3.0}}
    at = page([{**vs, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert at(2.0, "+getComputedStyle(document.querySelector('.k-side.right')).opacity") == 0
    at = page([{**SCENES["counter"], "at": 3.0, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert at(2.0, "document.querySelector('.k-counter .n').textContent") == ""  # nothing before its words, never $0


OPACITY = "(() => [...document.querySelectorAll('{sel}')].map(e => +getComputedStyle(e).opacity))()"


def test_a_lines_turn_is_marked_even_when_it_is_the_last_point(page):
    """The lab film of 10 Nov 2026 drew rates 10, 12, 15 with the turn on the last point, and never showed 15%."""
    pts = [{"label": "Base", "value": 10}, {"label": "First hike", "value": 12}, {"label": "Second hike", "value": 15}]
    at = page([{"kind": "line", "title": "", "unit": "%", "points": pts, "mark": 2, "start": 0, "end": 5, "layout": 0, "overlays": []}])
    assert at(4.9, OPACITY.format(sel=".k-mark-val"))[0] > .95 and at(4.9, "document.querySelector('.k-mark-val').textContent") == "15%"


def test_each_point_of_a_line_shows_its_value_as_the_line_reaches_it(page):
    """A drawn line alone barely changes the picture (it measured 14% changing): each point arrives with its value."""
    pts = [{"label": "1990", "value": 2.95}, {"label": "Aug 1992", "value": 2.8}, {"label": "Sep 1992", "value": 2.5}, {"label": "1993", "value": 2.4}]
    at = page([{"kind": "line", "title": "The pound in marks", "unit": "", "points": pts, "mark": 2, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    early, late = at(0.5, OPACITY.format(sel=".k-pt")), at(5.9, OPACITY.format(sel=".k-pt"))
    assert len(late) == 4 and all(o > .95 for o in late) and sum(o > .5 for o in early) < 2
    assert at(5.9, "[...document.querySelectorAll('.k-pt-val')].map(e => e.textContent)") == ["2.95", "2.8", "2.5", "2.4"]


def test_versus_sides_stand_on_their_own_halves_of_the_frame(page):
    """The lab film's versus was two short labels and a small badge on empty paper (10 Nov 2026)."""
    at = page(film("versus"))
    boxes = at(5.9, "[...document.querySelectorAll('.k-panel')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; })")
    assert len(boxes) == 2 and boxes[0][0] <= 1 and boxes[1][1] >= 1919 and all(b[3] - b[2] >= 1079 for b in boxes)
    assert at(0.05, OPACITY.format(sel=".k-panel")) != at(5.9, OPACITY.format(sel=".k-panel")) or at(0.05, "document.querySelector('.k-panel').style.transform") != at(5.9, "document.querySelector('.k-panel').style.transform")


SAFE = """(() => { const bad = [];
  for (const n of document.querySelectorAll('.scene .cam *')) {
    if (!n.offsetParent || ![...n.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) continue;
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect();
    if (!r.width || +getComputedStyle(n).opacity === 0) continue;
    const outside = r.right <= 0 || r.left >= 1920 || r.bottom <= 0 || r.top >= 1080;
    if (!outside && (r.left < 39 || r.top < 39 || r.right > 1881 || r.bottom > 1041)) bad.push(n.textContent.slice(0, 30)); }
  return bad; })()"""


@pytest.mark.parametrize("kind", sorted(SCENES))
def test_the_camera_keeps_every_word_inside_a_safe_margin(page, kind):
    """The versus title was pushed against the frame's edge by the camera (contact sheet, 10 Nov 2026): not cut, but
    no broadcast would frame it so."""
    for layout in (0, 1, 2):
        at = page(film(kind, layout, start=0.0, end=6.0))
        for t in (1.0, 3.5, 4.5, 5.9):
            assert at(t, SAFE) == [], (layout, t)


def test_versus_layouts_differ_by_more_than_their_hidden_background(page):
    """The panels cover the frame, so layouts 0 and 1 looked the same: the second swaps the halves' colours."""
    colours = "[...document.querySelectorAll('.k-panel')].map(e => getComputedStyle(e).backgroundColor)"
    a, b = page(film("versus", 0))(5.9, colours), page(film("versus", 1))(5.9, colours)
    assert a == b[::-1] and a[0] != a[1]


def test_a_counter_stands_on_a_band_across_the_frame_that_sweeps_in(page):
    """A counter was one number on empty paper (contact sheet, 10 Nov 2026)."""
    for layout in (0, 1, 2):
        at = page(film("counter", layout))
        band = "(() => { const r = document.querySelector('.k-band').getBoundingClientRect(); return [r.left, r.right, r.height]; })()"
        early, late = at(0.0, band), at(5.9, band)
        assert late[1] - late[0] >= 1919 and late[2] >= 380 and early[1] - early[0] < late[1] - late[0], layout


def test_a_title_arrives_word_by_word(page):
    """The lab film's opening question sat still for 5.9 s and measured 8% changing (10 Nov 2026)."""
    at = page(film("title"))
    words = "[...document.querySelectorAll('.ask .w')].map(e => +getComputedStyle(e).opacity)"
    early, late = at(0.0, words), at(5.9, words)
    assert len(late) == 6 and all(o > .95 for o in late) and early[0] > early[-1]
    assert at(5.9, "document.querySelector('.ask').textContent.replace(/\s+/g, ' ').trim()") == "So why did the pound fall?"


def test_icons_stand_on_a_band_and_a_pulse_keeps_travelling_their_arrows(page):
    """The lab film's icons scene measured 12% changing: three discs and an arrow, then nothing (10 Nov 2026)."""
    for layout in (0, 1, 2):
        at = page(film("icons", layout))
        band = "(() => { const r = document.querySelector('.k-band').getBoundingClientRect(); return [r.left, r.right]; })()"
        assert at(0.0, band)[1] < at(5.9, band)[1] and at(5.9, band)[1] - at(5.9, band)[0] >= 1919, layout
        pulse = "[...document.querySelectorAll('.k-pulse')].map(c => +c.getAttribute('cx'))"
        a, b = at(4.6, pulse), at(5.0, pulse)
        assert len(a) == 2 and all(x != y for x, y in zip(a, b)), layout


def test_a_counter_never_shows_a_number_before_the_narrator_says_it(page):
    """The eleventh pilot showed "$0 billion — foreign reserves sold" for two seconds while it waited for the words
    (10 Nov 2026): a false statement on screen."""
    at = page(film("counter", start=0.0, end=6.0, at=3.0))
    assert at(1.5, "document.querySelector('.k-counter .n').textContent") == ""
    assert at(5.9, "document.querySelector('.k-counter .n').textContent") == "$24 billion"


CENTRE = "(() => { const m = new DOMMatrix(getComputedStyle(document.querySelector('.scene .cam')).transform); return (960 - m.e) / m.a; })()"


@pytest.mark.parametrize("kind", ["bars", "flow", "counter", "versus"])
def test_the_camera_drifts_sideways_as_well_as_pushing_in(page, kind):
    """A push alone moved only the edges near the frame's border: the eleventh pilot's bars and flow measured 22-25%
    changing on flat paper. A drift moves every edge, words included (11 Nov 2026)."""
    at = page(film(kind, start=0.0, end=6.0))
    assert abs(at(2.9, CENTRE) - at(0.5, CENTRE)) > 8


def _edge_steps(page_at, box, times):
    """A word's left edge, frame by frame, to a fraction of a pixel: how it really moves on screen."""
    import io

    import numpy as np
    from PIL import Image
    x0, y0, x1, y1 = box
    edges = []
    for t in times:
        g = np.asarray(Image.open(io.BytesIO(page_at(t))).convert("L"), float)[y0:y1, x0:x1]
        prof = np.abs(g - np.median(g)).sum(axis=0)
        cum = np.cumsum(prof)
        th = cum[-1] * .05
        i = int(np.searchsorted(cum, th))
        edges.append(x0 + i - 1 + (th - cum[i - 1]) / max(cum[i] - cum[i - 1], 1e-9))
    return np.diff(edges)


def test_words_glide_under_the_camera_instead_of_jumping_whole_pixels(page, tmp_path):
    """The owner saw the text tremble in the thirteenth pilot (11 Nov 2026): words moved in whole-pixel jumps (0, 0.4,
    back 0.02) over a picture that moved smoothly."""
    from studio.production import render
    from playwright.sync_api import sync_playwright
    f = render.build_page(tmp_path, {"seconds": 6, "shots": film("flow")}, [])
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(f.as_uri())
        pg.evaluate("window.ready")
        pg.evaluate("window.seek(5.0)")
        r = pg.evaluate("(() => { const q = document.querySelector('.k-end .name').getBoundingClientRect(); return [q.left, q.top, q.right, q.bottom]; })()")
        box = (max(int(r[0]) - 30, 0), max(int(r[1]), 0), min(int(r[2]) + 30, 1920), min(int(r[3]), 1080))

        def shot(t):
            pg.evaluate(f"window.seek({t})")
            return pg.screenshot(type="png")
        steps = _edge_steps(shot, box, [n / 30 for n in range(120, 150)])
        b.close()
    assert steps.std() < .09 and not ((steps[1:] * steps[:-1]) < 0).any()


def test_map_labels_move_with_the_map_by_transform_not_by_whole_pixels(page):
    at = page([{"kind": "map", "map": MAP, "places": ["London"], "start": 0, "end": 6, "overlays": []}])
    css = "[...document.querySelectorAll('.ov-label.city, .ov-label.name')].map(e => [e.style.left, e.style.transform.startsWith('translate3d')])"
    got = at(4.0, css)
    assert got and all(left in ("", "0px") and moved for left, moved in got)


def test_a_title_takes_at_most_two_even_lines(page):
    """The thirteenth pilot broke "How did speculation break the Bank of England?" over three lines, "England?" alone."""
    from studio.production import look
    for kind_of_type in ("classic", "press", "modern"):
        at = page([{"kind": "title", "text": "How did speculation break the Bank of England?", "start": 0, "end": 6, "layout": 0, "overlays": []}],
                  look=look.look("slate", kind_of_type))
        _two_even_lines(at, kind_of_type)


def _two_even_lines(at, kind_of_type):
    tops = at(5.9, "(() => { const t = {}; document.querySelectorAll('.ask .w').forEach(w => { const k = Math.round(w.getBoundingClientRect().top / 10); t[k] = (t[k] || 0) + w.textContent.length; }); return Object.values(t); })()")
    assert len(tops) <= 2 and (len(tops) == 1 or min(tops) >= max(tops) * .5), (kind_of_type, tops)


def _shift(a, b):
    """How far picture b moved from a, to a tenth of a pixel (phase correlation)."""
    import numpy as np
    A, B = np.fft.fft2(a - a.mean()), np.fft.fft2(b - b.mean())
    R = A * B.conj()
    r = np.fft.ifft2(R / (np.abs(R) + 1e-9)).real
    h, w = r.shape
    y, x = np.unravel_index(r.argmax(), r.shape)
    py = .5 * (r[(y - 1) % h, x] - r[(y + 1) % h, x]) / (r[(y - 1) % h, x] - 2 * r[y, x] + r[(y + 1) % h, x] + 1e-12)
    px = .5 * (r[y, (x - 1) % w] - r[y, (x + 1) % w]) / (r[y, (x - 1) % w] - 2 * r[y, x] + r[y, (x + 1) % w] + 1e-12)
    return ((x + px + w / 2) % w - w / 2), ((y + py + h / 2) % h - h / 2)


@pytest.mark.parametrize("kind", ["bars", "flow", "versus", "portrait", "map"])
def test_text_moves_smoothly_from_frame_to_frame(page, tmp_path, kind):
    """The owner saw the text tremble (11 Nov 2026): in the thirteenth pilot's code a word's motion changed by 0.37 to
    0.47 px from one frame to the next, up and down. A glide changes by hundredths."""
    import io

    import numpy as np
    from PIL import Image
    from playwright.sync_api import sync_playwright

    from studio.production import render
    Image.new("RGB", (1200, 1500), "#556677").save(tmp_path / "assets" / "face.jpg")
    scene = {"portrait": {"kind": "portrait", "entity": "John Major", "name": "John Major", "image": "assets/face.jpg", "credit": "A / CC BY"},
             "map": {"kind": "map", "map": MAP, "places": ["London"]}}.get(kind) or SCENES[kind]
    sel = {"portrait": ".ov-label", "map": ".ov-label.city"}.get(kind, ".scene .cam .v3")
    f = render.build_page(tmp_path, {"seconds": 6, "shots": [{**scene, "start": 0, "end": 6, "layout": 0, "overlays": []}]}, [])
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(f.as_uri())
        pg.evaluate("window.ready")
        pg.evaluate("window.seek(5.0)")
        r = pg.evaluate("(q) => { const n = [...document.querySelectorAll(q)].find(e => e.textContent.trim().length > 3 && e.getBoundingClientRect().width > 40);"
                        " const r = n.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }", sel)
        x0, y0, x1, y1 = max(int(r[0]) - 60, 0), max(int(r[1]) - 60, 0), min(int(r[2]) + 60, 1920), min(int(r[3]) + 60, 1080)
        frames = []
        for n in range(120, 150):
            pg.evaluate(f"window.seek({n / 30})")
            frames.append(np.asarray(Image.open(io.BytesIO(pg.screenshot(type="png"))).convert("L"), float)[y0:y1, x0:x1])
        b.close()
    moves = np.array([_shift(frames[i], frames[i + 1]) for i in range(len(frames) - 1)])
    jerk = np.diff(moves, axis=0)
    # the tremble the owner saw measured 0.37-0.47 px; a portrait's label measures up to 0.19 px now and then, unseen
    assert jerk[:, 0].std() < .25 and jerk[:, 1].std() < .1, jerk.std(axis=0)


def test_a_title_too_long_for_its_card_is_drawn_never_a_stopped_film(page):
    """BlackRock, 11 Nov 2026: a 90-character question did not fit its card, the page threw, and the render failed."""
    long = "How did one asset manager come to control more wealth than most countries earn together?"  # 90 characters, the most a title takes
    at = page([{"kind": "title", "text": long, "start": 0, "end": 6, "layout": 0, "overlays": []}])
    assert at(5.9, INSIDE) == []
    shown = " ".join(at(5.9, "document.querySelector('.ask').textContent").split())
    assert shown == long  # every word, never cut (the owner, 11 Nov 2026)
