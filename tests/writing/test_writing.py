from copy import deepcopy

import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import llm, wikipedia
from studio.writing import evidence, gates, script, story, verify


@pytest.fixture(autouse=True)
def no_story_gates(monkeypatch):
    """These tests are about facts and repairs; the story gates have their own tests (test_gates.py)."""
    monkeypatch.setattr(gates, "all_problems", lambda draft: [])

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


def written(store, monkeypatch, drafts, doubts=(), fixes=(), adds=(), min_words=0, bridges=(), claims=()):
    """A fake model that answers by which job it was given: write, doubt, repair or lengthen. seen keeps every prompt."""
    monkeypatch.setattr(script, "MIN_WORDS", min_words)
    queues = {"write": list(deepcopy(drafts)), "doubt": list(deepcopy(doubts)), "fix": list(deepcopy(fixes)), "add": list(deepcopy(adds)), "bridge": list(deepcopy(bridges)), "claims": list(deepcopy(claims))}
    p = store.create("a-film", {**TOPIC, "name": "Suez Canal", "wikipedia": "Suez Canal"}, "T")
    jsonio.write(store.workdir(p) / "evidence.json", EV)
    seen = []

    def complete(prompt, **k):
        if prompt.startswith((story.PITCH_HEAD, story.PICK_HEAD)) or prompt.startswith("You are the editor"):
            return {}  # no pitch and no score: these tests are about facts (the story stage has test_story.py)
        seen.append(prompt)
        job = ("write" if prompt.startswith("Write the narration") else "doubt" if prompt.startswith("Fact-check")
               else "fix" if prompt.startswith("These sentences") else "bridge" if prompt.startswith("A viewer decides") else "claims" if prompt.startswith("Each line below ends") else "add")
        q = queues[job]
        return q.pop(0) if q else ({"unsupported": []} if job == "doubt" else {"fixed": []} if job == "fix" else {"bridges": []} if job == "bridge" else {"states": []} if job == "claims" else {"added": []})
    monkeypatch.setattr(llm, "complete", complete)
    return p, seen


def saved(store, p):
    return jsonio.read(store.workdir(p) / "script.json", {})["chapters"][0]["text"]


