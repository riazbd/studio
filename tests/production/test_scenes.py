"""The v2 shot planner (research, 9 Nov 2026): 3-5 s states of an on-subject picture with information laid over it on
the words it names. It replaces the planner that padded every long shot with generic stock (65% of the first film)."""
import statistics

from studio.production import scenes

PACK = [{"id": "E1", "quote": "On 16 September 1992 the Bank of England raised its base rate from 10% to 12%, then promised 15%.", "source": "BBC", "url": "u"},
        {"id": "E2", "quote": "George Soros made a profit of about $1 billion.", "source": "Economics Help", "url": "u"}]
SCRIPT = {"title": "T", "chapters": [
    {"title": "One", "sentences": [
        {"text": "On 16 September 1992, Norman Lamont raised Britain's interest rate to 12% before lunch.", "sources": ["E1"]},
        {"text": "But George Soros had already bet against the pound, and he was not alone in London that morning.", "sources": ["E2"]}]},
    {"title": "Two", "sentences": [
        {"text": "By evening the government gave up, and Soros walked away with about $1 billion in profit.", "sources": ["E2"]}]}]}


def words_for(script, per=0.35):
    out, t = [], 0.0
    for c in script["chapters"]:
        for s in c["sentences"]:
            for w in s["text"].split():
                out.append({"word": w, "start": round(t, 2), "end": round(t + per - 0.05, 2)})
                t += per
    return out, t


WORDS, SECONDS = words_for(SCRIPT)


def plan(beats, place="London"):
    return scenes.build({"place": place, "beats": beats}, SCRIPT, PACK, WORDS, SECONDS)


def test_a_beat_starts_on_the_first_of_its_own_words():
    got = plan([{"sentence": 0, "from": "On 16 September", "base": {"kind": "map", "places": ["London"]}},
                {"sentence": 1, "from": "George Soros had", "base": {"kind": "portrait", "entity": "George Soros", "place": "London"}}])
    first = len(SCRIPT["chapters"][0]["sentences"][0]["text"].split())
    soros = next(x for x in got if x.get("entity") == "George Soros")
    assert got[0]["start"] == 0 and abs(soros["start"] - (first + 1) * 0.35) < 0.01


def test_overlay_times_follow_the_words_they_name():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]},
                 "overlays": [{"type": "label", "text": "16 September 1992", "on": "16 September 1992", "style": "date"}]}])
    assert abs(got[0]["overlays"][0]["at"] - 1 * 0.35) < 0.01


def test_a_tiny_beat_merges_into_the_one_before():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "archive", "entity": "A", "search": "A", "place": "London"}},
                {"sentence": 0, "from": "16 September", "base": {"kind": "archive", "entity": "B", "search": "B", "place": "London"}}])
    assert len(got) == 1 or got[0]["end"] - got[0]["start"] >= 2.5


def test_a_chart_value_no_fact_holds_is_dropped_but_the_beat_stays():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]},
                 "overlays": [{"type": "chart", "title": "Rates rose", "unit": "%", "on": "12%", "bars": [{"label": "Morning", "value": 10, "fact": "E1"}, {"label": "Noon", "value": 13, "fact": "E1"}]},
                              {"type": "chart", "title": "Rate hit 15%", "unit": "%", "on": "12%", "bars": [{"label": "Morning", "value": 10, "fact": "E1"}, {"label": "Later", "value": 15, "fact": "E1"}]}]}])
    charts = [o for s in got for o in s.get("overlays", []) if o["type"] == "chart"]
    assert [c["title"] for c in charts] == ["Rate hit 15%"]


def test_a_headline_quotes_its_fact_and_names_its_source():
    got = plan([{"sentence": 2, "from": "By evening", "base": {"kind": "paper"},
                 "overlays": [{"type": "headline", "fact": "E2", "mark": "a profit of about $1 billion", "on": "Soros walked"}]}])
    h = [o for s in got for o in s.get("overlays", []) if o["type"] == "headline"][0]
    assert h["source"] == "Economics Help" and "a profit of about $1 billion" in h["title"] and h["mark"] == "a profit of about $1 billion"


def test_a_new_chapter_dissolves_in():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "map", "places": ["Paris"]}}])
    assert not got[0].get("dissolve") and got[-1].get("dissolve")


def test_every_moment_is_covered_once_in_order():
    got = plan([{"sentence": 1, "from": "But", "base": {"kind": "map", "places": ["London"]}}])
    assert got[0]["start"] == 0 and got[-1]["end"] == SECONDS
    assert all(a["end"] == b["start"] for a, b in zip(got, got[1:]))


def test_a_portrait_never_carries_its_own_name_again_as_a_label():
    got = plan([{"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros", "place": "London"},
                 "overlays": [{"type": "label", "text": "George Soros", "on": "George Soros", "style": "name"}]}])
    soros = [s for s in got if s.get("entity") == "George Soros"]
    assert soros and not any(o.get("text") in ("George Soros", "Soros", "George") for s in soros for o in s["overlays"])


