"""The words a drawn scene shows are checked against the facts and the narration (12 Nov 2026): a lab pilot showed
"$24 billion RESERVES REMAINING" where its own fact says the Bank sold $24 billion. Numbers were checked; words were not."""
import pytest

from studio.core.errors import QuotaExhausted
from studio.production import scenes
from studio.providers import llm

PACK = [{"id": "E24", "quote": "John Major and Norman Lamont ordered the Bank of England to sell $24 billion worth of foreign currency reserves.", "source": "Economics Help"}]
SCRIPT = {"title": "T", "chapters": [{"title": "One", "sentences": [{"text": "Lamont ordered the Bank to sell $24 billion of reserves.", "sources": ["E24"]}]}]}


def plan():
    return [{"kind": "counter", "number": "$24 billion", "label": "reserves remaining", "facts": ["E24"], "start": 0, "end": 4, "overlays": []},
            {"kind": "icons", "actors": [{"name": "Traders"}, {"name": "The pound"}], "action": "sell", "start": 4, "end": 8, "overlays": []},
            {"kind": "flow", "source": {"name": "Currency markets"}, "target": {"name": "Bank of England"}, "amount": "$24 billion", "label": "reserves sold",
             "start": 8, "end": 12, "overlays": []},
            {"kind": "timeline", "events": [{"date": "1990", "text": "Britain joins"}, {"date": "1992", "text": "Britain leaves"}], "start": 12, "end": 16, "overlays": []},
            {"kind": "bars", "title": "Rates jumped", "bars": [{"label": "Before", "value": 10}], "start": 16, "end": 20, "overlays": []}]


def test_words_the_facts_do_not_support_are_taken_off_the_screen(monkeypatch):
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or {"unsupported": ["0.label", "1.action", "2.claim", "3.event1"]})
    got = scenes.true_words(plan(), PACK, SCRIPT)
    assert "reserves remaining" in asked[0] and "sell $24 billion worth" in asked[0] and "Lamont ordered the Bank" in asked[0]
    assert all(s["kind"] != "counter" for s in got)  # a number counting the wrong thing is the whole scene wrong (sixteenth pilot)
    assert got[0]["action"] == "" and got[0]["start"] == 0  # the scene after a dropped first one takes its start
    assert all(s["kind"] != "flow" for s in got)  # money shown going the wrong way is the whole scene wrong
    assert all(s["kind"] != "timeline" for s in got)  # one event left is no timeline: the scene before carries on
    assert [(s["kind"], s["end"]) for s in got] == [("icons", 16), ("bars", 20)]  # the scene before each dropped one carries on
    assert next(s for s in got if s["kind"] == "bars")["title"] == "Rates jumped"


def test_the_judge_sees_every_claim_a_scene_shows(monkeypatch):
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or {"unsupported": []})
    scenes.true_words(plan(), PACK, SCRIPT)
    for item in ('0.label: reserves remaining', '1.action: Traders sell The pound', '2.claim: Currency markets send $24 billion to Bank of England (reserves sold)',
                 '3.event0: 1990: Britain joins', '4.title: Rates jumped'):
        assert item in asked[0], item


def test_no_judge_means_the_film_waits_not_that_its_words_go_out_unchecked(monkeypatch):
    def down(prompt, **k):
        raise QuotaExhausted("every model is out")
    monkeypatch.setattr(llm, "complete", down)
    with pytest.raises(QuotaExhausted):
        scenes.true_words(plan(), PACK, SCRIPT)


def test_a_plan_with_no_words_to_check_asks_nobody(monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: (_ for _ in ()).throw(AssertionError("asked")))
    assert scenes.true_words([{"kind": "map", "places": ["London"], "start": 0, "end": 4, "overlays": []}], PACK, SCRIPT)[0]["kind"] == "map"


@pytest.mark.parametrize("named", [["0", 1], [0, "1"], ["item 0", "1."]])
def test_a_judge_naming_scenes_by_their_number_alone_still_takes_their_words_off(monkeypatch, named):
    """Gemini answered {"unsupported": ["4", "6", "8"]} and every id was missed: "reserves remaining" went back on
    screen in the lab pilot of 10 Nov 2026."""
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: {"unsupported": named})
    got = scenes.true_words(plan(), PACK, SCRIPT)
    assert all(s["kind"] != "counter" for s in got) and got[0]["action"] == ""
    assert next(s for s in got if s["kind"] == "bars")["title"] == "Rates jumped"


def test_the_judge_is_asked_for_the_ids_exactly(monkeypatch):
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or {"unsupported": []})
    scenes.true_words(plan(), PACK, SCRIPT)
    assert "exactly as given" in asked[0]


def test_a_counter_whose_words_are_wrong_goes_whole_a_bare_number_says_nothing(monkeypatch):
    """The sixteenth pilot showed an empty band for three seconds, then "£1 billion" with nothing saying what it counted:
    the judge had taken its label off (11 Nov 2026)."""
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: {"unsupported": ["0.label"]})
    got = scenes.true_words(plan(), PACK, SCRIPT)
    assert all(s["kind"] != "counter" for s in got) and got[0]["start"] == 0
