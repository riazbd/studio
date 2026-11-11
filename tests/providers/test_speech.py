import base64
import io
import wave

import pytest

from studio.core.channel import Voice
from studio.providers import speech

VOICE = Voice("Puck", "curious, engaged storyteller", ("m-one", "m-two"))


class Resp:
    def __init__(self, status, pcm=b""):
        self.status_code = status
        self.text = "Generate content requests per day limit exceeded" if status == 429 else ""
        self._pcm = pcm

    def json(self):  # the Interactions API's answer (Gemini 3.8 TTS, checked live on 9 November 2026)
        return {"steps": [{"type": "model_output", "content": [{"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(self._pcm).decode()}]}]}


def _model(kw):
    return kw["json"]["model"]


def test_coverage_finds_a_chunk_the_voice_skipped():
    heard = [{"word": w} for w in "The dog ran far.".split()]
    assert speech.coverage(["The dog ran far.", "Snow fell on the town."], heard) == [1.0, 0.0]


def test_coverage_ignores_case_and_punctuation():
    heard = [{"word": w} for w in ["in", "1925,", "NOME", "waited..."]]
    assert speech.coverage(["In 1925, Nome waited."], heard) == [1.0]


def test_synth_returns_a_24k_wav(monkeypatch, rt):
    seen = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: seen.append((url, kw)) or Resp(200, b"\0\0" * 2400))
    wav, model = speech.synth("The dog ran.", VOICE)
    w = wave.open(io.BytesIO(wav))
    assert w.getframerate() == 24000 and w.getnframes() == 2400 and model == "m-one"
    url, kw = seen[0]
    assert url.endswith("/v1beta/interactions") and _model(kw) == "m-one"
    item = kw["json"]["input"][0]["content"][0]
    # Gemini 3.8 reads the text word for word; the delivery goes in a short style, never an "Audio Profile" header
    assert item["text"] == "The dog ran." and "PROFILE" not in str(kw["json"])
    assert item["annotations"] == [{"type": "speech_metadata", "style": VOICE.style}]
    assert kw["json"]["generation_config"]["speech_config"] == [{"voice": "Puck"}]


def test_synth_out_of_quota_everywhere_waits_for_tomorrow(monkeypatch, rt):
    calls = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: calls.append(_model(kw)) or Resp(429))
    monkeypatch.setattr(speech.time, "sleep", lambda s: None)
    with pytest.raises(speech.QuotaExhausted):
        speech.synth("The dog ran.", VOICE)
    assert set(calls) == set(VOICE.models)


def test_synth_falls_back_to_the_next_model(monkeypatch, rt):
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: Resp(404) if _model(kw) == "m-one" else Resp(200, b"\0\0" * 10))
    monkeypatch.setattr(speech.time, "sleep", lambda s: None)
    wav, model = speech.synth("Hi.", VOICE)
    assert wav[:4] == b"RIFF" and model == "m-two"


def test_a_second_key_reads_when_the_first_is_out_of_quota(monkeypatch, rt):
    from dataclasses import replace

    from studio.core import runtime
    runtime.set(cfg=replace(runtime.cfg(), gemini_key="k1", gemini_key2="k2"))
    seen = []

    def post(url, headers, **kw):
        seen.append((url, headers["x-goog-api-key"]))
        return Resp(429) if headers["x-goog-api-key"] == "k1" else Resp(200, b"\0\0" * 10)
    monkeypatch.setattr(speech.requests, "post", post)
    wav, model = speech.synth("Hi.", VOICE, models=("m-one",))
    assert wav[:4] == b"RIFF" and model == "m-one"
    assert [k for _, k in seen] == ["k1", "k2"]  # the same model: the voice stays the same


def test_a_pinned_model_waits_for_its_own_quota(monkeypatch, rt):
    calls = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: calls.append(_model(kw)) or Resp(429))
    with pytest.raises(speech.QuotaExhausted):
        speech.synth("Hi.", VOICE, models=("m-one",))
    assert calls == ["m-one"]  # a daily limit is not retried


def test_whisper_spelling_is_not_a_reading_error():
    # what whisper did to a correct reading of film 1 (2026-11-06)
    chunk = "Seppala hauls 300,000 units of antitoxin over 261-mile snowdrifts in his fur hood."
    heard = [{"word": w} for w in "Sepula hauls 300 000 units of anti toxin over 261 mile snow drifts in his furhood".split()]
    assert speech.coverage([chunk], heard) == [1.0] and speech.extras([chunk], heard) == [0]


def test_a_repeated_passage_counts_as_added_words():
    chunk = "Togo leaps the gap. The ice breaks."
    heard = [{"word": w} for w in "Togo leaps the gap the ice breaks togo leaps the gap the ice breaks".split()]
    assert speech.extras([chunk], heard) == [7]


def test_heard_right_asks_a_second_ear(monkeypatch, rt):
    class R:
        status_code = 200

        def __init__(self, text):
            self.t = text

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": self.t}]}}]}
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: R("Snow fell on the town."))
    assert speech.heard_right(b"RIFF", "Snow fell on the town.")
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: R("Snow fell on the town. Snow fell on the town."))
    assert not speech.heard_right(b"RIFF", "Snow fell on the town.")
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: R("Snow."))
    assert not speech.heard_right(b"RIFF", "Snow fell on the town.")


