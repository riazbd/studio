import pytest

from sf import script
from sf.script import Beat, PlanError, Script

CAST = {"hachi": {"desc": "a cream Akita dog", "label": "the dog"}}


def words(n, start=0):
    return " ".join(f"w{i}" for i in range(start, start + n))


def make(kind="short", per_beat=5, n=20, framing=None, animate=None, motion="the ears twitch, he stays sitting"):
    framing = framing or ["wide", "medium", "close"]
    beats = []
    for i in range(n):
        beats.append(Beat(id=f"b{i + 1:02d}", words=words(per_beat, i * per_beat), cast=["hachi"],
                          image="HACHI sits by the station gate at dusk", motion=motion,
                          framing=framing[i % len(framing)], animate=animate(i) if animate else True,
                          chapter=0))
    return Script(title="T", kind=kind, narration=words(per_beat * n), cast=CAST, beats=beats, music="piano")


@pytest.fixture
def clean_lint(fake_llm):
    return fake_llm(lint={"problems": []})


def test_valid_short_passes(clean_lint):
    script.validate(make())


def test_short_word_bounds(clean_lint):
    with pytest.raises(PlanError, match="words"):
        script.validate(make(per_beat=4, n=20))  # 80 words
    with pytest.raises(PlanError, match="words"):
        script.validate(make(per_beat=7, n=20))  # 140 words


def test_words_mismatch_rejected(clean_lint):
    sc = make()
    sc.beats[3].words = "an invented line"
    with pytest.raises(PlanError, match="narration"):
        script.validate(sc)


def test_words_match_ignores_case_and_punctuation(clean_lint):
    sc = make()
    sc.narration = sc.narration.upper().replace(" ", ",  ", 3)
    script.validate(sc)


def test_variety_rule(clean_lint):
    with pytest.raises(PlanError, match="close"):
        script.validate(make(framing=["close"]))


def test_figurative_words_flagged(fake_llm):
    fake_llm(lint={"problems": []})
    with pytest.raises(PlanError, match="spider"):
        script.validate(make(motion="cracks spider across the window"))
    fake_llm(lint={"problems": [{"beat": "b02", "phrase": "rain pours like tears", "fix": "heavy rain falls"}]})
    with pytest.raises(PlanError, match="tears"):
        script.validate(make())


def test_long_animate_fraction(clean_lint):
    with pytest.raises(PlanError, match="animate"):
        script.validate(make(kind="long", per_beat=15, n=100, animate=lambda i: i % 2 == 0))  # 50%: too much Wan
    script.validate(make(kind="long", per_beat=15, n=100, animate=lambda i: i % 3 == 0))  # 34%


def test_unknown_cast_rejected(clean_lint):
    sc = make()
    sc.beats[0].cast = ["prof"]
    with pytest.raises(PlanError, match="prof"):
        script.validate(sc)


def _story():
    return {"title": "Hachiko", "summary": "A dog waits.", "true_story": False, "family": "loyal animals",
            "teaser_of": None, "sources": ""}


def test_plan_rejected_when_words_mismatch(fake_llm):
    good = make()
    bad = [{**b.__dict__, "words": "made up words here"} for b in good.beats]
    fake = fake_llm(
        script_short={"title": "T", "narration": good.narration, "cast": CAST, "music": "piano"},
        beats={"beats": bad},
        lint={"problems": []},
    )
    with pytest.raises(PlanError):
        script.write(_story(), "short")
    assert fake.count("beats") == 3


def test_write_returns_valid_script(fake_llm):
    good = make()
    fake_llm(
        script_short={"title": "T", "narration": good.narration, "cast": CAST, "music": "piano"},
        beats={"beats": [b.__dict__ for b in good.beats]},
        lint={"problems": []},
    )
    sc = script.write(_story(), "short")
    assert len(sc.beats) == 20 and sc.beats[0].cast == ["hachi"] and sc.music == "piano"


def test_true_story_goes_through_factcheck(fake_llm):
    good = make()
    fake = fake_llm(
        script_short={"title": "T", "narration": "draft", "cast": CAST, "music": "piano"},
        factcheck={"claims": [], "narration": good.narration},
        beats={"beats": [b.__dict__ for b in good.beats]},
        lint={"problems": []},
    )
    sc = script.write({**_story(), "true_story": True}, "short")
    assert fake.count("factcheck") == 1 and sc.narration == good.narration


def test_short_narration_gets_resized(fake_llm):
    good = make()
    fake = fake_llm(
        script_short={"title": "T", "narration": words(71), "cast": CAST, "music": "piano"},
        resize={"narration": good.narration},
        beats={"beats": [b.__dict__ for b in good.beats]},
        lint={"problems": []},
    )
    sc = script.write(_story(), "short")
    assert fake.count("resize") == 1 and fake.count("script_short") == 1 and sc.narration == good.narration


def test_script_roundtrip():
    sc = make()
    assert Script.from_dict(sc.to_dict()) == sc


def test_long_beats_too_long_for_a_clip_get_a_pan():
    sc = make(kind="long", per_beat=10, n=60, animate=lambda i: True)
    for i in range(0, 60, 4):
        sc.beats[i].words = words(20, 10000 + i * 20)  # a beat longer than one 81-frame clip can cover
    script._balance_animate(sc.beats)
    assert all(not b.animate for b in sc.beats if len(b.words.split()) > script.MAX_ANIMATED_WORDS)
    frac = sum(b.animate for b in sc.beats) / len(sc.beats)
    assert script.ANIMATE_FRAC[0] <= frac <= script.ANIMATE_FRAC[1]


def test_beats_accept_a_bare_list(fake_llm):
    good = make()
    fake_llm(script_short={"title": "T", "narration": good.narration, "cast": CAST, "music": "piano"},
             beats=[b.__dict__ for b in good.beats], lint=[])
    assert len(script.write(_story(), "short").beats) == 20


def test_beat_cast_names_are_case_insensitive(fake_llm):
    good = make()
    shouted = [{**b.__dict__, "cast": ["HACHI"]} for b in good.beats]
    fake_llm(script_short={"title": "T", "narration": good.narration, "cast": {"Hachi": CAST["hachi"]}, "music": "p"},
             beats={"beats": shouted}, lint={"problems": []})
    assert script.write(_story(), "short").beats[0].cast == ["hachi"]
