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

# best first; a retired (404) or out-of-quota (429) model hands over to the next. One video keeps the model its
# first chunk was read with, so the voice never changes mid-film (free tier: about 10 requests a day per model).
MODELS = ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-3.8-flash-lite-tts",
          "gemini-2.5-flash-preview-tts")
# Algieba was rejected as too deep and heavy (2026-11-06). Puck sits about 115 Hz against Algieba's 99 and won a
# blind listening test for human, pleasant storytelling.
VOICE = "Puck"
# Plain instructions in front of the text get read aloud by gemini-3.8; under a profile header they never are.
DIRECTION = ("A storyteller telling a true story to a friend across the table: a natural, clear speaking voice "
             "at its normal everyday pitch, light and easy, never deep, heavy or booming, never dramatic. "
             "A relaxed, unhurried pace, real breaths and small pauses where a person would pause, "
             "a little weight on the important words, softer on the sad lines. "
             "Never announcing, never like an advertisement or a movie trailer.")
MAX_WORDS = 220  # under two minutes of speech per request: flowing intonation, few requests, no drift
RATE = 24000
TRIES = 3  # per model, with a minute's wait after a per-minute 429 (the free tier allows a few requests a minute)
MIN_COVERAGE = 0.8  # share of a chunk's words whisper must hear back, or the chunk is read again
MAX_EXTRA = 8  # words heard that were never in the chunk (whisper slips, years heard as words), or read again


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


def synth(text: str, models=MODELS, voice: str = VOICE) -> tuple[bytes, str]:
    """One chunk read aloud: (wav bytes, the model that read it). QuotaExhausted when every model is out of quota."""
    body = {"contents": [{"parts": [{"text": f"# AUDIO PROFILE\n{DIRECTION}\n\n#### TRANSCRIPT\n{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    quota, last = False, None
    for model in models:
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
                    return _wav(base64.b64decode(data)), model
                except (KeyError, IndexError, ValueError) as e:
                    last = e  # an empty or blocked answer; ask again
                    continue
            last = f"{model} {r.status_code}: {r.text[:200]}"
            if r.status_code == 429:
                quota = True
                if "per day" in r.text.lower() or "perday" in r.text.lower():
                    break  # the daily limit: no use waiting a minute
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


def _align(chunks: list[str], heard: list[dict]):
    toks, owner = [], []
    for i, c in enumerate(chunks):
        t = _norm(c.split())
        toks += t
        owner += [i] * len(t)
    blocks = SequenceMatcher(None, toks, _norm(w["word"] for w in heard), autojunk=False).get_matching_blocks()
    return owner, blocks


def coverage(chunks: list[str], heard: list[dict]) -> list[float]:
    """Per chunk, the share of its words found in whisper's transcript of the joined reading (in order)."""
    owner, blocks = _align(chunks, heard)
    got = [0] * len(chunks)
    for a, _, n in blocks:
        for k in range(a, a + n):
            got[owner[k]] += 1
    sizes = [max(1, owner.count(i)) for i in range(len(chunks))]
    return [round(g / s, 3) for g, s in zip(got, sizes)]


def extras(chunks: list[str], heard: list[dict]) -> list[int]:
    """Per chunk, the words heard that are not in the script. Each counts against the chunk read next after it:
    a model that reads its instructions aloud does so before the chunk's text."""
    owner, blocks = _align(chunks, heard)
    out = [0] * len(chunks)
    pos = 0
    for a, b, n in blocks:
        if b > pos and owner:
            out[owner[min(a, len(owner) - 1)]] += b - pos
        pos = b + n
    return out
