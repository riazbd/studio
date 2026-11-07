from studio.production import reading as voice


def test_sentences_get_natural_pauses():
    s = voice.sentences("He ran. Then, at last, the town slept... And the light fades.")
    assert s == ["He ran.", "Then, at last, the town slept...", "And the light fades."]
    p = voice.pauses(s)
    assert len(p) == 3 and p[1] > p[0]  # a trailing "..." holds longer than a plain full stop
    assert p[-1] == voice.END_PAUSE


def test_pauses_vary_but_stay_natural():
    s = [f"Sentence number {i} ends here." for i in range(20)]
    p = voice.pauses(s)
    assert len(set(round(x, 3) for x in p[:-1])) > 3 and all(0.3 <= x <= 0.9 for x in p[:-1])


def test_paragraph_breaks_hold_longer():
    s = voice.sentences("One. Two.\n\nThree.")
    p = voice.pauses(s, breaks={1})
    assert p[1] >= 0.85 and p[0] < 0.7


def test_groups_never_cross_a_chapter_break():
    s = voice.sentences("A one. B two. C three. D four.")
    g = voice.groups(s, breaks={1}, max_words=100)
    assert g == [("A one. B two.", 1), ("C three. D four.", 3)]


def test_groups_split_long_runs():
    s = [" ".join(["w"] * 20) + "." for _ in range(5)]
    assert [last for _, last in voice.groups(s, max_words=45)] == [1, 3, 4]


def test_chapter_breaks_index_sentences():
    assert voice.chapter_breaks(["A. B.", "C.", "D. E."]) == [1, 2]


def test_chunks_carry_the_pause_after_them():
    out = voice.chunks("A one. B two. C three.", breaks=[0], max_words=100)
    assert [t for t, _ in out] == ["A one.", "B two. C three."]
    assert out[0][1] >= 0.85 and out[-1][1] == voice.END_PAUSE


def test_trim_keeps_a_breath_of_silence():
    import numpy as np
    sr = 1000
    a = np.concatenate([np.zeros(500), np.full(200, 0.3), np.zeros(800)]).astype(np.float32)
    t = voice.trim(a, sr)
    assert len(t) == 200 + 2 * int(sr * voice.EDGE)
