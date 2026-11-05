import base64
import io
import wave

import pytest

from sf import speech


class Resp:
    def __init__(self, status, pcm=b""):
        self.status_code = status
        self.text = "Generate content requests per day limit exceeded" if status == 429 else ""
        self._pcm = pcm

    def json(self):
        return {"candidates": [{"content": {"parts": [{"inlineData": {
            "mimeType": "audio/L16;rate=24000", "data": base64.b64encode(self._pcm).decode()}}]}}]}


def test_coverage_finds_a_chunk_the_voice_skipped():
    heard = [{"word": w} for w in "The dog ran far.".split()]
    assert speech.coverage(["The dog ran far.", "Snow fell on the town."], heard) == [1.0, 0.0]


def test_coverage_ignores_case_and_punctuation():
    heard = [{"word": w} for w in ["in", "1925,", "NOME", "waited..."]]
    assert speech.coverage(["In 1925, Nome waited."], heard) == [1.0]


def test_synth_returns_a_24k_wav(monkeypatch, rt):
    seen = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: seen.append((url, kw)) or Resp(200, b"\0\0" * 2400))
    wav, model = speech.synth("The dog ran.")
    w = wave.open(io.BytesIO(wav))
    assert w.getframerate() == 24000 and w.getnframes() == 2400 and model == speech.MODELS[0]
    url, kw = seen[0]
    assert speech.MODELS[0] in url
    text = kw["json"]["contents"][0]["parts"][0]["text"]
    # the direction sits in a profile header, so the model never reads it aloud
    assert text.endswith("#### TRANSCRIPT\nThe dog ran.") and speech.DIRECTION in text
    assert kw["json"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == speech.VOICE


def test_synth_out_of_quota_everywhere_waits_for_tomorrow(monkeypatch, rt):
    calls = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: calls.append(url) or Resp(429))
    monkeypatch.setattr(speech.time, "sleep", lambda s: None)
    with pytest.raises(speech.QuotaExhausted):
        speech.synth("The dog ran.")
    assert {m for m in speech.MODELS if any(m in u for u in calls)} == set(speech.MODELS)


def test_synth_falls_back_to_the_next_model(monkeypatch, rt):
    monkeypatch.setattr(speech.requests, "post",
                        lambda url, **kw: Resp(404) if speech.MODELS[0] in url else Resp(200, b"\0\0" * 10))
    monkeypatch.setattr(speech.time, "sleep", lambda s: None)
    wav, model = speech.synth("Hi.")
    assert wav[:4] == b"RIFF" and model == speech.MODELS[1]


def test_a_pinned_model_waits_for_its_own_quota(monkeypatch, rt):
    calls = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: calls.append(url) or Resp(429))
    with pytest.raises(speech.QuotaExhausted):
        speech.synth("Hi.", models=("m-one",))
    assert len(calls) == 1 and "m-one" in calls[0]  # a daily limit is not retried


def test_the_narrator_is_never_directed_deep_or_low():
    # the owner rejected a deep, heavy narrator (2026-11-06)
    assert speech.VOICE == "Puck"
    words = speech.DIRECTION.lower().replace(",", " ").split()
    assert "low" not in words and "never deep" in speech.DIRECTION.lower()


def test_extras_catch_words_the_script_never_had():
    heard = [{"word": w} for w in "the dog ran you are a narrator snow fell".split()]
    assert speech.extras(["The dog ran.", "Snow fell."], heard) == [0, 4]
