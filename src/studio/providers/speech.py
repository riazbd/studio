"""The narrator: Gemini TTS (free tier) reads the narration in chunks, in the voice a channel asks for.
Runs where the pipeline runs; the Modal narrate step only joins, masters and times the chunks."""
import base64
import io
import re
import time
import wave
from difflib import SequenceMatcher

import requests

from studio.core import runtime
from studio.core.channel import Voice
from studio.core.errors import LLMError, QuotaExhausted
from studio.providers.llm import GEMINI_MODELS

MAX_WORDS = 220  # under two minutes of speech per request: flowing intonation, few requests, no drift
RATE = 24000
TRIES = 3  # per model, with a minute's wait after a per-minute 429 (the free tier allows a few requests a minute)
MIN_COVERAGE = 0.8  # share of a chunk's words whisper must hear back, or the chunk is read again
MAX_EXTRA = 8  # words heard that were never in the chunk (whisper slips, years heard as words), or read again
EAR_COVERAGE, EAR_EXTRA = 0.95, 4  # the second ear (Gemini) hears far better than whisper base.en; one more for a unit said beside its number (DM 2.95: 2.95 Deutschmarks)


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


def synth(text: str, voice: Voice, models=None) -> tuple[bytes, str]:
    """One chunk read aloud: (wav bytes, the model that read it). QuotaExhausted when every model is out of quota.
    Plain instructions in front of the text get read aloud; under a profile header they never are."""
    body = {"contents": [{"parts": [{"text": f"# AUDIO PROFILE\n{voice.direction}\n\n#### TRANSCRIPT\n{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice.name}}}}}
    quota, last = False, None
    c = runtime.cfg()
    keys = c.gemini_keys or [""]
    for model in models or voice.models:  # every key tries a model before the next model: the voice stays the same
        for key in keys:
            for attempt in range(TRIES):
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                      headers={"x-goog-api-key": key}, json=body, timeout=300)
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


def _ops(chunks: list[str], heard):
    toks, owner = [], []
    for i, c in enumerate(chunks):
        t = _norm(c.split())
        toks += t
        owner += [i] * len(t)
    h = _norm(w["word"] for w in heard)
    ops = [o for o in SequenceMatcher(None, toks, h, autojunk=False).get_opcodes()
           if o[0] != "equal" and "".join(toks[o[1]:o[2]]) != "".join(h[o[3]:o[4]])]  # "snow drifts" is "snowdrifts"
    return owner, ops


def coverage(chunks: list[str], heard: list[dict]) -> list[float]:
    """Per chunk, the share of its words heard in the transcript of the joined reading. A word heard as another word
    ("Seppala" as "sepula") counts as read: whisper spells names; only words with nothing in their place are missing."""
    owner, ops = _ops(chunks, heard)
    lost = [0] * len(chunks)
    for _, a1, a2, b1, b2 in ops:
        for k in range(a1 + max(0, b2 - b1), a2):
            lost[owner[k]] += 1
    sizes = [max(1, owner.count(i)) for i in range(len(chunks))]
    return [round(1 - n / s, 3) for n, s in zip(lost, sizes)]


def extras(chunks: list[str], heard: list[dict]) -> list[int]:
    """Per chunk, the words heard beyond the script's. Each counts against the chunk read next after it:
    a model that reads its instructions aloud does so before the chunk's text."""
    owner, ops = _ops(chunks, heard)
    out = [0] * len(chunks)
    for _, a1, a2, b1, b2 in ops:
        if owner and (b2 - b1) > (a2 - a1):
            out[owner[min(a1, len(owner) - 1)]] += (b2 - b1) - (a2 - a1)
    return out


EAR_PROMPT = ("Transcribe this narration word for word, exactly as spoken, including any repeated or extra words. "
              "Write numbers in digits as a news article would (1992, 2.95, 15%, $10 billion, £1), and "
              "abbreviations spoken as letters in capitals (ERM, GDP). Plain text only.")


def transcribe(wav: bytes) -> str:
    """What Gemini hears in a reading, numbers in digits as the script writes them. It wrote them in words until
    8 November 2026, and every chunk of the first economics film (119 digits) failed; the final check made the same
    mistake a day later. QuotaExhausted when no key and no model can listen: a deaf ear must never fail a reading."""
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}}, {"text": EAR_PROMPT}]}],
            "generationConfig": {"temperature": 0}}
    for model in GEMINI_MODELS:
        for key in runtime.cfg().gemini_keys or [""]:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=300)
                said = r.json()["candidates"][0]["content"]["parts"][0]["text"] if r.status_code == 200 else None
            except (requests.RequestException, KeyError, IndexError, ValueError):
                said = None
            if said:
                return said
    raise QuotaExhausted("no model could listen to the reading; trying later")


def heard_right(wav: bytes, text: str) -> bool:
    """A second ear for each chunk: is the chunk's text all there, with nothing added?"""
    words = [{"word": w} for w in transcribe(wav).split()]
    return coverage([text], words)[0] >= EAR_COVERAGE and extras([text], words)[0] <= EAR_EXTRA