def test_a_counter_with_no_unit_is_kept():
    """A bare number crashed the second pilot's planner: an empty unit was taken for a currency sign."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]},
                 "overlays": [{"type": "counter", "number": "16", "label": "September", "fact": "E1", "on": "16 September"}]}])
    c = [o for s in got for o in s["overlays"] if o["type"] == "counter"]
    assert c and c[0]["value"] == 16 and c[0]["unit"] == ""


def test_a_counter_with_no_digits_is_dropped():
    """"Billions" was drawn as 0 in the second pilot."""
    got = plan([{"sentence": 2, "from": "By evening", "base": {"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "place": "London"},
                 "overlays": [{"type": "counter", "number": "Billions", "label": "Marks spent", "fact": "E2", "on": "Soros"}]}])
    assert not [o for s in got for o in s["overlays"] if o["type"] == "counter"]


def test_a_capitalised_word_is_never_made_into_a_label():
    """"MARKS" (from Deutsche Marks) appeared as a label in the second pilot."""
    spoken = [x[1] for x in scenes._spoken(SCRIPT, *scenes._token_times(SCRIPT, WORDS, SECONDS))]
    assert spoken and all(any(ch.isdigit() for ch in x) for x in spoken)


def test_a_long_photo_is_cut_in_two_for_a_second_photograph():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "portrait", "entity": "Norman Lamont", "place": "London"}}])
    lamont = [s for s in got if s.get("entity") == "Norman Lamont"]
    assert len(lamont) >= 2 and all(s["end"] - s["start"] <= scenes.LONG_STATE for s in lamont)


def test_a_long_map_is_not_cut():
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]}}])
    assert len(got) == 1


def test_the_same_map_twice_in_a_row_becomes_one_flight():
    """The third pilot flew into London twice in a row."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]}},
                {"sentence": 1, "from": "But George", "base": {"kind": "map", "places": ["London"]}}])
    assert len(got) == 1 and got[0]["end"] == SECONDS


def test_a_bare_page_shows_its_first_overlay_at_once():
    got = plan([{"sentence": 2, "from": "By evening", "base": {"kind": "paper"},
                 "overlays": [{"type": "headline", "fact": "E2", "mark": "a profit of about $1 billion", "on": "profit"}]}])
    page = next(s for s in got if s["kind"] == "paper")
    assert min(o["at"] for o in page["overlays"]) <= page["start"] + .2 + 1e-6


def test_a_person_is_shown_the_first_time_the_story_names_them():
    """The fourth pilot named John Major and George Soros over pictures of buildings."""
    script = {**SCRIPT, "beats": {"people": "Norman Lamont, and George Soros."}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 1, "from": "But George", "base": {"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "place": "London"}}]},
                       script, PACK, WORDS, SECONDS)
    assert any(s["kind"] == "portrait" and s["entity"] == "George Soros" for s in got)


def test_headlines_are_at_most_one_every_fifteen_seconds_and_never_beside_a_chart():
    states = [{"start": 0, "end": 4, "overlays": [{"type": "headline", "at": 1}]},
              {"start": 4, "end": 8, "overlays": [{"type": "headline", "at": 5}]},
              {"start": 16, "end": 20, "overlays": [{"type": "headline", "at": 17}, {"type": "chart", "at": 17.5}]},
              {"start": 20, "end": 24, "overlays": [{"type": "headline", "at": 21}]}]
    got = scenes._few_headlines(states)
    assert [o["at"] for s in got for o in s["overlays"] if o["type"] == "headline"] == [1, 21]


def test_a_map_flies_in_once_and_the_second_visit_is_already_landed():
    """The fifth pilot flew into London three times."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London, UK"]}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros", "place": "London"}},
                {"sentence": 1, "from": "and he", "base": {"kind": "map", "places": ["London"]}}])
    maps = [s for s in got if s["kind"] == "map"]
    assert len(maps) == 2 and not maps[0].get("again") and maps[1]["again"]


def test_a_person_is_shown_when_first_named_even_with_no_beat_on_their_sentence():
    """The sixth pilot's plan had no beat starting on John Major's sentence, so he was a label over a map."""
    script = {**SCRIPT, "beats": {"people": "George Soros"}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]}}]}, script, PACK, WORDS, SECONDS)
    soros_at = WORDS[[w["word"] for w in WORDS].index("Soros")]["start"]
    on = next(s for s in got if s["start"] <= soros_at < s["end"])
    assert on["kind"] == "portrait" and on["entity"] == "George Soros"


def test_a_blank_page_never_stands_alone():
    got = scenes._no_blanks([{"kind": "map", "start": 0, "end": 4, "overlays": []}, {"kind": "paper", "start": 4, "end": 8, "overlays": []}])
    assert len(got) == 1 and got[0]["end"] == 8


def test_a_name_said_over_another_persons_face_cuts_to_its_own_face():
    """The seventh pilot labelled John Major's photo "Norman Lamont"."""
    script = {**SCRIPT, "beats": {"people": "Norman Lamont, George Soros"}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "base": {"kind": "portrait", "entity": "Margaret Thatcher", "place": "London"},
                        "overlays": [{"type": "label", "text": "Norman Lamont", "on": "Norman Lamont", "style": "name"}]}]}, script, PACK, WORDS, SECONDS)
    at = WORDS[[w["word"] for w in WORDS].index("Lamont")]["start"]
    on = next(s for s in got if s["start"] <= at < s["end"])
    assert on["entity"] == "Norman Lamont"
    assert not any(s.get("entity") == "Margaret Thatcher" and "lamont" in str(o.get("text", "")).lower() for s in got for o in s["overlays"])


def test_a_map_come_back_to_is_already_landed_and_a_third_visit_is_a_page():
    states = [{"kind": "map", "places": ["London"], "overlays": [{"type": "label", "at": 1}]}, {"kind": "map", "places": ["London, UK"], "overlays": [{"type": "label", "at": 5}]},
              {"kind": "map", "places": ["London"], "overlays": [{"type": "label", "at": 9}]}]
    got = scenes._maps_once(states)
    assert [s["kind"] for s in got] == ["map", "map", "paper"] and got[1]["again"] and not got[0].get("again")