def test_when_no_one_can_listen_the_chunk_waits_rather_than_being_read_again(monkeypatch, rt):
    """A deaf ear said "wrong" and every chunk was read again, spending the voice's daily allowance for nothing."""
    import pytest
    def down(url, **kw):
        raise speech.requests.ConnectionError("down")
    monkeypatch.setattr(speech.requests, "post", down)
    with pytest.raises(speech.QuotaExhausted):
        speech.heard_right(b"RIFF", "Snow fell.")


class _Said:
    def __init__(self, text, status=200):
        self.t, self.status_code = text, status

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self.t}]}}]}


LINE = "On 8 October 1990, Thatcher entered the pound into the ERM at DM 2.95 to £1. Rates rose to 15% in a day."


def test_a_reading_full_of_numbers_passes_when_it_is_right(monkeypatch, rt):
    """The first economics film: 119 digits in its script, and every chunk failed while the ear wrote numbers in words."""
    asked = []

    def post(url, **kw):
        asked.append(kw["json"]["contents"][0]["parts"][1]["text"])
        return _Said("On 8 October 1990, Thatcher entered the pound into the ERM at 2.95 Deutschmarks to £1. Rates rose to 15% in a day.")
    monkeypatch.setattr(speech.requests, "post", post)
    assert speech.heard_right(b"RIFF", LINE) and "in digits" in asked[0] and "in words" not in asked[0]


def test_the_ear_uses_the_next_google_key_when_one_is_out(monkeypatch, rt):
    from dataclasses import replace
    rt.set(cfg=replace(rt.cfg(), gemini_key="one", gemini_key2="two"), ledger=rt.ledger())
    keys = []

    def post(url, headers, **kw):
        keys.append(headers["x-goog-api-key"])
        return _Said("", 429) if headers["x-goog-api-key"] == "one" else _Said("Snow fell on the town.")
    monkeypatch.setattr(speech.requests, "post", post)
    assert speech.heard_right(b"RIFF", "Snow fell on the town.") and keys[:2] == ["one", "two"]


def test_extras_catch_words_the_script_never_had():
    heard = [{"word": w} for w in "the dog ran you are a narrator snow fell".split()]
    assert speech.extras(["The dog ran.", "Snow fell."], heard) == [0, 4]


def _tone(hz: float, seconds: float = 2.0) -> bytes:
    import math
    import struct
    rate = 24000
    pcm = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * hz * i / rate))) for i in range(int(rate * seconds)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate), w.writeframes(pcm)
    return buf.getvalue()


def test_the_voice_print_hears_pitch_and_pace():
    vp = speech.voice_print(_tone(120.0, 2.0), words=5)
    assert abs(vp["f0"] - 120) < 6 and abs(vp["wpm"] - 150) < 1



def test_a_busy_voice_model_is_waited_out_not_failed(monkeypatch, rt):
    """11 Nov 2026: "high demand" (503) failed the voice on every key at once; it is Google's spike, not quota, and
    another key reads from the same busy model. The chunk waits and asks again."""
    answers = [Resp(503), Resp(503), Resp(200, b"\0\0" * 10)]
    slept = []
    monkeypatch.setattr(speech.requests, "post", lambda url, **kw: answers.pop(0))
    monkeypatch.setattr(speech.time, "sleep", lambda s: slept.append(s))
    wav, model = speech.synth("Hi.", VOICE, models=["m-one"])
    assert wav[:4] == b"RIFF" and model == "m-one" and len(slept) == 2 and all(s >= 30 for s in slept)
