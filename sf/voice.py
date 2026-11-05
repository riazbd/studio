"""The channel narrator's reading: sentence splitting, natural pauses and the broadcast finishing chain.
Pure helpers, used inside the Modal narrate container."""
import random
import re

VOICE = "bm_george"  # Kokoro-82M (Apache-2.0), a warm British storyteller; picked in the 2026-11-05 voice A/B
SPEED = 0.92
END_PAUSE = 0.3
# rumble cut, warmth, presence, de-ess, gentle compression, a touch of room; loudness is set later in the mix
CHAIN = ("highpass=f=70,equalizer=f=160:t=q:w=1:g=2.5,equalizer=f=3200:t=q:w=1.2:g=1.5,deesser=i=0.4,"
         "acompressor=threshold=-21dB:ratio=2.5:attack=8:release=120:makeup=2,aecho=0.85:0.35:28|47:0.10|0.06")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def pauses(sents: list[str], breaks: set[int] = frozenset(), seed: int = 7) -> list[float]:
    """Seconds of silence after each sentence: a breath after a full stop, longer after '...' or a question,
    longest at paragraph breaks; a little variation so the rhythm never ticks like a metronome."""
    rng = random.Random(seed)
    out = []
    for i, s in enumerate(sents):
        if i == len(sents) - 1:
            out.append(END_PAUSE)
            continue
        base = 0.62 if s.endswith(("...", "…", "?", "!")) else 0.45
        if len(s.split()) > 22:
            base += 0.08  # a long sentence earns a slightly longer breath
        if i in breaks:
            base = 0.9
        out.append(round(min(0.95, max(0.3, base + rng.uniform(-0.07, 0.07))), 3))
    return out


def groups(sents: list[str], breaks: set[int] = frozenset(), max_words: int = 45) -> list[tuple[str, int]]:
    """Sentences read together (so the voice carries the intonation across them), never across a chapter break.
    Returns (text, index of its last sentence)."""
    out, cur = [], []
    for i, s in enumerate(sents):
        if cur and len(" ".join(sents[j] for j in cur + [i]).split()) > max_words:
            out.append((" ".join(sents[j] for j in cur), cur[-1]))
            cur = []
        cur.append(i)
        if i in breaks:
            out.append((" ".join(sents[j] for j in cur), i))
            cur = []
    if cur:
        out.append((" ".join(sents[j] for j in cur), cur[-1]))
    return out


def chapter_breaks(chapter_texts: list[str]) -> list[int]:
    """Index of the last sentence of every chapter but the last, in the joined narration."""
    out, n = [], 0
    for t in chapter_texts[:-1]:
        n += len(sentences(t))
        out.append(n - 1)
    return out
