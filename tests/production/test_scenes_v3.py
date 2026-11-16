"""Scene kinds v3 (visuals v3, 10 Nov 2026): every picture is drawn from the film's facts, except people. Each kind's data
is checked before anything is drawn; a number no fact holds never reaches the screen."""
from studio.production import kinds

PACK = [{"id": "E1", "quote": "On 16 September 1992 the Bank of England raised its base rate from 10% to 12%, then promised 15%.", "source": "BBC", "url": "u"},
        {"id": "E2", "quote": "George Soros made a profit of about $1 billion. The Treasury spent $24 billion of reserves.", "source": "Economics Help", "url": "u"},
        {"id": "E3", "quote": "Britain joined the ERM in October 1990 and left it in September 1992.", "source": "FT", "url": "u"}]
SAID = "Rates went from 10% to 12% before lunch. Soros made $1 billion. Britain joined in 1990 and left in 1992."


def scene(raw, sentence=SAID):
    return kinds.scene(raw, PACK, sentence, SAID, "London")


def test_a_counter_needs_digits_its_fact_and_gives_value_and_unit():
    got = scene({"kind": "counter", "number": "$24 billion", "label": "reserves spent", "fact": "E2"})
    assert got == {"kind": "counter", "number": "$24 billion", "value": 24.0, "unit": "$billion", "label": "reserves spent", "facts": ["E2"]}
    assert scene({"kind": "counter", "number": "$30 billion", "label": "x", "fact": "E2"}) is None
    assert scene({"kind": "counter", "number": "billions", "label": "x", "fact": "E2"}) is None


def test_bars_need_two_to_five_values_each_held_by_its_fact():
    two = [{"label": "Before", "value": 10, "fact": "E1"}, {"label": "After", "value": 12, "fact": "E1"}]
    assert scene({"kind": "bars", "title": "Rates rose", "unit": "%", "bars": two})["bars"] == [{"label": "Before", "value": 10}, {"label": "After", "value": 12}]
    assert scene({"kind": "bars", "title": "t", "unit": "%", "bars": two[:1]}) is None
    assert scene({"kind": "bars", "title": "t", "unit": "%", "bars": two + [{"label": "Later", "value": 13, "fact": "E1"}]}) is None


def test_a_ranking_needs_three_to_six_items():
    items = [{"label": str(v), "value": v, "fact": "E1"} for v in (10, 12, 15)]
    assert len(scene({"kind": "ranking", "title": "t", "unit": "%", "items": items})["items"]) == 3
    assert scene({"kind": "ranking", "title": "t", "unit": "%", "items": items[:2]}) is None


def test_a_line_keeps_its_held_points_and_its_mark_inside_the_line():
    pts = [{"label": "9am", "value": 10, "fact": "E1"}, {"label": "11am", "value": 12, "fact": "E1"}, {"label": "2pm", "value": 15, "fact": "E1"}]
    got = scene({"kind": "line", "title": "A day of rises", "unit": "%", "points": pts, "mark": 9})
    assert [p["value"] for p in got["points"]] == [10, 12, 15] and got["mark"] == 2
    assert scene({"kind": "line", "title": "t", "unit": "%", "points": pts[:2]}) is None
    assert scene({"kind": "line", "title": "t", "unit": "%", "points": pts[:2] + [{"label": "x", "value": 99, "fact": "E1"}]}) is None


def test_a_comparison_needs_a_held_number_on_both_sides():
    """Half a comparison is an empty orange block (the dollar's dry plan, 15 Nov 2026: "Global Trade" with nothing)."""
    both = scene({"kind": "versus", "title": "Who won", "left": {"name": "George Soros", "number": "$1 billion", "fact": "E2", "note": "profit"},
                  "right": {"name": "The Treasury", "number": "$24 billion", "fact": "E2", "note": "spent"}})
    assert both["left"]["number"] == "$1 billion" and both["right"]["number"] == "$24 billion"
    assert scene({"kind": "versus", "title": "Who won", "left": {"name": "George Soros", "number": "$1 billion", "fact": "E2", "note": "profit"},
                  "right": {"name": "The Treasury", "number": "$99 billion", "fact": "E2", "note": "spent"}}) is None
    assert scene({"kind": "versus", "title": "t", "left": {"name": "Gold coins"}, "right": {"name": "Paper notes"}}) is None