def test_a_long_drawn_scene_gets_labels_on_the_numbers_said_during_it():
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}}])
    labels = [o["text"] for s in got for o in s["overlays"] if o["type"] == "label"]
    assert any(ch.isdigit() for t in labels for ch in t) and not any(s["kind"] in ("footage", "archive") for s in got)


def test_a_footage_beat_keeps_its_search_and_never_becomes_the_storys_map():
    """Real activity in motion is shown as it is (visuals v5, 15 Nov 2026); a clip the judge refuses later leaves the scene
    before on screen, never the story's map (assets)."""
    got = plan([{"sentence": 1, "from": "But", "base": {"kind": "footage", "search": "London trading floor", "place": "London"}}])
    clip = next(s for s in got if s["kind"] == "footage")
    assert clip["search"] == "London trading floor" and not any(s["kind"] == "map" for s in got)


def test_a_timeline_event_arrives_when_its_words_are_said_even_in_a_later_sentence():
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "timeline", "events": [
        {"date": "16 September 1992", "text": "Rates raised", "on": "raised Britain's"},
        {"date": "1992", "text": "Soros profits", "on": "Soros walked away"}]}}])
    t = next(s for s in got if s["kind"] == "timeline")
    walked = WORDS[[w["word"] for w in WORDS].index("walked") - 1]["start"]  # "Soros walked away": Soros
    assert [e["text"] for e in t["events"]] == ["Rates raised", "Soros profits"]
    assert abs(t["events"][0]["at"] - WORDS[[w["word"] for w in WORDS].index("raised")]["start"]) < .01
    assert abs(t["events"][1]["at"] - walked) < .01


def test_a_beat_whose_scene_fails_its_check_is_dropped_not_shown_as_cut_text():
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                {"sentence": 1, "from": "But George", "scene": {"kind": "counter", "number": "$99 billion", "label": "x", "fact": "E2"}}])
    assert not any(s.get("card") for s in got) and all(s["kind"] != "counter" for s in got)


def _planning(store, monkeypatch, replies):
    from conftest import TOPIC
    from studio.core import jsonio
    from studio.providers import llm
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "script.json", SCRIPT)
    jsonio.write(wd / "evidence.json", PACK)
    jsonio.write(wd / "audio" / "words.json", {"words": WORDS, "seconds": SECONDS})
    monkeypatch.setattr(scenes.direction, "run", lambda store, p: {"grade": "natural", "motifs": []})  # its own tests: test_direction
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or replies[min(len(asked) - 1, len(replies) - 1)])
    return p, wd, asked


def test_each_minute_is_asked_once_and_code_builds_the_plan_whatever_it_gets(store, monkeypatch):
    """The owner, 11 Nov 2026: the code makes the video by the rules; a plan is never refused and asked again."""
    bad = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}}]}
    p, wd, asked = _planning(store, monkeypatch, [bad])
    monkeypatch.setattr(scenes, "filler", lambda *a, **k: (lambda a, b, around: None))  # nothing of the film's own to cut a hold with
    from studio.core import jsonio
    got = scenes.run(store, p)
    plan = jsonio.read(wd / "shots.json", {})
    assert len([a for a in asked if a.startswith("You are the film editor")]) == 1
    assert got["shots"] == len(plan["shots"]) >= 1 and plan["look"]["palette"] and all("layout" in s for s in plan["shots"])


PEOPLE = {**SCRIPT, "beats": {"people": "Norman Lamont, George Soros"}}


def test_a_portrait_is_only_ever_of_a_person_the_story_names():
    """Review, 10 Nov 2026: a portrait of "Bank of England" fetched that article's lead photograph, a building."""
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                                         {"sentence": 2, "from": "By evening", "scene": {"kind": "portrait", "entity": "Bank of England"}}]},
                       PEOPLE, PACK, WORDS, SECONDS)
    assert not any(s.get("kind") == "portrait" and s.get("entity") == "Bank of England" for s in got)


def test_a_drawn_scene_carries_no_overlays_its_own_drawing_would_sit_under():
    """Review: a label overlay covered a chart's title and its axis labels."""
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "bars", "title": "Rates", "unit": "%",
                                                         "bars": [{"label": "Before", "value": 10, "fact": "E1"}, {"label": "After", "value": 12, "fact": "E1"}]},
                 "overlays": [{"type": "label", "text": "16 September 1992", "on": "16 September 1992", "style": "date"}]}])
    bars = [s for s in got if s["kind"] == "bars"]
    assert bars and all(s["overlays"] == [] for s in bars)


def test_timeline_events_arrive_inside_their_own_scene():
    """Review: an event timed to a word three sentences on arrived after its scene had gone, its sound over the next."""
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "timeline", "events": [
                    {"date": "16 September 1992", "text": "Rates raised", "on": "raised Britain's"},
                    {"date": "1992", "text": "Soros profits", "on": "Soros walked away"}]}},
                {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}}])
    t = next(s for s in got if s["kind"] == "timeline")
    assert all(t["start"] <= e["at"] <= t["end"] - 0.5 for e in t["events"]), (t["start"], t["end"], [e["at"] for e in t["events"]])


def test_documents_are_spaced_like_headlines():
    """Headlines came at most one every 15 s (the fourth pilot showed six in a minute); a document is v3's headline."""
    doc = {"kind": "document", "fact": "E1", "mark": "raised its base rate"}
    got = plan([{"sentence": 0, "from": "On", "scene": doc}, {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}},
                {"sentence": 2, "from": "By evening", "scene": {**doc, "mark": "promised 15%"}}])
    docs = [s for s in got if s["kind"] == "document"]
    assert len(docs) == 1 or all(b["start"] - a["start"] >= scenes.HEADLINE_EVERY for a, b in zip(docs, docs[1:]))


