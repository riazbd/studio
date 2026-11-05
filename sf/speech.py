"""The channel narrator: Gemini TTS (free tier) reads the narration in chunks, directed like a fireside storyteller.
Runs where the producer runs; the Modal narrate step only joins, masters and times the chunks."""
import base64
import io
import re
import time
import wave
from difflib import SequenceMatcher

import requests

from sf import runtime
from sf.llm import LLMError, QuotaExhausted

# best first; a retired (404) or out-of-quota (429) model hands over to the next
MODELS = ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts")
VOICE = "Algieba"  # smooth, warm male; picked by ear in the 2026-11-05 voice test
DIRECTION = ("You are a veteran audiobook narrator telling a story by the fireside to a quiet room. Read the "
             "following in a warm, low, intimate voice, at a steady, unhurried audiobook pace. Natural and human: "
             "real breaths, small pauses where a storyteller would pause, a little weight on the important words, "
             "softer on the sad lines. Never announce, never sound like an advertisement. Read only the text below.")
MAX_WORDS = 170  # about a minute of speech per request: long enough for flowing intonation, short enough not to drift
RATE = 24000
TRIES = 3  # per model, with a minute's wait after a 429 (the free tier allows only a few requests per minute)
MIN_COVERAGE = 0.8  # share of a chunk's words whisper must hear back, or the chunk is read again


def _wav(pcm: bytes) -> bytes:
    if pcm[:4] == b"RIFF":
        return pcm
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def synth(text: str, voice: str = VOICE) -> bytes:
    """One chunk read aloud, as wav bytes. Raises QuotaExhausted when every model is out of free quota."""
    body = {"contents": [{"parts": [{"text": f"{DIRECTION}\n\n{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    quota, last = False, None
    for model in MODELS:
        for attempt in range(TRIES):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": runtime.cfg().gemini_key}, json=body, timeout=300)
            except requests.RequestException as e:
                last = e
                continue
            if r.status_code == 200:
                try:
                    data = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
                    return _wav(base64.b64decode(data))
                except (KeyError, IndexError, ValueError) as e:
                    last = e  # an empty or blocked answer; ask again
                    continue
            last = f"{model} {r.status_code}: {r.text[:200]}"
            if r.status_code == 429:
                quota = True
                if attempt < TRIES - 1:
                    time.sleep(65)
                continue
            if r.status_code == 404 or r.status_code >= 500:
                break
            raise LLMError(f"gemini tts {last}")
    if quota:
        raise QuotaExhausted(f"gemini tts out of free quota: {last}")
    raise LLMError(f"gemini tts failed: {last}")


def _norm(words) -> list[str]:
    return [t for t in (re.sub(r"[^a-z0-9]", "", w.lower()) for w in words) if t]


def coverage(chunks: list[str], heard: list[dict]) -> list[float]:
    """Per chunk, the share of its words found in whisper's transcript of the joined reading (in order)."""
    toks, owner = [], []
    for i, c in enumerate(chunks):
        t = _norm(c.split())
        toks += t
        owner += [i] * len(t)
    got = [0] * len(chunks)
    sm = SequenceMatcher(None, toks, _norm(w["word"] for w in heard), autojunk=False)
    for a, _, n in sm.get_matching_blocks():
        for k in range(a, a + n):
            got[owner[k]] += 1
    sizes = [max(1, owner.count(i)) for i in range(len(chunks))]
    return [round(g / s, 3) for g, s in zip(got, sizes)]
