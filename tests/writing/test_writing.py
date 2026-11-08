from copy import deepcopy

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


def test_the_films_own_subject_may_always_be_named():
    sentence = doc(line("In 2021 the Suez Canal carried 20,600 ships.", "E9"))
    ev = [{"id": "E9", "quote": "In 2021, 20,600 vessels traversed the canal.", "url": "u", "source": "s"}]
    assert verify.check(sentence, ev) != []
    assert verify.check(sentence, ev, subject="Suez Canal") == []
    assert verify.check(doc(line("So why is the Suez so narrow?")), [], subject="Suez Canal") == []


def test_the_capital_at_the_start_of_a_sentence_is_not_a_name():
    assert verify.check(doc(line("Dredgers worked around the clock.")), EV) == []
    assert verify.check(doc(line("Centuries slipped by, and the sand moved.")), EV) == []


def test_a_real_name_in_mid_sentence_still_needs_backing():
    assert verify.check(doc(line("So the money went to Panama.")), EV)


def test_a_storytelling_line_may_use_a_name_that_is_in_the_proof_pack():
    assert verify.check(doc(line("So the merchants of the Mediterranean waited.")), EV) == []


def test_a_number_the_source_spells_out_can_be_written_in_digits():
    ev = [{"id": "E1", "quote": "The canal remained closed for eight years.", "url": "u", "source": "s"}]
    assert verify.check(doc(line("The canal stayed shut for 8 years.", "E1")), ev) == []
    assert verify.check(doc(line("The canal stayed shut for 9 years.", "E1")), ev)


def test_a_spelled_number_the_source_also_spells_is_fine():
    ev = [{"id": "E1", "quote": "It closed at the start of the Six-Day War, for eight years.", "url": "u", "source": "s"}]
    assert verify.check(doc(line("It closed at the start of the Six-Day War, for eight years.", "E1")), ev) == []
    assert verify.check(doc(line("It closed for nine years.", "E1")), ev)


def test_narration_is_for_saying_aloud_so_brackets_go_back():
    got = verify.check(doc(line("The canal is 193.30 km (long) and joins the Mediterranean.", "E3")), EV)
    assert len(got) == 1 and "aloud" in got[0]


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
    monkeypatch.setattr(script, "MIN_WORDS", 0)
    replies = deepcopy(replies)  # cutting edits a draft in place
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


def test_every_draft_and_what_was_wrong_with_it_stays_on_disk_even_when_the_film_holds(store, monkeypatch):
    """The first real film held with 64 problems and nothing left to read: the drafts are the only way to tell a lying writer from a fussy checker."""
    p, _ = written(store, monkeypatch, [BAD, BAD, BAD])
    with pytest.raises(CheckFailed):
        script.run(store, p)
    log = jsonio.read(store.workdir(p) / "script_attempts.json", [])
    assert [a["attempt"] for a in log] == [1, 2, 3]
    assert log[0]["draft"] == BAD and "99" in log[0]["problems"][0]


def test_the_other_models_doubt_sends_it_back_too(store, monkeypatch):
    doubted = {"unsupported": [{"sentence": "In 2023 the canal earned $10.25 billion.", "why": "the source says otherwise"}]}
    p, seen = written(store, monkeypatch, [GOOD, doubted, GOOD, SOUND])
    assert script.run(store, p)["attempts"] == 2
    assert "says otherwise" in seen[2]


def test_a_film_too_short_goes_back_with_the_count(store, monkeypatch):
    p, seen = written(store, monkeypatch, [GOOD, GOOD, SOUND])
    monkeypatch.setattr(script, "MIN_WORDS", 8)
    long_enough = {"title": "T", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $10.25 billion, and so it went on.", "E1")]}]}
    seen_replies = [GOOD, long_enough, SOUND]
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: (seen.append(prompt), seen_replies.pop(0))[1])
    assert script.run(store, p)["attempts"] == 2
    assert "words" in seen[1]


def test_the_angle_the_data_found_reaches_the_writer(store, monkeypatch):
    p, seen = written(store, monkeypatch, [GOOD, SOUND])
    p.topic["angle"] = "why one ditch can hold the world hostage"
    script.run(store, p)
    assert "hold the world hostage" in seen[0]


def _film(*extra):
    good = [line("In 2023 the canal earned $10.25 billion.", "E1"), line("So why does nobody talk about this?")]
    return {"title": "T", "chapters": [{"title": "One", "sentences": good + list(extra)}]}


def test_after_the_last_try_a_few_bad_sentences_are_cut_rather_than_losing_the_film(store, monkeypatch):
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    p, _ = written(store, monkeypatch, [_film(bad), _film(bad), _film(bad), SOUND])
    got = script.run(store, p)
    assert got["cut"] == 1
    saved = jsonio.read(store.workdir(p) / "script.json", {})
    assert "$99" not in saved["chapters"][0]["text"] and "$10.25" in saved["chapters"][0]["text"]


def test_what_the_other_model_doubts_after_the_last_try_is_cut_too(store, monkeypatch):
    doubt = {"unsupported": [{"sentence": "So why does nobody talk about this?", "why": "x"}]}
    p, _ = written(store, monkeypatch, [_film(), doubt, _film(), doubt, _film(), doubt, SOUND])
    assert script.run(store, p)["cut"] == 1
    assert "nobody" not in jsonio.read(store.workdir(p) / "script.json", {})["chapters"][0]["text"]


def test_cutting_may_not_leave_the_film_too_short(store, monkeypatch):
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    p, _ = written(store, monkeypatch, [_film(bad), _film(bad), _film(bad)])
    monkeypatch.setattr(script, "MIN_WORDS", 15)
    with pytest.raises(CheckFailed):
        script.run(store, p)


def test_too_many_wrong_sentences_is_a_bad_draft_not_something_to_cut(store, monkeypatch):
    many = [line(f"In 2023 it earned ${n} billion.", "E1") for n in range(20, 40)]
    p, _ = written(store, monkeypatch, [_film(*many), _film(*many), _film(*many)])
    with pytest.raises(CheckFailed):
        script.run(store, p)


def test_the_writer_sees_its_own_last_draft_so_it_only_fixes_what_failed(store, monkeypatch):
    p, seen = written(store, monkeypatch, [BAD, GOOD, SOUND])
    script.run(store, p)
    assert "$99 billion" in seen[1]  # the sentence that failed is in front of it


def test_the_other_model_is_asked_about_sentences_with_no_source_too(store, monkeypatch):
    story = {"title": "T", "chapters": [{"title": "One", "sentences": [line("So nobody saw it coming.")]}]}
    p, seen = written(store, monkeypatch, [story, SOUND])
    script.run(store, p)
    assert "So nobody saw it coming." in seen[1]
