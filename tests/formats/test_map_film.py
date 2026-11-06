import numpy as np
import pytest

from studio.formats.map_film import kit, steps, voice


def words(s, gap=0.5):
    return [{"word": w, "start": i * gap, "end": i * gap + 0.4} for i, w in enumerate(s.split())]


def test_a_cue_is_timed_from_the_narrators_words():
    t = kit.find_cues("The dog ran far. Snow fell on the town.", words("The dog ran far. Snow fell on the town."),
                      [("snow", "snow fell")], lead=1.0)
    assert t["snow"] == pytest.approx(4 * 0.5 + 1.0)


def test_a_year_in_digits_only_blurs_the_timing_nearby():
    script = "In nineteen oh one he built a fence around the ranch."
    heard = "In 1901 he built a fence around the ranch."
    t = kit.find_cues(script, words(heard), [("fence", "a fence")], lead=0)
    assert t["fence"] == pytest.approx(heard.split().index("a") * 0.5)


def test_a_cue_missing_from_the_script_is_an_error_not_a_silent_jump():
    with pytest.raises(ValueError, match="cue not in script"):
        kit.find_cues("The dog ran.", words("The dog ran."), [("cat", "the cat")])


def test_cues_must_come_in_order():
    with pytest.raises(ValueError):
        kit.find_cues("One two three.", words("One two three."), [("three", "three"), ("one", "one")])


def test_the_camera_never_leaves_the_picture():
    src = np.zeros((400, 800, 3), np.uint8)
    _, m = kit.view(src, 0.1, -500, 9000)
    # the view's corners stay inside the source
    x0, y0 = -m[0, 2] / m[0, 0], -m[1, 2] / m[1, 1]
    assert x0 >= -1e-3 and y0 >= -1e-3 and x0 + kit.W / m[0, 0] <= 800.01 and y0 + kit.H / m[1, 1] <= 400.01


def test_path_eases_between_keys_and_holds_at_the_ends():
    keys = [(0, 1.0, 10.0), (2, 3.0, 30.0)]
    assert kit.path(-1, keys) == (1.0, 10.0) and kit.path(5, keys) == (3.0, 30.0)
    assert kit.path(1, keys) == pytest.approx((2.0, 20.0))


def test_shots_dissolve_into_each_other():
    a = lambda t: np.full((kit.H, kit.W, 3), 100, np.uint8)  # noqa: E731
    b = lambda t: np.full((kit.H, kit.W, 3), 200, np.uint8)  # noqa: E731
    shots = [(0.0, a), (10.0, b)]
    assert kit.compose(shots, 100, 5)[0, 0, 0] == 100
    assert kit.compose(shots, 100, 11)[0, 0, 0] == 200
    assert 100 < kit.compose(shots, 100, 10 - kit.XF / 2)[0, 0, 0] < 200


def test_chunks_are_whole_sentences_and_never_cross_a_chapter():
    body = " ".join(f"Sentence number {i} goes on for a little while here." for i in range(60))
    chunks, gaps = voice.plan([("A", body), ("B", "A short chapter.")])
    assert all(c.endswith(".") and len(c.split()) <= voice.MAX_WORDS for c in chunks)
    assert chunks[-1] == "A short chapter." and gaps[-2] == voice.CHAPTER_GAP and gaps[-1] == voice.CHAPTER_GAP


def test_a_chunk_already_read_is_not_read_again_until_its_text_changes(tmp_path, monkeypatch):
    from studio.core.channel import Voice
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    v = Voice("Puck", "d", ("m",))
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    assert reads == ["One.", "Two."]
    voice.read_chunks(v, ["One.", "Changed."], tmp_path)
    assert reads[-1] == "Changed." and len(reads) == 3


def test_a_reading_the_ear_keeps_doubting_is_never_kept(tmp_path, monkeypatch):
    from studio.core.channel import Voice
    from studio.core.errors import LLMError
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: False)
    with pytest.raises(LLMError):
        voice.read_chunks(Voice("Puck", "d", ("m",)), ["One."], tmp_path)
    assert not (tmp_path / "000.wav").exists()


@pytest.mark.parametrize("seconds,code", [(0, "0:00"), (65.4, "1:05"), (3725, "1:02:05")])
def test_timecodes(seconds, code):
    assert steps.timecode(seconds) == code


def test_the_description_opens_chapters_at_zero_and_ends_with_sources():
    cfg = {"description": "Hello.", "chapter": [{"title": "One", "cue": "a"}, {"title": "Two", "cue": "b"}]}
    d = steps.description(cfg, {"a": 0.7, "b": 75.0}, "Sources:\n- x")
    assert "0:00 One" in d and "1:15 Two" in d and d.rstrip().endswith("- x")


def test_a_description_too_long_for_youtube_holds_the_film():
    from studio.core.errors import CheckFailed
    with pytest.raises(CheckFailed):
        steps.description({"description": "x" * 5001}, {}, "")


def test_the_mix_crossfades_at_the_named_points_and_lifts_at_the_end():
    from studio.formats.map_film import render
    music = [{"name": "a", "gain": 0.07}, {"name": "b", "from": "turn", "gain": 0.06}]
    f = render.mix_filter(music, {"turn": 100.0, "end_voice": 200.0}, 220.0, 0.7)
    assert "adelay=700|700" in f and "adelay=99000|99000" in f and "amix=inputs=3" in f and "loudnorm" in f and "volume=0.07" in f
