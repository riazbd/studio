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


def test_versus_drops_an_unheld_number_but_keeps_both_sides():
    got = scene({"kind": "versus", "title": "Who won", "left": {"name": "George Soros", "number": "$1 billion", "fact": "E2", "note": "profit"},
                 "right": {"name": "The Treasury", "number": "$99 billion", "fact": "E2", "note": "spent"}})
    assert got["left"]["number"] == "$1 billion" and "number" not in got["right"] and got["right"]["name"] == "The Treasury"
    assert scene({"kind": "versus", "title": "t", "left": {"name": "A"}, "right": {}}) is None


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
    assert "amount" not in scene({"kind": "flow", "source": {"name": "A"}, "target": {"name": "B"}, "amount": "$7 trillion", "fact": "E2"})
    assert scene({"kind": "flow", "source": {"name": "A"}, "target": {}}) is None


def test_a_document_marks_words_its_fact_really_holds():
    got = scene({"kind": "document", "fact": "E2", "mark": "a profit of about $1 billion"})
    assert got["source"] == "Economics Help" and got["mark"] == "a profit of about $1 billion" and got["mark"] in got["quote"]
    assert scene({"kind": "document", "fact": "E2", "mark": "a loss"}) is None


def test_icons_need_two_to_four_actors_and_a_known_action():
    got = scene({"kind": "icons", "actors": [{"name": "Traders", "icon": "users"}, {"name": "The pound", "icon": "currency-pound"}], "action": "sell"})
    assert got["actors"][1]["icon"] == "currency-pound" and got["action"] == "sell"
    assert scene({"kind": "icons", "actors": [{"name": "A", "icon": "users"}, {"name": "B", "icon": "x"}], "action": "dance"})["action"] == "move"
    assert scene({"kind": "icons", "actors": [{"name": "A", "icon": "users"}], "action": "sell"}) is None


def test_a_title_is_a_short_question_or_statement():
    assert scene({"kind": "title", "text": "So why did it fail?"}) == {"kind": "title", "text": "So why did it fail?"}
    assert scene({"kind": "title", "text": ""}) is None and scene({"kind": "title", "text": "x" * 120}) is None


def test_the_planner_never_emits_archive_footage_or_photo():
    assert scene({"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "place": "London"}) == {"kind": "map", "places": ["London"]}
    assert scene({"kind": "footage", "search": "trading floor", "place": "London"}) == {"kind": "map", "places": ["London"]}
    assert scene({"kind": "photo", "search": "x"}) is None and scene({"kind": "archive", "entity": "x"}) is None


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
    got = scene({"kind": "icons", "actors": [{"name": "Traders", "icon": "users", "on": "dealers"}, {"name": "The pound", "icon": "currency-pound"}], "action": "sell"})
    assert [a.get("on") for a in got["actors"]] == ["dealers", None]
    got = scene({"kind": "versus", "title": "t", "left": {"name": "Soros", "on": "Soros made"}, "right": {"name": "The Treasury", "on": "Treasury spent"}})
    assert (got["left"]["on"], got["right"]["on"]) == ("Soros made", "Treasury spent")
    assert scene({"kind": "counter", "number": "$24 billion", "label": "x", "fact": "E2", "on": "24 billion"})["on"] == "24 billion"


def test_the_planner_is_asked_for_the_words_each_element_arrives_on():
    from studio.production import scenes
    for kind in ("bars", "ranking", "versus", "icons", "flow", "counter"):
        line = next(x for x in scenes.PROMPT.splitlines() if f'"kind":"{kind}"' in x)
        assert '"on":' in line, kind


def test_a_counter_says_what_it_counts():
    pack = [{"id": "E1", "quote": "Soros made £1 billion."}]
    assert kinds.scene({"kind": "counter", "number": "£1 billion", "label": "", "fact": "E1"}, pack, "s", "Soros made £1 billion.", "London") is None
    assert kinds.scene({"kind": "counter", "number": "£1 billion", "label": "Soros's profit", "fact": "E1"}, pack, "s", "Soros made £1 billion.", "London")
