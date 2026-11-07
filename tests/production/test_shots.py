from conftest import TOPIC

from studio.core import jsonio
from studio.providers import llm
from studio.production import shots

PACK = [{"id": "E1", "quote": "In 2023 the canal earned a record US$10.25 billion.", "url": "u", "source": "Ahram"},
        {"id": "E2", "quote": "In 2024 revenue was US$3.99 billion.", "url": "u", "source": "Ahram"},
        {"id": "E3", "quote": "Weekly container ship transits have fallen by 67%, and costs rose.", "url": "u", "source": "UN report"}]
SCRIPT = {"title": "T", "chapters": [{"title": "One", "sentences": [
    {"text": "In 2023 the canal earned $10.25 billion.", "sources": ["E1"]},
    {"text": "A year later it was $3.99 billion.", "sources": ["E2"]},
    {"text": "Container crossings fell by 67%.", "sources": ["E3"]},
    {"text": "So what happened?", "sources": []}]}]}


def words(*spoken, gap=.5):
    out, t = [], 0.0
    for w in " ".join(spoken).split():
        out.append({"word": w, "start": round(t, 2), "end": round(t + gap - .1, 2)})
        t += gap
    return out


def test_each_sentence_gets_the_time_it_is_spoken():
    s = {"chapters": [{"sentences": [{"text": "One two three."}, {"text": "Four five."}]}]}
    got = shots.sentence_times(s, words("one two three four five"), 2.5)
    assert got == [(0.0, 1.5), (1.5, 2.5)]


def test_a_year_read_as_words_does_not_throw_the_timing_off():
    s = {"chapters": [{"sentences": [{"text": "In 2023 it grew."}, {"text": "Then it fell away."}]}]}
    got = shots.sentence_times(s, words("in twenty twenty three it grew then it fell away"), 5.0)
    assert abs(got[1][0] - 3.0) < 0.01  # "then" is the seventh spoken word


def test_a_shot_may_only_show_what_its_fact_says():
    assert shots.problem({"kind": "chart", "title": "Revenue", "unit": "$B", "bars": [{"label": "2023", "value": 10.25, "fact": "E1"}]}, PACK) is None
    assert "99" in shots.problem({"kind": "chart", "title": "Revenue", "unit": "$B", "bars": [{"label": "2023", "value": 99, "fact": "E1"}]}, PACK)
    assert shots.problem({"kind": "stat", "number": "67%", "label": "fewer crossings", "fact": "E3"}, PACK) is None
    assert shots.problem({"kind": "stat", "number": "80%", "label": "fewer crossings", "fact": "E3"}, PACK)
    assert shots.problem({"kind": "stat", "number": "67%", "label": "x", "fact": "E9"}, PACK)


def test_a_document_marks_only_words_really_in_the_source():
    assert shots.problem({"kind": "document", "fact": "E3", "mark": "transits have fallen by 67%"}, PACK) is None
    assert shots.problem({"kind": "document", "fact": "E3", "mark": "transits collapsed"}, PACK)


def test_a_fact_quoted_instead_of_named_is_still_recognised():
    s = {"kind": "stat", "number": "67%", "label": "x", "fact": "Weekly container ship transits have fallen by 67%, and costs rose."}
    assert shots.tidy(s, PACK)["fact"] == "E3"
    assert shots.problem(shots.tidy(s, PACK), PACK) is None
    bar = {"kind": "chart", "bars": [{"label": "2024", "value": 3.99, "fact": "In 2024 revenue was US$3.99 billion."}]}
    assert shots.tidy(bar, PACK)["bars"][0]["fact"] == "E2"


def test_marked_words_that_miss_the_source_mark_the_whole_quote_rather_than_lose_the_shot():
    s = shots.tidy({"kind": "document", "fact": "E3", "mark": "transits collapsed"}, PACK)
    assert s["mark"] == PACK[2]["quote"] and shots.problem(s, PACK) is None


def test_an_unknown_kind_is_refused():
    assert shots.problem({"kind": "hologram"}, PACK)


def test_a_map_needs_a_place():
    assert shots.problem({"kind": "map", "places": ["Suez Canal"]}, PACK) is None
    assert shots.problem({"kind": "map", "places": []}, PACK)


def reply(*items):
    return {"shots": list(items)}


CHART = {"from": 0, "to": 1, "kind": "chart", "title": "Revenue", "unit": "$B", "bars": [{"label": "2023", "value": 10.25, "fact": "E1"}, {"label": "2024", "value": 3.99, "fact": "E2"}]}
DOC = {"from": 2, "to": 2, "kind": "document", "fact": "E3", "mark": "transits have fallen by 67%"}
ASK = {"from": 3, "to": 3, "kind": "question", "text": "So what happened?"}


def test_the_plan_covers_every_sentence_in_order_with_times():
    got = shots.build(reply(CHART, DOC, ASK), SCRIPT, PACK, [(0, 3), (3, 6), (6, 9), (9, 10)])
    assert [(s["kind"], s["start"], s["end"]) for s in got] == [("chart", 0, 6), ("document", 6, 9), ("question", 9, 10)]