def test_a_timeline_keeps_only_dates_the_story_holds_and_needs_two():
    got = scene({"kind": "timeline", "events": [{"date": "October 1990", "text": "Britain joins the ERM", "on": "joined"},
                                                {"date": "1985", "text": "made up", "on": "x"},
                                                {"date": "September 1992", "text": "Britain leaves", "on": "left"}]})
    assert [e["date"] for e in got["events"]] == ["October 1990", "September 1992"]
    assert scene({"kind": "timeline", "events": [{"date": "1990", "text": "a"}, {"date": "1985", "text": "b"}]}) is None


def test_a_flow_names_both_ends_with_known_icons_and_a_held_amount():
    got = scene({"kind": "flow", "source": {"name": "Bank of England", "icon": "building-bank"}, "target": {"name": "Traders", "icon": "spaceship"},
                 "amount": "$24 billion", "fact": "E2", "label": "reserves sold"})
    assert got["source"] == {"name": "Bank of England", "icon": "building-bank"} and got["target"]["icon"] == "circle" and got["amount"] == "$24 billion"
    assert scene({"kind": "flow", "source": {"name": "A"}, "target": {}, "amount": "$24 billion", "fact": "E2"}) is None


def test_a_document_marks_words_its_fact_really_holds():
    got = scene({"kind": "document", "fact": "E2", "mark": "a profit of about $1 billion"})
    assert got["source"] == "Economics Help" and got["mark"] == "a profit of about $1 billion" and got["mark"] in got["quote"]
    assert scene({"kind": "document", "fact": "E2", "mark": "a loss"}) is None


def test_a_title_is_a_short_question_or_statement():
    assert scene({"kind": "title", "text": "So why did it fail?"}) == {"kind": "title", "text": "So why did it fail?"}
    assert scene({"kind": "title", "text": ""}) is None and scene({"kind": "title", "text": "x" * 120}) is None


