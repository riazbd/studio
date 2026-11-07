import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.channel import Voice
from studio.core.errors import CheckFailed, LLMError
from studio.production import voice


def test_chunks_are_whole_sentences_and_never_cross_a_chapter():
    body = " ".join(f"Sentence number {i} goes on for a little while here." for i in range(60))
    chunks, gaps = voice.plan([("A", body), ("B", "A short chapter.")])
    assert all(c.endswith(".") and len(c.split()) <= voice.MAX_WORDS for c in chunks)
    assert chunks[-1] == "A short chapter." and gaps[-2] == voice.CHAPTER_GAP and gaps[-1] == voice.CHAPTER_GAP


def test_a_chunk_already_read_is_not_read_again_until_its_text_changes(tmp_path, monkeypatch):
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