def test_an_explaining_sentence_nobody_planned_keeps_the_picture_already_on_screen():
    s = {"title": "T", "chapters": [{"title": "One", "sentences": [
        {"text": "In 2023 the canal earned $10.25 billion.", "sources": ["E1"]}, {"text": "Think what that means for a country.", "sources": []}, {"text": "So what happened?", "sources": []}]}]}
    first = {"from": 0, "to": 0, "kind": "stat", "number": "$10.25", "label": "earned", "fact": "E1"}
    got = shots.build(reply(first), s, PACK, [(0, 3), (3, 6), (6, 8)])
    assert [(x["kind"], x["start"], x["end"]) for x in got] == [("stat", 0, 6), ("question", 6, 8)]


def test_a_statement_is_never_put_on_screen_as_a_wall_of_words():
    s = {"title": "T", "chapters": [{"title": "One", "sentences": [{"text": "Think what that means for a country.", "sources": []}, {"text": "It changed everything.", "sources": []}]}]}
    got = shots.build(reply(), s, PACK, [(0, 3), (3, 6)])
    assert len(got) == 1 and got[0]["end"] == 6 and got[0]["kind"] == "title"


def test_a_footage_shot_needs_something_to_search_for():
    assert shots.problem({"kind": "footage", "search": "container ship at sea"}, PACK) is None
    assert shots.problem({"kind": "footage"}, PACK)


def test_a_gap_in_the_plan_is_filled_by_the_sentences_own_evidence_not_left_blank():
    got = shots.build(reply(CHART, ASK), SCRIPT, PACK, [(0, 3), (3, 6), (6, 9), (9, 10)])
    assert [s["kind"] for s in got] == ["chart", "document", "question"]
    assert got[1]["fact"] == "E3"


def test_a_shot_that_shows_a_wrong_number_is_replaced_not_shown():
    bad = {**CHART, "bars": [{"label": "2023", "value": 77, "fact": "E1"}]}
    got = shots.build(reply(bad, DOC, ASK), SCRIPT, PACK, [(0, 3), (3, 6), (6, 9), (9, 10)])
    assert got[0]["kind"] == "document" and all("77" not in str(s.get("bars")) for s in got)


def test_with_no_evidence_to_show_a_sentence_still_gets_a_card():
    s = {"title": "T", "chapters": [{"title": "One", "sentences": [{"text": "So what happened?", "sources": []}]}]}
    got = shots.build(reply(), s, PACK, [(0, 2)])
    assert got == [{"kind": "question", "text": "So what happened?", "start": 0, "end": 2, "words": []}]


def test_a_shot_too_long_for_the_eye_is_split_on_a_sentence_boundary():
    long = {"from": 0, "to": 3, "kind": "map", "places": ["Suez Canal"]}
    got = shots.build(reply(long), SCRIPT, PACK, [(0, 15), (15, 30), (30, 45), (45, 60)])
    assert all(s["end"] - s["start"] <= shots.MAX_SHOT for s in got) and got[0]["start"] == 0 and got[-1]["end"] == 60
    assert all(a["end"] == b["start"] for a, b in zip(got, got[1:]))


def test_a_card_held_too_long_gives_way_to_footage_of_what_is_being_said():
    long = [{"kind": "stat", "number": "6", "label": "days", "fact": "E1", "broll": ["ship at sea", "port cranes"], "start": 0, "end": 18, "words": []}]
    got = shots.pace(long)
    assert got[0]["kind"] == "stat" and got[0]["end"] == shots.LIMIT["stat"]
    assert all(s["kind"] == "footage" and s["end"] - s["start"] <= shots.CLIP_SECONDS + 1 for s in got[1:])
    assert [s["search"] for s in got[1:3]] == ["ship at sea", "port cranes"]
    assert got[-1]["end"] == 18 and all(a["end"] == b["start"] for a, b in zip(got, got[1:]))


def test_a_long_footage_shot_becomes_several_clips():
    got = shots.pace([{"kind": "footage", "search": "desert", "start": 0, "end": 17, "words": []}])
    assert len(got) == 3 and all(s["kind"] == "footage" and s["search"] == "desert" for s in got)


def test_a_map_may_stay_longer_because_its_labels_keep_arriving():
    m = [{"kind": "map", "places": ["Suez"], "start": 0, "end": 15, "words": []}]
    assert shots.pace(m) == m


def test_with_nothing_to_cut_to_a_long_shot_stays_whole_rather_than_going_blank():
    s = [{"kind": "stat", "number": "6", "start": 0, "end": 18, "words": []}]
    assert shots.pace(s) == s


def test_the_step_saves_a_plan_the_renderer_can_use(store, monkeypatch):
    p = store.create("a-film", {**TOPIC, "name": "Suez Canal"}, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "evidence.json", PACK)
    jsonio.write(wd / "script.json", SCRIPT)
    (wd / "audio").mkdir()
    jsonio.write(wd / "audio" / "words.json", {"seconds": 12.0, "words": words("in 2023 the canal earned ten point two five billion a year later it was three point nine nine billion")})
    monkeypatch.setattr(llm, "complete", lambda *a, **k: reply(CHART, DOC, ASK))
    got = shots.run(store, p)
    assert got["shots"] == 3
    saved = jsonio.read(wd / "shots.json", {})
    assert saved["seconds"] == 12.0 and saved["shots"][0]["kind"] == "chart" and saved["shots"][-1]["end"] == 12.0
