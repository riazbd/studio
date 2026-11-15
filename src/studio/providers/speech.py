"""The narrator: Gemini TTS (free tier) reads the narration in chunks, in the voice a channel asks for.
Runs where the pipeline runs; the Modal narrate step only joins, masters and times the chunks."""
import base64
import io
import re
import time
import wave
from difflib import SequenceMatcher

import requests

from studio.core.channel import Voice
from studio.core.errors import LLMError, QuotaExhausted
from studio.providers import keys, llm

MAX_WORDS = 220  # under two minutes of speech per request: flowing intonation, few requests, no drift
RATE = 24000
BUSY_WAIT = 45  # seconds, growing with each try, while the model is too busy to read (503)
TRIES = 3  # faults per model (a busy model, a broken answer) before the next model; a limit only moves to the next key
TTS = "tts"  # the voice's own allowance on each key, apart from text (providers.keys)
PER_KEY = 1  # requests out at once on one key: the free tier allows a few a minute
SHORT_WAIT = 90  # seconds a reading waits for a key back from a per-minute rest before giving up for now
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


INTERACTIONS = "https://generativelanguage.googleapis.com/v1beta/interactions"


def _body(text: str, voice: Voice, model: str) -> dict:
    """Gemini 3.8 TTS reads the text word for word and takes the delivery as one short style (AI Studio docs, Nov 2026).
    The long "Audio Profile / Director's Notes" prompts of earlier models are, in Google's words, the most common cause
    of the voice drifting into another one."""
    item = {"type": "text", "text": text}
    if voice.style:
        item["annotations"] = [{"type": "speech_metadata", "style": voice.style}]
    return {"model": model, "input": [{"type": "user_input", "content": [item]}], "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice.name}]}}


def _audio(answer: dict) -> bytes:
    parts = [c for s in answer.get("steps", []) if s.get("type") == "model_output" for c in s.get("content", []) if c.get("type") == "audio"]
    return base64.b64decode(parts[-1]["data"])


def spoken(text: str, say) -> str:
    """The text as the narrator is given it: each listed word, whole and as written, replaced by how it is said."""
    for word, said in say or ():
        text = re.sub(rf"(?<![\w-]){re.escape(word)}(?![\w-])", said, text)
    return text


def synth(text: str, voice: Voice, models=None) -> tuple[bytes, str]:
    """One chunk read aloud: (wav bytes, the model that read it). Every configured key is lent in turn (providers.keys):
    a key out of its day's or minute's allowance rests and the next is asked at once. QuotaExhausted, saying when a key
    returns, when every key is resting for every model."""
    pool, last, ready = keys.gemini(), None, []
    for model in models or voice.models:  # every key tries a model before the next model: the voice stays the same
        faults = 0
        while faults < TRIES:
            try:
                with pool.lease(TTS, model, per_key=PER_KEY, wait=SHORT_WAIT) as key:
                    got, why = _ask(text, voice, model, key, pool)
            except keys.Spent as e:
                ready.append(e.ready_at)
                break
            if got is not None:
                return got, model
            last = why[1]
            if why[0] == "next model":
                break
            if why[0] == "fault":
                faults += 1
                if faults < TRIES:
                    time.sleep(BUSY_WAIT * faults)  # "high demand": Google's spike passes; every key hits the same model
            if why[0] == "refused":
                raise LLMError(f"gemini tts {last}")
    if ready:
        when = min((r for r in ready if r), default=None)
        raise QuotaExhausted(f"gemini tts: every key is out of free quota for now ({last})", retry_at=when)
    raise LLMError(f"gemini tts failed: {last}")


def workers(model: str) -> int:
    """How many chunks may be read at once with this model: one per key free for the voice now (PER_KEY each)."""
    return max(1, keys.gemini().free(TTS, model) * PER_KEY)


def _ask(text: str, voice: Voice, model: str, key: str, pool) -> tuple[bytes | None, tuple[str, str]]:
    """One request on one key: (the wav, None) or (None, (what to do next, why))."""
    try:
        r = requests.post(INTERACTIONS, headers={"x-goog-api-key": key}, json=_body(text, voice, model), timeout=300)
    except requests.RequestException as e:
        return None, ("fault", str(e))
    if r.status_code == 200:
        try:
            return _wav(_audio(r.json())), ("", "")
        except (KeyError, IndexError, ValueError) as e:
            return None, ("fault", f"an empty answer: {e}")  # an empty or blocked answer; ask again
    why = f"{model} {r.status_code}: {r.text[:200]}"
    if r.status_code == 429:
        pool.limited(key, TTS, model, r.text)  # this key rests; the next is lent at once
        return None, ("next key", why)
    if r.status_code in (400, 401, 403) and "api key" in r.text.lower():
        pool.bad(key)
        return None, ("next key", why)
    if r.status_code >= 500:
        return None, ("fault", why)
    if r.status_code == 404:
        return None, ("next model", why)
    return None, ("refused", why)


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
    said = llm.generate(body, lambda text: text or None)
    if said:
        return said
    raise QuotaExhausted("no model could listen to the reading; trying later")


def heard_right(wav: bytes, text: str) -> bool:
    """A second ear for each chunk: is the chunk's text all there, with nothing added?"""
    words = [{"word": w} for w in transcribe(wav).split()]
    return coverage([text], words)[0] >= EAR_COVERAGE and extras([text], words)[0] <= EAR_EXTRA


def voice_print(wav: bytes, words: int) -> dict:
    """The median pitch of the voiced frames and the pace, to catch a take that drifted into another voice or speed.
    A plain autocorrelation pitch tracker: enough for a median over a minute of one narrator, with no extra packages."""
    import numpy as np
    with wave.open(io.BytesIO(wav)) as w:
        rate, n = w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    seconds = n / rate if rate else 0.0
    frame, hop = int(0.04 * rate), int(0.01 * rate)
    lo, hi = int(rate / 300), int(rate / 60)
    frames = [x[i:i + frame] for i in range(0, len(x) - frame, hop)]
    loud = [f for f in frames if f.std() > 0]
    if loud:
        floor = 0.3 * np.percentile([f.std() for f in loud], 90)
        loud = [f - f.mean() for f in loud if f.std() >= floor]
    pitches = []
    for f in loud:
        ac = np.correlate(f, f, mode="full")[frame - 1:]
        if ac[0] <= 0:
            continue
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] / ac[0] > 0.3:
            pitches.append(rate / lag)
    # the take's sound, for the voice's QA (voice.flawed): clipped samples, speech loudness, the longest dead pause inside
    level = np.array([f.std() for f in frames]) if frames else np.zeros(0)
    top = float(np.percentile(level, 90)) if len(level) else 0.0
    spoken = level[level >= 0.3 * top] if top > 0 else level[:0]
    quiet = np.flatnonzero(level >= 0.05 * top) if top > 0 else np.zeros(0, dtype=int)
    gap = 0
    if len(quiet) > 1:
        gap = int(np.max(np.diff(quiet))) - 1
    spoke = (int(quiet[-1]) - int(quiet[0])) * hop / rate + frame / rate if len(quiet) > 1 and rate else seconds  # the speech, not the silence around it
    return {"f0": float(np.median(pitches)) if pitches else 0.0, "wpm": words / spoke * 60 if spoke else 0.0,
            "clipped": float(np.mean(np.abs(x) >= 32700)) if len(x) else 0.0,
            "rms_db": round(float(20 * np.log10(np.sqrt(np.mean(spoken ** 2)) / 32768)), 1) if len(spoken) else -99.0,
            "pause": round(max(0, gap) * hop / rate, 2) if rate else 0.0}