def test_a_date_said_is_shown_whole_never_a_bare_day_number():
    """The tenth pilot showed "16" on its map: the day of "16 September 1992" without its month."""
    spoken = [(text, style) for _, text, style in scenes._spoken(SCRIPT, *scenes._token_times(SCRIPT, WORDS, SECONDS))]
    assert ("16 September 1992", "date") in spoken and not any(text == "16" for text, _ in spoken)


def test_a_number_is_shown_with_what_it_counts_and_a_bare_one_not_at_all():
    script = {"title": "T", "chapters": [{"title": "One", "sentences": [{"text": "He waited 3 days and then 40 more.", "sources": []}]}]}
    words, seconds = words_for(script)
    assert [x[1] for x in scenes._spoken(script, *scenes._token_times(script, words, seconds))] == ["3 days"]


def test_each_element_of_a_drawn_scene_arrives_as_its_words_are_said():
    """The tenth pilot's elements all arrived in a scene's first second and then sat still: 9.6 stills a minute against 3."""
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "bars", "title": "Rates", "unit": "%", "bars": [
        {"label": "Before", "value": 10, "fact": "E1", "on": "On 16 September"}, {"label": "After", "value": 12, "fact": "E1", "on": "to 12%"}]}},
        {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}}])
    bars = next(s for s in got if s["kind"] == "bars")
    said = WORDS[[w["word"] for w in WORDS].index("12%") - 1]["start"]  # "to 12%": the phrase starts on "to"
    assert abs(bars["bars"][1]["at"] - said) < .01 and bars["start"] <= bars["bars"][0]["at"] < bars["bars"][1]["at"]


def test_elements_with_no_words_named_arrive_spread_through_their_scene():
    got = plan([{"sentence": 0, "from": "On", "scene": {"kind": "timeline", "events": [
        {"date": "16 September 1992", "text": "Rates rise to 12%"}, {"date": "1992", "text": "Britain leaves the ERM"}]}},
        {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}}])
    s = next(x for x in got if x["kind"] == "timeline")
    at = [e["at"] for e in s["events"]]
    assert at == sorted(at) and at[0] >= s["start"] and at[-1] <= s["end"] - .5


def test_words_the_facts_do_not_hold_are_taken_off_the_screen_without_asking_again(store, monkeypatch):
    wrong = {"place": "", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                    {"sentence": 1, "from": "But George", "scene": {"kind": "flow", "source": {"name": "Traders", "icon": "users"},
                                                                                   "target": {"name": "Soros", "icon": "user"}, "label": "profits paid",
                                                                                   "amount": "$1 billion", "fact": "E2"}}]}
    p, wd, asked = _planning(store, monkeypatch, [wrong, {"unsupported": ["1.claim"]}])
    monkeypatch.setattr(scenes, "filler", lambda *a, **k: (lambda a, b, around: None))
    from studio.core import jsonio
    scenes.run(store, p)
    shown = jsonio.read(wd / "shots.json", {})["shots"]
    assert len([a for a in asked if a.startswith("You are the film editor")]) == 1
    assert not any(s.get("label") == "profits paid" for s in shown)


def _versus(right_on):
    return {"kind": "versus", "title": "Rate fight", "left": {"name": "Lamont", "note": "Raised rates", "number": "12%", "fact": "E1", "on": "Lamont"},
            "right": {"name": "Soros", "note": "Profit", "number": "$1 billion", "fact": "E2", "on": right_on}}


def test_a_name_said_during_a_drawn_scene_cuts_to_the_face_and_keeps_the_scene():
    """The lab pilot of 10 Nov 2026 lost its "Intervention Battle" scene: Soros was named in it, so the whole scene
    became his photo."""
    script = {**SCRIPT, "beats": {"people": "George Soros"}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": _versus("12%")},
                                                     {"sentence": 2, "from": "By evening", "scene": {"kind": "map", "places": ["London"]}}]},
                       script, PACK, WORDS, SECONDS)
    soros_at = WORDS[[w["word"] for w in WORDS].index("Soros")]["start"]
    fight = next(s for s in got if s.get("title") == "Rate fight")
    face = next(s for s in got if s["kind"] == "portrait" and s["entity"] == "George Soros")
    assert fight["kind"] == "versus" and abs(fight["end"] - soros_at) < .01 and abs(face["start"] - soros_at) < .01
    assert fight["left"]["at"] < fight["right"]["at"] < fight["end"]


def test_a_drawn_scene_still_to_show_its_parts_waits_and_the_face_comes_on_a_later_naming():
    script = {**SCRIPT, "beats": {"people": "George Soros"}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": _versus("pound,")},
                                                     {"sentence": 2, "from": "By evening", "scene": {"kind": "map", "places": ["London"]}}]},
                       script, PACK, WORDS, SECONDS)
    names = [i for i, w in enumerate(WORDS) if w["word"] == "Soros"]
    fight = next(s for s in got if s.get("title") == "Rate fight")
    face = next(s for s in got if s["kind"] == "portrait" and s["entity"] == "George Soros")
    assert fight["kind"] == "versus" and fight["end"] > WORDS[names[0]]["start"]
    assert fight["end"] <= face["start"] <= WORDS[names[1]]["start"] < face["end"]


