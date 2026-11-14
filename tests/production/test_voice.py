import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.channel import Voice
from studio.core.errors import CheckFailed, LLMError
from studio.production import voice


def test_chunks_are_whole_sentences_under_the_drift_limit_and_never_cross_a_chapter():
    """Gemini 3.8 drifts to another voice about every 1,900 characters in one request (forum reports, Nov 2026)."""
    body = " ".join(f"Sentence number {i} goes on for a little while here." for i in range(60))
    chunks, gaps = voice.plan([("A", body), ("B", "A short chapter.")])
    assert all(c.endswith(".") and len(c) <= voice.MAX_CHARS < 1500 for c in chunks)
    assert chunks[-1] == "A short chapter." and gaps[-2] == voice.CHAPTER_GAP and gaps[-1] == voice.CHAPTER_GAP


def test_a_chunk_already_read_is_not_read_again_until_its_text_changes(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 145})
    v = Voice("Puck", "d", ("m",))
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    assert reads == ["One.", "Two."]
    voice.read_chunks(v, ["One.", "Changed."], tmp_path)
    assert reads[-1] == "Changed." and len(reads) == 3


def test_a_reading_the_ear_keeps_doubting_is_never_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: False)
    with pytest.raises(LLMError):
        voice.read_chunks(Voice("Puck", "d", ("m",)), ["One."], tmp_path)
    assert not (tmp_path / "000.wav").exists()


def test_the_narration_comes_from_the_machine_written_script(store):
    p = store.create("a-film", TOPIC)
    jsonio.write(store.workdir(p) / "script.json", {"chapters": [{"title": "One", "text": "Hello there."}]})
    assert voice.chapters(store, p) == [("One", "Hello there.")]


def test_no_script_holds_the_video(store):
    p = store.create("a-film", TOPIC)
    with pytest.raises(CheckFailed, match="script"):
        voice.chapters(store, p)


def _ok(monkeypatch, prints):
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    it = iter(prints)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: next(it))


def test_a_take_whose_pitch_drifts_15_percent_is_read_again(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 145}, {"f0": 140, "wpm": 145}, {"f0": 112, "wpm": 145}])
    voice.read_chunks(Voice("Puck", "", ("m",)), ["One.", "Two."], tmp_path)
    assert reads == ["One.", "Two.", "Two."]


def test_a_slow_take_is_read_again_faster_and_the_closest_take_is_kept(tmp_path, monkeypatch):
    styles = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: styles.append(v.style) or (b"RIFF" + bytes([len(styles)]), "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 120}, {"f0": 110, "wpm": 140}, {"f0": 110, "wpm": 135}])
    voice.read_chunks(Voice("Puck", "storyteller", ("m",)), ["One two three."], tmp_path)
    assert styles[0] == "storyteller" and "faster" in styles[1]
    assert (tmp_path / "000.wav").read_bytes() == b"RIFF" + bytes([2])  # 140 wpm was the closest to the band


def test_every_take_drifting_waits_instead_of_looping(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 145}] + [{"f0": 160, "wpm": 145}] * voice.TRIES)
    with pytest.raises(LLMError):
        voice.read_chunks(Voice("Puck", "", ("m",)), ["One.", "Two."], tmp_path)
    assert not (tmp_path / "001.wav").exists()


def test_a_hurried_take_is_read_again_slower(tmp_path, monkeypatch):
    """The owner, 14 Nov 2026: "why is the voice-over so fast?" 151 wpm overall, but 182 while speaking: a take over
    160 is read again, slower."""
    styles = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: styles.append(v.style) or (b"RIFF" + bytes([len(styles)]), "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 172}, {"f0": 110, "wpm": 150}])
    voice.read_chunks(Voice("Puck", "storyteller", ("m",)), ["One two three."], tmp_path)
    assert len(styles) == 2 and "slowly" in styles[1]
    assert (tmp_path / "000.wav").read_bytes() == b"RIFF" + bytes([2])