def test_footage_is_a_search_for_real_activity_and_the_old_kinds_are_gone():
    assert scene({"kind": "footage", "search": "trading floor", "place": "London"}) == {"kind": "footage", "search": "trading floor", "place": "London"}
    assert scene({"kind": "footage", "search": ""}) is None and scene({"kind": "footage", "search": "x" * 90}) is None
    assert scene({"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "place": "London"}) is None
    assert scene({"kind": "photo", "search": "x"}) is None
    assert "footage" not in kinds.PLANNED and "footage" not in kinds.DRAWN  # old plans still draw it; new ones draw instead (16 Nov 2026)


def test_a_map_and_a_portrait_keep_their_v2_shape():
    assert scene({"kind": "map", "places": ["London", "Frankfurt"], "route": ["London", "Frankfurt"]}) == {"kind": "map", "places": ["London", "Frankfurt"], "route": ["London", "Frankfurt"]}
    assert scene({"kind": "portrait", "entity": "John Major"}) == {"kind": "portrait", "entity": "John Major", "place": "London"}
    assert scene({"kind": "map", "places": []}) is None and scene({"kind": "portrait"}) is None


def test_text_over_its_limit_is_refused_never_cut():
    """"16 September 1992" cut to 16 characters read 199."""
    got = scene({"kind": "timeline", "events": [{"date": "16 September 1992", "text": "Rates raised"}, {"date": "October 1990", "text": "Joined"}]})
    assert [e["date"] for e in got["events"]] == ["16 September 1992", "October 1990"]
    assert scene({"kind": "versus", "title": "t", "left": {"name": "A" * 31}, "right": {"name": "B"}}) is None
    bars = [{"label": "L" * 21, "value": 10, "fact": "E1"}, {"label": "After", "value": 12, "fact": "E1"}]
    assert scene({"kind": "bars", "title": "t", "unit": "%", "bars": bars}) is None


def test_a_list_of_fact_ids_is_no_fact_not_a_crash():
    """Review, 10 Nov 2026: "fact": ["E1", "E2"] raised TypeError (unhashable list) and lost the whole plan."""
    for raw in ({"kind": "counter", "number": "$24 billion", "label": "x", "fact": ["E1", "E2"]},
                {"kind": "versus", "title": "t", "left": {"name": "A", "number": "$1 billion", "fact": ["E2"]}, "right": {"name": "B"}},
                {"kind": "document", "fact": ["E1"], "mark": "raised"},
                {"kind": "flow", "source": {"name": "A"}, "target": {"name": "B"}, "amount": "$24 billion", "fact": ["E2"]},
                {"kind": "bars", "title": "t", "unit": "%", "bars": [{"label": "a", "value": 10, "fact": ["E1"]}, {"label": "b", "value": 12, "fact": ["E1"]}]}):
        scene(raw)  # no exception
    assert scene({"kind": "counter", "number": "$24 billion", "label": "x", "fact": ["E1", "E2"]}) is None


def test_a_number_longer_than_a_number_is_refused():
    """A 30-character number did not fit a counter at its smallest size; numbers are short ("$24 billion")."""
    assert scene({"kind": "counter", "number": "$24 billion of the reserves", "label": "x", "fact": "E2"}) is None
    assert scene({"kind": "counter", "number": "$24 billion", "label": "x", "fact": "E2"}) is not None


def test_each_element_keeps_the_words_it_arrives_on():
    got = scene({"kind": "bars", "title": "Rates", "unit": "%", "bars": [{"label": "Before", "value": 10, "fact": "E1", "on": "from 10%"},
                                                                       {"label": "After", "value": 12, "fact": "E1", "on": "to 12%"}]})
    assert [b.get("on") for b in got["bars"]] == ["from 10%", "to 12%"]
    got = scene({"kind": "versus", "title": "t", "left": {"name": "Soros", "number": "$1 billion", "fact": "E2", "on": "Soros made"},
                 "right": {"name": "The Treasury", "number": "$24 billion", "fact": "E2", "on": "Treasury spent"}})
    assert (got["left"]["on"], got["right"]["on"]) == ("Soros made", "Treasury spent")
    assert scene({"kind": "counter", "number": "$24 billion", "label": "x", "fact": "E2", "on": "24 billion"})["on"] == "24 billion"


def test_the_planner_is_asked_for_the_words_each_element_arrives_on():
    from studio.production import scenes
    for kind in ("bars", "ranking", "versus", "flow", "counter"):
        line = next(x for x in scenes.PROMPT.splitlines() if f'"kind":"{kind}"' in x)
        assert '"on":' in line, kind


def test_a_counter_says_what_it_counts():
    pack = [{"id": "E1", "quote": "Soros made £1 billion."}]
    assert kinds.scene({"kind": "counter", "number": "£1 billion", "label": "", "fact": "E1"}, pack, "s", "Soros made £1 billion.", "London") is None
    assert kinds.scene({"kind": "counter", "number": "£1 billion", "label": "Soros's profit", "fact": "E1"}, pack, "s", "Soros made £1 billion.", "London")


# --- visuals v4 (the owner, 15 Nov 2026: "looks like a website or a slideshow") ------------------------------------
# The film of 15 Nov planned 34 of 179 scenes as icon discs joined by a verb ("APPLE -> DEFEND -> ACCESSORIES") and
# showed 9 photographs. A drawing now earns its place with a number; the film's own photographs carry the rest.
PICS = [{"id": "P1", "image": "assets/picture_01.jpg", "credit": "c1", "caption": "The Bank of England building", "source_title": "File:B.jpg"},
        {"id": "P2", "image": "assets/picture_02.jpg", "credit": "c2", "caption": "Pound notes", "source_title": "File:N.jpg"}]


def pic(raw):
    return kinds.scene(raw, PACK, SAID, SAID, "London", PICS)


def test_icon_scenes_are_never_planned_any_more():
    assert scene({"kind": "icons", "actors": [{"name": "Traders", "icon": "users"}, {"name": "The pound", "icon": "currency-pound"}], "action": "sell"}) is None


def test_a_flow_is_drawn_only_for_money_moving_with_an_amount_its_fact_holds():
    ends = {"source": {"name": "Treasury", "icon": "building-bank"}, "target": {"name": "Markets", "icon": "users"}}
    assert scene({"kind": "flow", **ends, "label": "rates"}) is None
    assert scene({"kind": "flow", **ends, "amount": "$7 trillion", "fact": "E2"}) is None
    assert scene({"kind": "flow", **ends, "amount": "$24 billion", "fact": "E2"})["amount"] == "$24 billion"


def test_a_picture_is_framed_and_moved_as_the_planner_chose_from_known_ones():
    got = pic({"kind": "picture", "picture": "P1", "frame": "inset", "move": "left"})
    assert got["frame"] == "inset" and got["move"] == "left"
    plain = pic({"kind": "picture", "picture": "P1", "frame": "hologram", "move": "spin"})
    assert plain["frame"] == "full" and plain["move"] == "push"


def test_a_split_picture_carries_a_number_only_when_its_fact_holds_it():
    got = pic({"kind": "picture", "picture": "P1", "frame": "split", "number": "$24 billion", "label": "reserves spent", "fact": "E2"})
    assert got["frame"] == "split" and got["number"] == "$24 billion" and got["label"] == "reserves spent" and got["facts"] == ["E2"]
    wrong = pic({"kind": "picture", "picture": "P1", "frame": "split", "number": "$30 billion", "label": "reserves spent", "fact": "E2"})
    assert wrong["frame"] == "full" and "number" not in wrong and "label" not in wrong  # the picture is still shown


def test_two_of_the_films_pictures_stand_side_by_side():
    got = pic({"kind": "picture", "picture": "P1", "frame": "duo", "with": "P2"})
    assert got["frame"] == "duo" and got["with"] == "P2" and got["image2"] == "assets/picture_02.jpg" and got["credit2"] == "c2"
    assert pic({"kind": "picture", "picture": "P1", "frame": "duo", "with": "P1"})["frame"] == "full"
    assert pic({"kind": "picture", "picture": "P1", "frame": "duo", "with": "P7"})["frame"] == "full"


def test_the_planner_is_told_its_channel_and_the_films_direction_and_never_offered_icons():
    from studio.production import scenes
    from types import SimpleNamespace
    ch = SimpleNamespace(name="Skyward", niche="space and astronomy explainers", format="explainer")
    script = {"chapters": [{"sentences": [{"text": "x", "sources": []}]}]}
    got = scenes.prompt_for(script, [], PICS, None, ch, {"look": "Telescope glass and cold light.", "motifs": ["James Webb mirror"]})
    assert "Skyward (space and astronomy explainers)" in got and "Telescope glass and cold light." in got and "James Webb mirror" in got
    assert "money and economics" not in got and '"kind":"icons"' not in got and '"frame"' in got


def test_a_picture_with_an_untrue_label_keeps_its_picture_and_loses_its_words(monkeypatch):
    from studio.production import scenes
    from studio.providers import llm
    split = {**pic({"kind": "picture", "picture": "P1", "frame": "split", "number": "$24 billion", "label": "reserves left", "fact": "E2"}), "start": 0, "end": 4}
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"unsupported": ["0.label"]})
    got, wrong = scenes.judged([split], PACK, {"chapters": [{"sentences": [{"text": SAID}]}]})
    assert got[0]["kind"] == "picture" and got[0]["frame"] == "full" and "label" not in got[0] and "number" not in got[0] and wrong