LAMONT = {"id": "P1", "caption": "Norman Lamont at the Treasury", "image": "assets/picture_01.jpg", "credit": "A / CC BY 2.0", "source_title": "File:L.jpg"}


def test_a_long_hold_is_filled_first_with_an_unshown_photograph_of_what_is_said():
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [{**LAMONT, "id": "P2", "caption": "Tokyo skyline"}, LAMONT])
    got = fill(0.0, 4.0, [])
    assert got["kind"] == "picture" and got["picture"] == "P1" and got["image"] == "assets/picture_01.jpg"


def test_then_with_the_source_itself_marked_where_the_narration_says_it():
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [LAMONT])
    got = fill(0.0, 4.0, [{"kind": "picture", "picture": "P1", "start": 30, "end": 34}])
    assert got["kind"] == "document" and got["fact"] == "E1" and got["mark"] == "On 16 September 1992" and got["mark"] in got["quote"]
    assert got["source"] == "BBC"


def test_never_a_document_within_fifteen_seconds_of_another():
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [])
    assert (fill(0.0, 4.0, [{"kind": "document", "start": 10, "end": 14}]) or {}).get("kind") != "document"
    assert (fill(0.0, 4.0, [{"kind": "paper", "start": 10, "end": 14, "overlays": [{"type": "headline", "at": 11}]}]) or {}).get("kind") != "document"


NEAR_DOC = [{"kind": "document", "start": 10, "end": 14}]  # a document too near for another: photos and documents used up
DRAWN_ALL = [{"kind": "drawing", "shows": x["text"], "start": 900.0, "end": 904.0} for c in SCRIPT["chapters"] for x in c["sentences"]]  # every sentence drawn already


def test_with_no_photo_or_unshown_source_left_a_hold_is_drawn_never_a_card_made_up():
    """Name cards ("Kenneth Rogoff") and number cards ("$25 GOLD COINS") made to fill a hold read as a slideshow of words
    (the dollar's dry plan, 15 Nov 2026). Since 16 Nov a hold is drawn from the words said then, each sentence once;
    with every one drawn, the scene on screen carries on."""
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [])
    got = [fill(a, a + 1.5, NEAR_DOC) for a in [x * 0.5 for x in range(int(SECONDS * 2) - 2)]]
    assert all(g is None or g["kind"] == "drawing" for g in got) and any(got)
    assert all(fill(a, a + 1.5, NEAR_DOC + DRAWN_ALL) is None for a in [x * 0.5 for x in range(int(SECONDS * 2) - 2)])


def test_a_source_already_shown_in_the_film_is_never_offered_again():
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [])
    shown = [{"kind": "document", "fact": "E1", "mark": "raised", "start": 40, "end": 44}]
    got = fill(0.0, 4.0, shown)
    assert got is None or got.get("fact") != "E1"


def test_a_hold_the_films_own_source_can_fill_is_cut_by_code_without_asking_again(store, monkeypatch):
    held = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},  # London too recent to draw again
                                         {"sentence": 1, "from": "But", "scene": {"kind": "title", "text": "Who bet against the pound?"}}]}
    p, wd, asked = _planning(store, monkeypatch, [held])
    from studio.core import jsonio
    scenes.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert len([a for a in asked if a.startswith("You are the film editor")]) == 1
    assert any(s["kind"] == "document" and s["mark"] == "about $1 billion" for s in shots)


def test_a_person_named_as_a_drawn_scene_begins_is_shown_until_its_drawing_arrives():
    """The server pilot of 10 Nov 2026 never showed Norman Lamont: "Chancellor Norman Lamont ordered the Bank to sell
    $24 billion" began a counter whose number came later in the sentence, so no cut fitted."""
    script = {**SCRIPT, "beats": {"people": "Norman Lamont"}}
    counter = {"kind": "counter", "number": "12%", "label": "the new rate", "fact": "E1", "on": "12%"}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": counter},
                                                     {"sentence": 2, "from": "By evening", "scene": {"kind": "map", "places": ["London"]}}]},
                       script, PACK, WORDS, SECONDS)
    twelve = WORDS[[w["word"] for w in WORDS].index("12%")]["start"]
    face, count = got[0], got[1]
    assert (face["kind"], face["entity"], face["start"]) == ("portrait", "Norman Lamont", 0.0) and abs(face["end"] - twelve) < .01
    assert count["kind"] == "counter" and abs(count["start"] - twelve) < .01 and count["number"] == "12%"


def test_a_person_whose_scene_the_judge_dropped_is_still_shown_when_named(store, monkeypatch):
    """The twelfth pilot never showed John Major or Norman Lamont: faces were placed before the words judge, which then
    dropped the scene the name fell in, and the scene before carried on over the name (10 Nov 2026)."""
    from studio.core import jsonio
    flow = {"kind": "flow", "source": {"name": "Traders", "icon": "users"}, "target": {"name": "The pound", "icon": "currency-pound"}, "label": "bets", "on": "pound,",
            "amount": "$1 billion", "fact": "E2"}
    plan = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                         {"sentence": 1, "from": "already bet", "scene": flow},  # Soros named at the map's very end: no face fits
                                         {"sentence": 2, "from": "By evening", "scene": {"kind": "counter", "number": "$1 billion", "label": "profit", "fact": "E2", "on": "$1"}}]}
    p, wd, asked = _planning(store, monkeypatch, [plan])
    from studio.providers import llm
    import re as _re

    def complete(prompt, **k):
        if prompt.startswith("A documentary shows these words"):  # the words judge: the flow's claim is wrong
            return {"unsupported": [m.group(1) for m in _re.finditer(r"^(\d+\.claim): Traders", prompt, _re.M)]}
        return plan
    monkeypatch.setattr(llm, "complete", complete)
    jsonio.write(wd / "script.json", {**SCRIPT, "beats": {"people": "George Soros"}})
    scenes.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    soros_at = WORDS[[w["word"] for w in WORDS].index("Soros")]["start"]
    assert not any(s["kind"] == "flow" for s in shots)
    on = next(s for s in shots if s["start"] <= soros_at + .01 < s["end"])
    assert on["kind"] == "portrait" and on["entity"] == "George Soros"


