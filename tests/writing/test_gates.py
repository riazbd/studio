"""The research's P0 script gates (report items R1-R5, 9 November 2026): checks a program can make, so a weak draft is
sent back to the writer instead of reaching the voice."""
import pytest

from studio.writing import gates

FILLER = "The pound kept sliding while the government held its line and the market kept selling."
BEATS = {"people": "George Soros; Norman Lamont", "moment": "", "question": "", "turn": "", "ordinary_people": "", "ledger": ""}


def draft(*chapters, beats=BEATS):
    return {"title": "T", "beats": beats, "chapters": [{"title": f"C{i}", "sentences": [{"text": t} for t in c]} for i, c in enumerate(chapters)]}


GOOD_OPEN = ["On 16 September 1992, Norman Lamont raised Britain's interest rate to 12% before lunch.",
             "But George Soros had already bet $10 billion that the pound would fall.",
             "Why could one trader beat the Bank of England?"]
GOOD_END = ["George Soros made £1 billion, while British taxpayers lost £3.3 billion.",
            "Norman Lamont kept his job for eight more months, but Britain never rejoined the ERM."]


def test_a_definition_opening_fails_and_a_dated_scene_passes():
    assert gates.hook(draft(["Black Wednesday was a financial crisis in the United Kingdom.", *GOOD_OPEN[1:]]))
    assert gates.hook(draft(GOOD_OPEN)) == []


def test_the_first_85_words_need_two_numbers_a_name_and_a_turn():
    flat = ["On 16 September the government in London had a very bad day.", "It was a day that changed the country."] + [FILLER.replace("kept", "had")] * 3
    problems = gates.hook(draft(flat))
    assert any("number" in p for p in problems) and any("but" in p.lower() for p in problems)


def test_the_central_question_must_come_early():
    late = GOOD_OPEN[:2] + [FILLER] * 20 + ["Why could one trader beat the Bank of England?"]
    assert any("question" in p for p in gates.hook(draft(late)))


def test_a_greeting_in_the_opening_fails():
    assert any("greeting" in p for p in gates.hook(draft(["Welcome back to the channel, today we look at 1992.", *GOOD_OPEN])))


def test_the_main_character_must_arrive_in_the_first_170_words():
    late = draft(GOOD_OPEN[:1] + [FILLER] * 12 + ["Then George Soros arrived."], [FILLER, "Norman Lamont spoke."])
    assert any("Soros" in p for p in gates.characters(late))
    assert gates.characters(draft(GOOD_OPEN, ["Norman Lamont tried again."], GOOD_END)) == []


def test_every_chapter_names_one_of_the_people():
    assert any("chapter" in p for p in gates.characters(draft(GOOD_OPEN, [FILLER, FILLER], GOOD_END)))


def test_a_recap_ending_fails_and_a_verdict_with_callback_passes():
    recap = draft(GOOD_OPEN, ["In summary, the crisis showed how markets work.", "Time will tell what comes next."])
    assert len(gates.ending(recap)) >= 1
    assert gates.ending(draft(GOOD_OPEN, GOOD_END)) == []


def test_ai_phrases_are_banned():
    problems = gates.lint(draft(GOOD_OPEN + ["This pivotal moment is a testament to the power of markets."]))
    assert len(problems) == 2
    assert gates.lint(draft(["It's not just a currency, it's a promise."]))
    assert gates.lint(draft(["Not only did rates rise, but also the pound fell."]))


def test_a_good_script_passes_every_gate():
    assert gates.all_problems(draft(GOOD_OPEN, ["Norman Lamont tried again."], GOOD_END)) == []


def test_a_script_that_keeps_failing_holds_the_film(monkeypatch):
    from studio.core.errors import CheckFailed
    from studio.providers import llm
    from studio.writing import script
    bad = {"beats": BEATS, "title": "T", "chapters": [{"title": "A", "sentences": [{"text": "Black Wednesday was a crisis.", "sources": []}]}]}
    monkeypatch.setattr(llm, "complete", lambda *a, **k: bad)
    monkeypatch.setattr(script, "_hard", lambda d, pack, topic: gates.all_problems(d))
    with pytest.raises(CheckFailed) as e:
        script.write({"name": "Black Wednesday"}, [{"id": "E1", "quote": "q", "url": "u", "source": "s"}])
    assert "opens the film" in str(e.value) or "first sentence" in str(e.value)


REPEATED = ["The Bank sold its foreign currency reserves to buy pounds.",
            "Those foreign currency reserves were meant to last for months.",
            "By noon, foreign currency reserves were nearly gone."]
OTHERS = ["Rates rose.", "Markets fell sharply.", "Traders waited nervously.", "Ministers argued late.", "Newspapers printed extra editions."]


def test_a_phrase_said_three_times_close_together_is_flagged_after_its_first_saying():
    """The Black Wednesday script said "foreign currency reserves" in three sentences running (10 Nov 2026)."""
    got = gates.repeats(draft(REPEATED + OTHERS))
    assert [g["sentence"] for g in got] == REPEATED[1:] and all('"foreign currency reserves"' in g["why"] for g in got)


def test_a_phrase_in_two_sentences_running_is_flagged():
    """Japan's script: "long-term government bonds" in two sentences running."""
    got = gates.repeats(draft(["Japan bought long-term government bonds every month.", "Those long-term government bonds paid almost nothing."] + OTHERS))
    assert [g["sentence"] for g in got] == ["Those long-term government bonds paid almost nothing."]


def test_names_and_phrases_said_far_apart_are_not_repetition():
    names = ["The Bank of England raised rates.", "The Bank of England sold reserves.", "The Bank of England gave up."]
    apart = [REPEATED[0], *OTHERS[:5], REPEATED[1], *OTHERS[:0], "Ministers met the press.", "Prices rose.", "Wages stalled.", "Banks waited.", "Buyers vanished.", REPEATED[2]]
    assert gates.repeats(draft(names + OTHERS)) == [] and gates.repeats(draft(apart)) == []


def test_repetition_is_not_a_story_gate_that_holds_the_film():
    assert gates.all_problems(draft(GOOD_OPEN + REPEATED, GOOD_END)) == gates.all_problems(draft(GOOD_OPEN + OTHERS[:3], GOOD_END))