def test_the_planner_is_told_which_photographs_are_objects():
    from studio.production import scenes
    photos = [{"id": "P1", "caption": "A $100 note", "image": "a", "object": True}, {"id": "P2", "caption": "Wall Street", "image": "b"}]
    text = scenes.prompt_for({"chapters": [{"sentences": [{"text": "x", "sources": []}]}]}, PACK, photos)
    assert "P1: A $100 note (an object on plain ground" in text and "P2: Wall Street (" not in text


def test_a_counter_never_shows_a_range_or_a_tilde_cut_into_its_unit():
    """The dollar's fourth dry plan counted "15 -20%" and "25 ~%" (15 Nov 2026)."""
    pack = [{"id": "E1", "quote": "A 15-20% downside, as yuan settlement rose to ~28% in 2025.", "source": "S", "url": "u"}]
    said = "A 15-20% downside, as yuan settlement rose to ~28% in 2025."
    assert kinds.scene({"kind": "counter", "number": "15-20%", "label": "projected downside", "fact": "E1"}, pack, "s", said, "") is None
    got = kinds.scene({"kind": "counter", "number": "~28%", "label": "yuan settlement", "fact": "E1"}, pack, "s", said, "")
    assert got["value"] == 28.0 and got["unit"] == "%" and got["number"] == "28%"


def test_a_year_is_never_counted_up_like_an_amount():
    """The dollar's fourth dry plan counted "1914" as a "price stability anchor" (15 Nov 2026)."""
    pack = [{"id": "E1", "quote": "Between 1914 and 1933 the dollar was anchored.", "source": "S", "url": "u"}]
    assert kinds.scene({"kind": "counter", "number": "1914", "label": "price stability anchor", "fact": "E1"}, pack, "s", pack[0]["quote"], "") is None