def test_a_face_is_never_shown_before_its_person_is_named():
    """The fifteenth pilot showed George Soros while the narration still said "speculators" (11 Nov 2026)."""
    script = {**SCRIPT, "beats": {"people": "George Soros"}}
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                                     {"sentence": 0, "from": "raised Britain's", "scene": {"kind": "portrait", "entity": "George Soros"}}]},
                       script, PACK, WORDS, SECONDS)
    soros_at = WORDS[[w["word"] for w in WORDS].index("Soros")]["start"]
    assert all(s["start"] >= soros_at - 1.0 for s in got if s["kind"] == "portrait")


def test_a_person_named_but_never_shown_never_stops_the_plan(store, monkeypatch):
    """The fifteenth pilot named Norman Lamont at the start of a three-second flow and never showed him."""
    from studio.core import jsonio
    flow = {"kind": "flow", "source": {"name": "Treasury", "icon": "building-bank"}, "target": {"name": "Markets", "icon": "users"}, "label": "rates", "on": "12%",
            "amount": "12%", "fact": "E1"}
    without = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                            {"sentence": 0, "from": "Norman Lamont", "scene": flow},
                                            {"sentence": 1, "from": "already bet", "scene": {"kind": "title", "text": "Who bet against the pound?"}},
                                            {"sentence": 2, "from": "By evening", "scene": {"kind": "map", "places": ["London"]}}]}
    with_face = {**without, "beats": without["beats"][:1] + [{"sentence": 0, "from": "Norman Lamont", "scene": {"kind": "portrait", "entity": "Norman Lamont"}}]
                 + without["beats"][2:]}
    p, wd, asked = _planning(store, monkeypatch, [without, with_face])
    jsonio.write(wd / "script.json", {**SCRIPT, "beats": {"people": "Norman Lamont"}})
    scenes.run(store, p)
    planner = [a for a in asked if a.startswith("You are the film editor")]
    assert len(planner) == 1 and jsonio.read(wd / "shots.json", {})["shots"]
    assert any(s.get("entity") == "Norman Lamont" for s in jsonio.read(wd / "shots.json", {})["shots"])


def test_a_long_film_is_planned_a_minute_at_a_time(store, monkeypatch):
    """A 14-minute film planned in one request came back with 6 to 12 scenes a minute, try after try (11 Nov 2026); a
    minute at a time, like the pilots, the planner keeps the pace. Each request names only its own sentences."""
    monkeypatch.setattr(scenes, "CHUNK_WORDS", 6)
    beat = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}}]}
    p, wd, asked = _planning(store, monkeypatch, [beat])
    import contextlib
    from studio.core.errors import CheckFailed
    with contextlib.suppress(CheckFailed):  # one beat is no film; what matters here is what each request was given
        scenes.run(store, p)
    plans = [a for a in asked if a.startswith("You are the film editor")]
    n = len(scenes._flat(SCRIPT))
    assert len(scenes.spans(SCRIPT)) > 1 and len(plans) >= len(scenes.spans(SCRIPT))
    listed = sorted([int(x.split(":")[0]) for x in a.split("Sentences (number: text [fact ids]):\n")[1].splitlines() if x[:1].isdigit()]
                    for a in plans[:len(scenes.spans(SCRIPT))])
    assert listed == [list(range(lo, hi)) for lo, hi in scenes.spans(SCRIPT)]
    assert scenes.spans(SCRIPT)[0][0] == 0 and scenes.spans(SCRIPT)[-1][1] == n


def test_the_minutes_are_asked_at_once_each_starting_on_its_own_key(store, monkeypatch):
    import contextlib
    from studio.core.errors import CheckFailed
    from studio.providers import llm
    monkeypatch.setattr(scenes, "CHUNK_WORDS", 6)
    beat = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}}]}
    p, wd, asked = _planning(store, monkeypatch, [beat])
    firsts = []
    real = llm.complete
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: (firsts.append(getattr(llm._first, "i", 0)) if prompt.startswith("You are the film editor") else None) or real(prompt, **k))
    with contextlib.suppress(CheckFailed):
        scenes.run(store, p)
    assert sorted(set(firsts)) == list(range(len(scenes.spans(SCRIPT))))


def test_a_minute_already_planned_is_never_asked_again_after_the_quota_runs_out(store, monkeypatch):
    """11 Nov 2026: the quota ran out part way through a 14-minute film's minutes, and every try began the plan again,
    spending tomorrow's quota on the minutes it already had."""
    from studio.core.errors import QuotaExhausted
    from studio.providers import llm
    good = {"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "map", "places": ["London"]}},
                                          {"sentence": 1, "from": "But", "scene": {"kind": "portrait", "entity": "George Soros"}}]}
    p, wd, asked = _planning(store, monkeypatch, [good])
    monkeypatch.setattr(scenes, "spans", lambda script: [(0, 1), (1, 3)])
    planner = lambda: [a for a in asked if a.startswith("You are the film editor")]  # noqa: E731

    def first_then_out(prompt, **k):
        if prompt.startswith("You are the film editor") and planner():
            raise QuotaExhausted("every free allowance is used up for now")
        asked.append(prompt)
        return good
    monkeypatch.setattr(llm, "complete", first_then_out)
    monkeypatch.setattr(scenes, "AT_ONCE", 1)
    try:
        scenes.run(store, p)
    except QuotaExhausted:
        pass
    assert len(planner()) == 1
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or good)
    try:
        scenes.run(store, p)
    except Exception:  # noqa: BLE001 - the plan's own rules are not what this test is about
        pass
    assert len(planner()) == 2  # only the minute it did not have


