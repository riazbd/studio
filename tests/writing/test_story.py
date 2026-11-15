"""The story stage (16 Nov 2026): the first three films were generic subjects told without an idea ("jora tali"), and half
the viewers left in the first 90 seconds. Before a sentence is written the film gets a pitch, chosen from several, built on
something the viewer has noticed in their own life; after the script passes its facts, an editor scores it and a weak one
is written once more with the editor's notes."""
from studio.core.errors import LLMError
from studio.providers import llm
from studio.writing import story

PITCH = {"hook": "Buffets were everywhere in 2010; now they are hard to find.", "question": "Where did the buffets go?",
         "myth": "People think the pandemic killed them.", "answer": "Their landlords' rents and food costs did.",
         "view": "The all-you-can-eat deal only ever worked while food was cheap.", "title": "Why Buffets Disappeared"}


def pitches(n=5):
    return {"pitches": [{**PITCH, "title": f"Pitch {i}"} for i in range(n)]}


def fake(monkeypatch, answers):
    """answers: job -> list of replies (or an exception to raise). seen keeps (job, prompt)."""
    seen = []

    def complete(prompt, **k):
        job = "pitch" if prompt.startswith(story.PITCH_HEAD) else "pick" if prompt.startswith(story.PICK_HEAD) else "edit"
        seen.append((job, prompt))
        got = answers[job].pop(0)
        if isinstance(got, Exception):
            raise got
        return got
    monkeypatch.setattr(llm, "complete", complete)
    return seen


def test_the_editor_picks_one_of_several_pitches(monkeypatch):
    seen = fake(monkeypatch, {"pitch": [pitches()], "pick": [{"best": 2, "why": "the hook is in everyone's life"}]})
    got = story.pitch({"name": "Buffet", "angle": "why buffets vanished"}, [{"id": "E1", "quote": "q"}])
    assert got["title"] == "Pitch 2"
    assert [j for j, _ in seen] == ["pitch", "pick"]
    assert "Buffet" in seen[0][1] and "E1: q" in seen[0][1]


def test_a_pitch_is_asked_for_an_everyday_hook_a_myth_and_a_view():
    for rule in ("noticed in their own", "easy answer", "point of view", "Never advise"):
        assert rule in story.PITCH_PROMPT
    assert set(story.PITCH_KEYS) >= {"hook", "question", "myth", "answer", "view", "title"}


def test_a_choice_out_of_range_takes_the_first_pitch(monkeypatch):
    fake(monkeypatch, {"pitch": [pitches(3)], "pick": [{"best": 9}]})
    assert story.pitch({"name": "Buffet"}, [])["title"] == "Pitch 0"


def test_pitches_missing_a_part_are_left_out(monkeypatch):
    half = {k: v for k, v in PITCH.items() if k != "view"}
    fake(monkeypatch, {"pitch": [{"pitches": [half, {**PITCH, "title": "Whole"}]}], "pick": [{"best": 0}]})
    assert story.pitch({"name": "Buffet"}, [])["title"] == "Whole"


def test_no_pitch_when_the_model_is_down_or_answers_nothing(monkeypatch):
    fake(monkeypatch, {"pitch": [LLMError("down")]})
    assert story.pitch({"name": "Buffet"}, []) is None
    fake(monkeypatch, {"pitch": [{"pitches": []}]})
    assert story.pitch({"name": "Buffet"}, []) is None


def test_the_editor_down_still_gives_the_first_pitch(monkeypatch):
    fake(monkeypatch, {"pitch": [pitches()], "pick": [LLMError("down")]})
    assert story.pitch({"name": "Buffet"}, [])["title"] == "Pitch 0"


def test_the_pitch_becomes_the_writers_brief():
    brief = story.brief(PITCH)
    for part in PITCH.values():
        assert part in brief
    assert story.brief(None) == ""


DRAFT = {"title": "T", "chapters": [{"title": "One", "sentences": [{"text": "In 2010 buffets were everywhere.", "sources": ["E1"]}]}]}


def test_the_editor_scores_the_script_and_gives_notes(monkeypatch):
    fake(monkeypatch, {"edit": [{"scores": {k: 8 for k in story.RUBRIC}, "notes": ["cut the list in chapter 2"]}]})
    got = story.critique(DRAFT, PITCH)
    assert got["score"] == 8 and got["notes"] == ["cut the list in chapter 2"]