GOOD = {"title": "Why a ditch", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $10.25 billion.", "E1")]}]}
BAD = {"title": "Why a ditch", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $99 billion.", "E1")]}]}
QUESTION = "So why does nobody talk about this?"
DOUBT = {"unsupported": [{"sentence": QUESTION, "why": "x"}]}


def _film(*extra):
    good = [line("In 2023 the canal earned $10.25 billion.", "E1"), line(QUESTION)]
    return {"title": "T", "chapters": [{"title": "One", "sentences": good + list(extra)}]}


def test_the_writer_is_told_what_it_got_wrong_and_writes_again(store, monkeypatch):
    p, seen = written(store, monkeypatch, [BAD, GOOD])
    got = script.run(store, p)
    assert got["attempts"] == 2 and "99" in seen[1]
    assert saved(store, p) == "In 2023 the canal earned $10.25 billion."


def test_every_draft_and_what_was_wrong_with_it_stays_on_disk(store, monkeypatch):
    """The first real film held with 64 problems and nothing left to read."""
    p, _ = written(store, monkeypatch, [BAD, BAD, _film()])
    script.run(store, p)
    log = jsonio.read(store.workdir(p) / "script_attempts.json", [])
    assert [a["attempt"] for a in log] == [1, 2, 3] and log[0]["draft"] == BAD and "99" in log[0]["problems"][0]


def test_the_other_models_doubt_sends_it_back_too(store, monkeypatch):
    doubted = {"unsupported": [{"sentence": "In 2023 the canal earned $10.25 billion.", "why": "the source says otherwise"}]}
    p, seen = written(store, monkeypatch, [GOOD, GOOD], doubts=[doubted])
    assert script.run(store, p)["attempts"] == 2
    assert "says otherwise" in seen[2]


def test_the_other_model_is_told_to_flag_only_plain_falsehoods_not_colour():
    assert "not fussy" in script.SECOND and "small embellishments" in script.SECOND


def test_the_angle_the_data_found_reaches_the_writer(store, monkeypatch):
    p, seen = written(store, monkeypatch, [GOOD])
    p.topic["angle"] = "why one ditch can hold the world hostage"
    script.run(store, p)
    assert "hold the world hostage" in seen[0]


def test_the_writer_sees_its_own_last_draft_so_it_only_fixes_what_failed(store, monkeypatch):
    p, seen = written(store, monkeypatch, [BAD, GOOD])
    script.run(store, p)
    assert "$99 billion" in seen[1]


def test_the_other_model_is_asked_about_sentences_with_no_source_too(store, monkeypatch):
    story = {"title": "T", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $10.25 billion.", "E1"), line("So nobody saw it coming.")]}]}
    p, seen = written(store, monkeypatch, [story])
    script.run(store, p)
    assert "So nobody saw it coming." in seen[1]


# After the last try the film never stops and never comes out short (the owner, 8 November 2026).

def test_a_wrong_sentence_is_rewritten_to_its_fact_not_cut(store, monkeypatch):
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    fix = {"fixed": [{"sentence": "In 2023 the canal earned $99 billion.", "text": "That year it earned a record $10.25 billion.", "sources": ["E1"]}]}
    p, seen = written(store, monkeypatch, [_film(bad)] * 3, fixes=[fix])
    got = script.run(store, p)
    assert got["cut"] == 0 and "a record $10.25 billion" in saved(store, p) and "$99" not in saved(store, p)
    assert any(s.startswith("These sentences") and "$99 billion" in s for s in seen)


def test_a_wrong_sentence_that_two_rewrites_cannot_fix_goes(store, monkeypatch):
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    p, _ = written(store, monkeypatch, [_film(bad)] * 3)
    got = script.run(store, p)
    assert got["cut"] == 1 and "$99" not in saved(store, p)


def test_many_wrong_sentences_never_stop_the_film(store, monkeypatch):
    many = [line(f"In 2023 it earned ${n} billion.", "E1") for n in range(20, 40)]
    p, _ = written(store, monkeypatch, [_film(*many)] * 3)
    assert script.run(store, p)["cut"] == 20 and "$10.25" in saved(store, p)


def test_a_doubted_sentence_is_rewritten_and_one_still_doubted_stays_and_is_shown_to_the_owner(store, monkeypatch):
    p, _ = written(store, monkeypatch, [_film()] * 3, doubts=[DOUBT, DOUBT, DOUBT, DOUBT])
    got = script.run(store, p)
    assert got["cut"] == 0 and QUESTION in saved(store, p)
    assert got["doubted"] == [{"sentence": QUESTION, "why": "x"}]


def test_a_rewrite_of_a_doubt_that_brings_in_a_wrong_number_is_rewritten_again_or_dropped(store, monkeypatch):
    bad_fix = {"fixed": [{"sentence": QUESTION, "text": "It earned $99 billion.", "sources": ["E1"]}]}
    p, _ = written(store, monkeypatch, [_film()] * 3, doubts=[DOUBT, DOUBT, DOUBT], fixes=[bad_fix])
    script.run(store, p)
    assert "$99" not in saved(store, p)


def test_a_film_left_short_is_lengthened_with_checked_sentences(store, monkeypatch):
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    add = {"added": [{"chapter": 0, "after": "In 2023 the canal earned $10.25 billion.", "sentences": [
        line("That was more than any year before, and the country came to count on it.", "E1"),
        line("It took $77 billion more than anyone thought.", "E1")]}]}
    p, _ = written(store, monkeypatch, [_film(bad)] * 3, adds=[add], min_words=20)
    got = script.run(store, p)
    text = saved(store, p)
    assert "country came to count on it" in text and "$77" not in text  # a new sentence with a made-up number is dropped
    assert text.index("$10.25") < text.index("country came")  # placed after the sentence it follows
    assert got["words"] >= 20


def test_with_nothing_left_to_lengthen_it_the_film_still_goes_on(store, monkeypatch):
    p, _ = written(store, monkeypatch, [GOOD] * 3, min_words=500)
    assert script.run(store, p)["words"] < 500  # shown on the owner's page; the owner decides


def test_names_may_come_from_any_fact_in_the_pack():
    assert verify.check(doc(line("In 2023 the canal of the Ever Given earned $10.25 billion.", "E1")), EV) == []


def test_the_writer_is_told_never_to_give_financial_advice():
    assert "Never advise the viewer what to buy" in script.PROMPT


def _said(*lines):
    return {"chapters": [{"sentences": [{"text": t} for t in lines]}]}


def test_phrases_two_earlier_films_both_used_are_named_as_habits_but_numbers_are_not():
    films = [_said("But here is the thing about money.", "In 1992 the pound fell."),
             _said("But here is the thing about trade.", "In 1992 the pound fell."),
             _said("Something else entirely.")]
    got = script.stock_phrases(films)
    assert "but here is the" in got and "here is the thing" in got
    assert not any("1992" in g for g in got) and script.stock_phrases(films[:1]) == []


def test_the_writer_is_told_which_phrases_the_channel_keeps_reusing(store, monkeypatch):
    for n in ("old-1", "old-2"):
        q = store.create(n, {**TOPIC, "name": n}, n)
        jsonio.write(store.workdir(q) / "script.json", _said("But here is the thing about it."))
    p, seen = written(store, monkeypatch, [GOOD])
    got = script.run(store, p)
    assert '"here is the thing"' in seen[0] and got["avoided"] >= 1


def test_the_film_opens_on_something_concrete_and_never_on_a_greeting():
    vague = {"chapters": [{"sentences": [{"text": "money is a strange thing."}, {"text": "Welcome back to the channel."}]}]}
    sharp = {"chapters": [{"sentences": [{"text": "On 16 September 1992, Britain lost a fight with the markets."}]}]}
    named = {"chapters": [{"sentences": [{"text": "The Bank of England ran out of options."}]}]}
    assert len(script.opening(vague)) == 2 and script.opening(sharp) == [] and script.opening(named) == []


def test_a_possessive_is_the_same_name():
    """9 Nov 2026: "Soros's bet" was flagged as a name in no fact, though Soros was in the facts; drafts were rewritten for nothing."""
    ev = EV + [{"id": "E9", "quote": "George Soros made a profit of about $1 billion.", "url": "u", "source": "s"}]
    assert verify.check(doc(line("Soros's bet paid off.", "E9")), ev) == []
    assert verify.check(doc(line("George Soros’s bet paid off.", "E9")), ev) == []


TOLLS = [line("In 2023 the canal earned $10.25 billion from shipping toll fees.", "E1"), line("Those shipping toll fees kept the state afloat."),
         line("Shipping toll fees became a lifeline.")]


def test_a_phrase_repeated_close_together_is_said_again_differently(store, monkeypatch):
    fix = {"fixed": [{"sentence": "Those shipping toll fees kept the state afloat.", "text": "That money kept the state afloat.", "sources": []},
                     {"sentence": "Shipping toll fees became a lifeline.", "text": "It became a lifeline.", "sources": []}]}
    p, seen = written(store, monkeypatch, [{"title": "T", "chapters": [{"title": "One", "sentences": deepcopy(TOLLS)}]}], fixes=[fix])
    got = script.run(store, p)
    assert "That money kept the state afloat. It became a lifeline." in saved(store, p) and got["rephrased"] == 2
    assert any(s.startswith("These sentences repeat") and "shipping toll fees" in s for s in seen)


def test_a_rephrasing_that_breaks_a_fact_is_taken_back(store, monkeypatch):
    fix = {"fixed": [{"sentence": "Those shipping toll fees kept the state afloat.", "text": "That $99 billion kept the state afloat.", "sources": ["E1"]}]}
    p, _ = written(store, monkeypatch, [{"title": "T", "chapters": [{"title": "One", "sentences": deepcopy(TOLLS)}]}], fixes=[fix])
    script.run(store, p)
    assert "Those shipping toll fees kept the state afloat." in saved(store, p) and "$99" not in saved(store, p)


THREE = {"title": "T", "chapters": [{"title": "One", "sentences": [line("In 2023 the canal earned $10.25 billion.", "E1")]},
                                   {"title": "Two", "sentences": [line("The Ever Given blocked the canal for 6 days.", "E2")]},
                                   {"title": "Three", "sentences": [line("The canal is 193.30 km long.", "E3")]}]}


FIVE = {"title": "T", "chapters": [{"title": str(n), "sentences": [line(t, e)]} for n, (t, e) in enumerate([
    ("In 2023 the canal earned $10.25 billion.", "E1"), ("The Ever Given blocked the canal for 6 days.", "E2"), ("The canal is 193.30 km long.", "E3"),
    ("In 2023 the canal earned a record.", "E1"), ("The canal joins the Mediterranean to the Red Sea.", "E3")])]}


def chapters(store, p):
    return [[s["text"] for s in c["sentences"]] for c in jsonio.read(store.workdir(p) / "script.json", {})["chapters"]]


def test_a_chapter_that_closes_the_matter_ends_on_a_reason_to_keep_watching(store, monkeypatch):
    """Japan's and Argentina's chapters ended on summaries ("leaving behind a nation in total chaos"); a viewer decides
    at each chapter's end whether to stay (10 Nov 2026)."""
    p, seen = written(store, monkeypatch, [THREE], bridges=[{"bridges": [{"chapter": 0, "text": "So what could stop the money?"}]}])
    got = script.run(store, p)
    assert chapters(store, p)[0][-1] == "So what could stop the money?" and got["bridged"] == 1
    asked = next(x for x in seen if x.startswith("A viewer decides"))
    assert "In 2023 the canal earned $10.25 billion." in asked and "The Ever Given blocked" in asked


def test_a_bridge_brings_in_no_fact_and_never_ends_the_film(store, monkeypatch):
    bridges = {"bridges": [{"chapter": 0, "text": "Then came $99 billion of losses."}, {"chapter": 1, "text": "Why did Panama celebrate?"},
                           {"chapter": 2, "text": "What happens next?"}, {"chapter": 1, "text": "But the worst was still to come, and it would come far sooner than anyone at the time expected."}]}
    p, _ = written(store, monkeypatch, [THREE], bridges=[bridges])
    got = script.run(store, p)
    assert chapters(store, p) == [[s["text"] for s in c["sentences"]] for c in THREE["chapters"]] and got["bridged"] == 0


def test_a_polish_whose_model_is_down_leaves_the_script_as_written(store, monkeypatch):
    from studio.core.errors import QuotaExhausted
    p, _ = written(store, monkeypatch, [THREE])

    def down(*a, **k):
        raise QuotaExhausted("no free tier answered")
    monkeypatch.setattr(script, "_bridges", down)
    monkeypatch.setattr(script, "_rephrase", down)
    got = script.run(store, p)
    assert got["bridged"] == got["rephrased"] == 0 and chapters(store, p)[2] == ["The canal is 193.30 km long."]


@pytest.mark.parametrize("text", ["Find out how policy built that wealth.", "Watch why the policy breaks down.", "Discover what happened next.",
                                  "Stay tuned for the crash.", "Witness the bolder experiments.", "Let's see what the bank did."])
def test_a_bridge_spoken_to_the_viewer_like_a_trailer_is_refused(store, monkeypatch, text):
    """Asked to vary its bridges, the model wrote "Find out...", "Discover...", "Witness..." for Japan (10 Nov 2026)."""
    p, _ = written(store, monkeypatch, [THREE], bridges=[{"bridges": [{"chapter": 0, "text": text}]}])
    assert script.run(store, p)["bridged"] == 0


def test_a_bridge_that_states_what_happened_is_dropped(store, monkeypatch):
    """For Japan the model ended a chapter on "Inter-bank lending rates climbed sharply to cool the speculative fever.":
    a new fact with no number or name, so code alone let it through (10 Nov 2026)."""
    bridges = {"bridges": [{"chapter": 0, "text": "Why did lending rates climb so sharply?"}, {"chapter": 1, "text": "So who would blink first?"}]}
    p, seen = written(store, monkeypatch, [FIVE], bridges=[bridges], claims=[{"states": [0]}])
    assert script.run(store, p)["bridged"] == 1 and chapters(store, p)[1][-1] == "So who would blink first?"
    asked = next(x for x in seen if x.startswith("Each line below ends"))
    assert "0: Why did lending rates" in asked and "1: So who would" in asked


def test_a_bridge_is_a_question_and_at_most_half_the_chapters_get_one(store, monkeypatch):
    """Asked for hints as well as questions, the cheap model wrote headlines and claims; and a question at every chapter's
    end would be one template (10 Nov 2026)."""
    bridges = {"bridges": [{"chapter": 0, "text": "Yet the worst was still ahead."}, {"chapter": 1, "text": "So who would blink first?"},
                           {"chapter": 2, "text": "What could stop it now?"}, {"chapter": 3, "text": "And who would pay?"}]}
    p, seen = written(store, monkeypatch, [FIVE], bridges=[bridges])
    assert script.run(store, p)["bridged"] == 2 and [c[-1] for c in chapters(store, p)][1:3] == ["So who would blink first?", "What could stop it now?"]
    assert "at most 2" in next(x for x in seen if x.startswith("A viewer decides"))


def test_a_writer_that_fails_after_a_draft_finishes_that_draft_instead_of_starting_over(store, monkeypatch):
    """The Argentina pilot of 11 Nov 2026 lost its draft twice: the re-draft timed out, then met a 503, and each retry
    began again from nothing on the writer's twenty drafts a day."""
    from studio.core.errors import LLMError
    bad = line("In 2023 the canal earned $99 billion.", "E1")
    fix = {"fixed": [{"sentence": "In 2023 the canal earned $99 billion.", "text": "That year it earned a record $10.25 billion.", "sources": ["E1"]}]}
    p, seen = written(store, monkeypatch, [_film(bad)], fixes=[fix])
    real = llm.complete
    drafts = []

    def complete(prompt, **k):
        if prompt.startswith("Write the narration"):
            drafts.append(prompt)
            if len(drafts) > 1:
                raise LLMError("the writer's Gemini models failed: gemini gemini-3.8-flash 503")
        return real(prompt, **k)
    monkeypatch.setattr(llm, "complete", complete)
    got = script.run(store, p)
    assert len(drafts) == 2 and "a record $10.25 billion" in saved(store, p) and "$99" not in saved(store, p) and got["attempts"] == 1


def test_a_writer_that_fails_on_its_first_draft_still_waits_and_tries_later(store, monkeypatch):
    from studio.core.errors import LLMError
    p, _ = written(store, monkeypatch, [GOOD])

    def down(prompt, **k):
        raise LLMError("the writer's Gemini models failed: 503")
    monkeypatch.setattr(llm, "complete", down)
    with pytest.raises(LLMError):
        script.run(store, p)


# --- the story is shaped before it is written, for this channel's own viewers (15 Nov 2026) --------------------------

def test_the_writer_writes_for_this_channel_and_its_viewers(store, monkeypatch):
    """A channel is a folder: the same writer must sound like a wildlife channel for one and a finance channel for another."""
    p, seen = written(store, monkeypatch, [GOOD])
    script.run(store, p)
    assert store.channel.name in seen[0] and (store.channel.niche or store.channel.format) in seen[0]


def test_the_story_has_a_chosen_shape_ordered_reveals_and_a_payoff_it_does_not_overpromise():
    """The dollar's script opened on "the day the world loses faith in printed paper", a collapse its facts never showed,
    then recited one fact a sentence (15 Nov 2026)."""
    beats = script.SCHEMA["properties"]["beats"]
    assert {"structure", "reveals", "payoff"} <= set(beats["properties"]) <= set(beats["required"]) | {"structure", "reveals", "payoff"}
    assert {"structure", "reveals", "payoff"} <= set(beats["required"])
    for rule in ("mystery", "chronology", "never promise", "because, so, but"):
        assert rule in script.PROMPT