def test_a_filled_photograph_is_framed_and_moved_like_a_planned_one():
    """Four of five photographs in the dollar's dry plan came from the filler with no frame and no move (15 Nov 2026)."""
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [LAMONT])
    got = fill(0.0, 4.0, [])
    assert got["frame"] == "full" and got["move"] in scenes.kinds.MOVES
    note = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [{**LAMONT, "object": True}])(0.0, 4.0, [])
    assert note["frame"] == "inset"


# --- visuals v5: nothing repeats to fill time (the dollar's dry plan, 15 Nov 2026) ----------------------------------

def test_a_map_of_the_same_places_is_drawn_once_in_a_film():
    """The dollar's dry plan drew one orange map of the United States 18 times."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "map", "places": ["London"]}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "map", "places": ["London"]}}])
    assert sum(1 for s in got if s["kind"] == "map") == 1


def test_a_source_is_quoted_once_in_a_film():
    """The dollar's dry plan quoted "the Nixon shock" and "74% see lower dollar holdings" three times each."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "document", "fact": "E1", "mark": "raised its base rate"}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "document", "fact": "E1", "mark": "from 10% to 12%"}}])
    assert sum(1 for s in got if s["kind"] == "document") == 1


def test_scenes_of_other_kinds_are_never_taken_for_repeats():
    """The third dry plan of the dollar (15 Nov 2026) kept 30 of 152 beats: every kind but maps and documents was taken
    for a repeat of the first, and quotes were held for minutes."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "title", "text": "A Wednesday in London"}},
                {"sentence": 0, "from": "Norman Lamont", "base": {"kind": "counter", "number": "12%", "label": "the new rate", "fact": "E1"}},
                {"sentence": 1, "from": "But George", "base": {"kind": "title", "text": "Who bet against the pound?"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "counter", "number": "$1 billion", "label": "his profit", "fact": "E2"}}])
    assert [s["kind"] for s in got if s["kind"] != "portrait"].count("counter") == 2


def test_a_number_is_counted_once_in_a_film():
    """The dollar's fourth dry plan counted "97.0% purchasing power lost" at 8:22 and again at 15:21."""
    got = plan([{"sentence": 0, "from": "Norman Lamont", "base": {"kind": "counter", "number": "12%", "label": "the new rate", "fact": "E1"}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "counter", "number": "12%", "label": "the rate", "fact": "E1"}}])
    assert sum(1 for s in got if s["kind"] == "counter") == 1


TOKYO = {**LAMONT, "id": "P2", "caption": "Tokyo skyline", "image": "assets/picture_02.jpg"}


def test_with_no_photograph_of_what_is_said_another_of_the_films_photographs_fills_the_hold():
    """The dollar's fourth dry plan held one counter 57 s and a title 40 s: nothing matched the words, so nothing cut."""
    got = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [TOKYO])(0.0, 4.0, NEAR_DOC)
    assert got["kind"] == "picture" and got["picture"] == "P2"


def test_a_photograph_shown_long_before_comes_back_rather_than_a_screen_frozen_for_a_minute():
    shown = NEAR_DOC + DRAWN_ALL + [{"kind": "picture", "picture": "P2", "move": "push", "start": 60, "end": 64}]
    got = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [TOKYO])(0.0, 4.0, shown)
    assert got["kind"] == "picture" and got["picture"] == "P2" and got["move"] != "push"


def test_never_a_photograph_that_was_on_screen_moments_before():
    shown = NEAR_DOC + DRAWN_ALL + [{"kind": "picture", "picture": "P2", "start": 6, "end": 9}]
    assert scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [TOKYO])(0.0, 4.0, shown) is None


def test_a_photograph_returns_at_most_three_times_so_a_film_is_never_a_carousel_of_a_dozen_pictures():
    """Replayed with returns unbounded, the dollar's fourth plan showed one photograph eleven times (15 Nov 2026)."""
    shown = NEAR_DOC + DRAWN_ALL + [{"kind": "picture", "picture": "P2", "start": 60.0 * k, "end": 60.0 * k + 4} for k in range(1, 1 + scenes.SHOWN_MOST)]
    assert scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [TOKYO])(0.0, 4.0, shown) is None


def test_a_long_photograph_of_the_film_is_never_halved_into_a_run_of_itself():
    """A portrait cut in two gets a second photograph of the person; the film's own photograph has none, so the halves
    were the same picture under the same move, four cuts running in the dollar's replayed plan (15 Nov 2026)."""
    got = scenes.build({"place": "", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "picture", "picture": "P1"}}]},
                       SCRIPT, PACK, WORDS, SECONDS, [LAMONT])
    assert sum(1 for s in got if s.get("picture") == "P1") == 1