def test_the_score_is_the_weakest_part_not_the_average(monkeypatch):
    """A film with a dead opening loses its viewers however good the rest is."""
    scores = {k: 9 for k in story.RUBRIC}
    scores["hook"] = 3
    fake(monkeypatch, {"edit": [{"scores": scores, "notes": []}]})
    assert story.critique(DRAFT, PITCH)["score"] == 3


def test_the_editor_reads_the_rubric_and_never_asks_for_new_facts():
    for k in story.RUBRIC:
        assert k in story.EDIT_PROMPT
    assert "no new facts" in story.EDIT_PROMPT


def test_no_score_when_the_editor_is_down_or_answers_badly(monkeypatch):
    fake(monkeypatch, {"edit": [LLMError("down")]})
    assert story.critique(DRAFT, PITCH) is None
    fake(monkeypatch, {"edit": [{"scores": {"hook": "great"}}]})
    assert story.critique(DRAFT, PITCH) is None


def test_weak_means_below_the_bar():
    assert story.weak({"score": story.BAR - 1, "notes": ["x"]})
    assert not story.weak({"score": story.BAR, "notes": []})
    assert not story.weak(None)


def run_film(store, monkeypatch, drafts, reviews, pitch_reply=None):
    """The whole script step with a fake model: writes come from drafts, the editor's scores from reviews."""
    from conftest import TOPIC
    from studio.core import jsonio
    from studio.writing import gates, script
    monkeypatch.setattr(gates, "all_problems", lambda draft: [])
    monkeypatch.setattr(script, "MIN_WORDS", 0)
    p = store.create("a-film", {**TOPIC, "name": "Buffet", "wikipedia": "Buffet"}, "T")
    jsonio.write(store.workdir(p) / "evidence.json", [{"id": "E1", "quote": "In 2010 buffets were everywhere.", "url": "u", "source": "s"}])
    writes = []

    def complete(prompt, **k):
        if prompt.startswith(story.PITCH_HEAD):
            return pitch_reply if pitch_reply is not None else {"pitches": [PITCH]}
        if prompt.startswith(story.PICK_HEAD):
            return {"best": 0}
        if prompt.startswith("You are the editor"):
            got = reviews.pop(0)
            return {"scores": {k: got for k in story.RUBRIC}, "notes": ["sharpen chapter 1"]}
        if prompt.startswith("Write the narration"):
            writes.append(prompt)
            return drafts.pop(0)
        return {"unsupported": []} if prompt.startswith("Fact-check") else {"bridges": []} if prompt.startswith("A viewer") else {"fixed": [], "states": [], "added": []}
    monkeypatch.setattr(llm, "complete", complete)
    return p, writes


def film(title):
    return {"title": title, "chapters": [{"title": "One", "sentences": [{"text": "In 2010 buffets were everywhere.", "sources": ["E1"]}]}]}


def test_the_writer_is_given_the_pitch_and_it_is_kept(store, monkeypatch):
    from studio.core import jsonio
    from studio.writing import script
    p, writes = run_film(store, monkeypatch, [film("A")], [8])
    got = script.run(store, p)
    assert PITCH["hook"] in writes[0] and PITCH["view"] in writes[0] and PITCH["question"] in writes[0]
    assert got["pitch"] == PITCH["title"] and got["score"] == 8 and len(writes) == 1
    assert jsonio.read(store.workdir(p) / "pitch.json", None) == PITCH


def test_a_weak_script_is_written_again_with_the_notes_and_the_better_one_kept(store, monkeypatch):
    from studio.core import jsonio
    from studio.writing import script
    p, writes = run_film(store, monkeypatch, [film("First"), film("Second")], [4, 8])
    got = script.run(store, p)
    assert len(writes) == 2 and "sharpen chapter 1" in writes[1] and "4/10" in writes[1]
    assert jsonio.read(store.workdir(p) / "script.json", {})["title"] == "Second" and got["score"] == 8


def test_a_rewrite_the_editor_likes_less_is_thrown_away(store, monkeypatch):
    from studio.core import jsonio
    from studio.writing import script
    p, writes = run_film(store, monkeypatch, [film("First"), film("Second")], [5, 3])
    got = script.run(store, p)
    assert jsonio.read(store.workdir(p) / "script.json", {})["title"] == "First" and got["score"] == 5


def test_no_pitch_still_writes_the_film_from_the_topics_angle(store, monkeypatch):
    from studio.writing import script
    p, writes = run_film(store, monkeypatch, [film("A")], [8], pitch_reply={"pitches": []})
    got = script.run(store, p)
    assert got["pitch"] == "" and len(writes) == 1 and "The pitch this film is made from" not in writes[0]
