import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import llm, wikipedia
from studio.writing import evidence, script, verify

EV = [{"id": "E1", "quote": "In 2023 the Suez Canal earned a record US$10.25 billion.", "url": "u", "source": "s"},
      {"id": "E2", "quote": "The Ever Given blocked the canal for 6 days from 23 March 2021.", "url": "u", "source": "s"},
      {"id": "E3", "quote": "The canal is 193.30 km long and joins the Mediterranean to the Red Sea.", "url": "u", "source": "s"}]


def doc(*sentences):
    return {"title": "T", "chapters": [{"title": "C", "text": " ".join(s["text"] for s in sentences), "sentences": list(sentences)}]}


def line(text, *sources):
    return {"text": text, "sources": list(sources)}


def test_a_true_sentence_passes():
    assert verify.check(doc(line("In 2023 the canal earned $10.25 billion.", "E1")), EV) == []


def test_a_wrong_number_slipped_in_is_caught():
    got = verify.check(doc(line("In 2023 the canal earned $12.5 billion.", "E1")), EV)
    assert len(got) == 1 and "12.5" in got[0]


def test_a_wrong_date_slipped_in_is_caught():
    got = verify.check(doc(line("The Ever Given blocked the canal from 23 March 2019.", "E2")), EV)
    assert len(got) == 1 and "2019" in got[0]


def test_a_number_must_come_from_the_source_it_cites():
    assert verify.check(doc(line("It earned $10.25 billion.", "E2")), EV)


def test_a_name_no_source_mentions_is_caught():
    got = verify.check(doc(line("In 2023 Panama earned $10.25 billion.", "E1")), EV)
    assert len(got) == 1 and "Panama" in got[0]


def test_a_factual_sentence_with_no_source_is_caught():
    assert verify.check(doc(line("The canal earned $10.25 billion.")), EV)


def test_a_source_that_does_not_exist_is_caught():
    assert verify.check(doc(line("It was a long wait.", "E99")), EV)


def test_plain_storytelling_needs_no_source():
    assert verify.check(doc(line("So why does nobody talk about this?")), EV) == []


def test_a_spelled_out_number_cannot_hide_from_the_check():
    assert verify.check(doc(line("It took six days.", "E2")), EV)


def test_a_rounded_number_passes_only_when_the_sentence_says_it_is_rounded():
    assert verify.check(doc(line("It is about 190 km long.", "E3")), EV) == []
    assert verify.check(doc(line("It is 190 km long.", "E3")), EV)
    assert verify.check(doc(line("It is about 150 km long.", "E3")), EV)


def test_thousands_separators_do_not_matter():
    ev = [{"id": "E1", "quote": "It carried 12000 ships.", "url": "u", "source": "s"}]
    assert verify.check(doc(line("It carried 12,000 ships.", "E1")), ev) == []


PAGE = "The canal opened in 1869. It is 193 km long."


def test_a_fact_is_kept_only_if_its_words_are_really_in_the_source(monkeypatch):
    monkeypatch.setattr(wikipedia, "article", lambda title: PAGE)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"facts": ["The canal opened in 1869.", "The canal opened in 1901."]})
    got = evidence.gather({"name": "Suez Canal", "wikipedia": "Suez Canal"})
    assert [e["quote"] for e in got] == ["The canal opened in 1869."]
    assert got[0]["id"] == "E1" and "wikipedia.org/wiki/Suez_Canal" in got[0]["url"]


def test_with_no_real_facts_the_video_holds(monkeypatch, store):
    p = store.create("a-film", {**TOPIC, "name": "X", "wikipedia": "X"}, "T")
    monkeypatch.setattr(wikipedia, "article", lambda title: "")
    with pytest.raises(CheckFailed):
        evidence.run(store, p)


def written(store, monkeypatch, replies):
    p = store.create("a-film", {**TOPIC, "name": "Suez Canal", "wikipedia": "Suez Canal"}, "T")
    jsonio.write(store.workdir(p) / "evidence.json", EV)
    seen = []

    def complete(prompt, **k):
        seen.append(prompt)
        return replies.pop(0)
    monkeypatch.setattr(llm, "complete", complete)
    return p, seen


GOOD = {"title": "Why a ditch", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $10.25 billion.", "E1")]}]}
BAD = {"title": "Why a ditch", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $99 billion.", "E1")]}]}
SOUND = {"unsupported": []}


def test_the_writer_is_told_what_it_got_wrong_and_writes_again(store, monkeypatch):
    p, seen = written(store, monkeypatch, [BAD, GOOD, SOUND])
    got = script.run(store, p)
    assert got["attempts"] == 2 and "99" in seen[1]
    saved = jsonio.read(store.workdir(p) / "script.json", {})
    assert saved["chapters"][0]["text"] == "In 2023 the canal earned $10.25 billion."


def test_a_writer_that_keeps_getting_it_wrong_stops_the_video(store, monkeypatch):
    p, _ = written(store, monkeypatch, [BAD, BAD, BAD])
    with pytest.raises(CheckFailed):
        script.run(store, p)
    assert not (store.workdir(p) / "script.json").exists()


def test_the_other_models_doubt_sends_it_back_too(store, monkeypatch):
    doubted = {"unsupported": [{"sentence": "In 2023 the canal earned $10.25 billion.", "why": "the source says otherwise"}]}
    p, seen = written(store, monkeypatch, [GOOD, doubted, GOOD, SOUND])
    assert script.run(store, p)["attempts"] == 2
    assert "says otherwise" in seen[2]