def test_with_every_photograph_used_up_a_hold_is_cut_with_a_drawing_of_the_directors_motif_heard_then():
    """The Panama Canal's plan held a document 47 s and the monarchs' one 28 s: fifteen and eleven photographs had each been
    shown their four times, and the filler had nothing left (16 Nov 2026). The director's motifs are the film's own
    subjects. Footage of them filled holds until the owner turned stock down again; now they are drawn (16 Nov 2026)."""
    used = NEAR_DOC + [{"kind": "picture", "picture": "P2", "start": 60.0 * k, "end": 60.0 * k + 4} for k in range(1, 1 + scenes.SHOWN_MOST)]
    fill = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [TOKYO], motifs=["Tokyo skyline at night", "Bank of England building"])
    got = fill(0.0, 4.0, used)
    assert got["kind"] == "drawing" and got["shows"] in ("Tokyo skyline at night", "Bank of England building")


def test_a_motif_fills_a_hold_at_most_three_times():
    used = NEAR_DOC + [{"kind": "drawing", "shows": "Bank of England building", "start": 100.0 * k, "end": 100.0 * k + 4} for k in range(1, 1 + scenes.MOTIF_FILLS)]
    got = scenes.filler(SCRIPT, PACK, WORDS, SECONDS, [], motifs=["Bank of England building"])(0.0, 4.0, used)
    assert got is None or got["shows"] != "Bank of England building"


def test_a_number_written_another_way_is_still_counted_once():
    """"5.3 US$ million" at 0:07 and "$5.3 million" at 1:43 in the Panama Canal's plan (16 Nov 2026)."""
    got = plan([{"sentence": 0, "from": "Norman Lamont", "base": {"kind": "counter", "number": "12%", "label": "the new rate", "fact": "E1"}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "counter", "number": "12 %", "label": "the rate", "fact": "E1"}}])
    assert sum(1 for s in got if s["kind"] == "counter") == 1


def test_a_title_card_says_its_words_once_in_a_film():
    """"Why Monarch Migration Matters" at 0:30 and again at 16:08 (16 Nov 2026)."""
    got = plan([{"sentence": 0, "from": "On", "base": {"kind": "title", "text": "Why the Pound Fell"}},
                {"sentence": 1, "from": "But George", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": {"kind": "title", "text": "Why the pound fell"}}])
    assert sum(1 for s in got if s["kind"] == "title") == 1


def test_a_photograph_is_never_labelled_with_a_date_or_name_it_does_not_show():
    """"2025" stood on a 1960s photograph of a trading floor and "ABRAHAM LINCOLN" on the Treasury building in the dollar's
    sample (16 Nov 2026): a label on a photograph says the photograph is of it."""
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "picture", "picture": "P1"}}]}, SCRIPT, PACK, WORDS, SECONDS, [LAMONT])
    assert not [o for s in got if s["kind"] == "picture" for o in s["overlays"] if o.get("type") == "label"]


def test_a_planned_label_stays_on_a_photograph_only_when_the_photograph_is_of_it():
    """The planner asked "Abraham Lincoln" over the Treasury building in the dollar's sample (16 Nov 2026)."""
    beat = {"sentence": 0, "from": "On", "scene": {"kind": "picture", "picture": "P1"},
            "overlays": [{"type": "label", "text": "Norman Lamont", "style": "name", "on": "Norman Lamont"},
                         {"type": "label", "text": "George Soros", "style": "name", "on": "On"}]}
    got = scenes.build({"place": "London", "beats": [beat]}, SCRIPT, PACK, WORDS, SECONDS, [LAMONT])
    labels = [o["text"] for s in got if s["kind"] == "picture" for o in s["overlays"] if o.get("type") == "label"]
    assert "George Soros" not in labels


def test_a_name_label_of_a_scene_too_short_to_stand_never_lands_on_the_photograph_it_joins():
    """Lincoln's portrait beat, too short to stand, was joined to the Treasury photograph before it and left its name
    label there (the dollar's sample, 16 Nov 2026). The last pass over the plan takes it off."""
    states = [{"kind": "picture", "caption": "U.S. Treasury Department Building", "start": 0, "end": 8,
               "overlays": [{"type": "label", "text": "Abraham Lincoln", "style": "name", "at": 7.5}, {"type": "label", "text": "Treasury", "at": 2}]},
              {"kind": "map", "start": 8, "end": 12, "overlays": [{"type": "label", "text": "Abraham Lincoln", "at": 9}]}]
    got = scenes._true_labels(states)
    assert [o["text"] for o in got[0]["overlays"]] == ["Treasury"] and got[1]["overlays"][0]["text"] == "Abraham Lincoln"


def test_a_date_one_timeline_showed_is_never_shown_on_another():
    """Two timelines of the Panama Canal's plan both began "1 January 1881" (16 Nov 2026). The second keeps only its new
    dates, and with fewer than two left it is not drawn: the scene before carries on."""
    tl = lambda *ds: {"kind": "timeline", "events": [{"date": d, "text": "Rate raised"} for d in ds]}  # noqa: E731
    got = plan([{"sentence": 0, "from": "On 16 September", "base": tl("16 September 1992", "1992")},
                {"sentence": 1, "from": "But George Soros", "base": {"kind": "portrait", "entity": "George Soros"}},
                {"sentence": 2, "from": "By evening", "base": tl("16 September 1992", "12%")}])
    lines = [s for s in got if s["kind"] == "timeline"]
    assert len(lines) == 1
    got = plan([{"sentence": 0, "from": "On 16 September", "base": tl("16 September 1992", "1992")},
                {"sentence": 2, "from": "By evening", "base": tl("16 September 1992", "10%", "15%")}])
    lines = [s for s in got if s["kind"] == "timeline"]
    assert [[e["date"] for e in s["events"]] for s in lines] == [["16 September 1992", "1992"], ["10%", "15%"]]
