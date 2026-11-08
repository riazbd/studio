"""Captions from the script itself, timed to the voice: exact words, unlike YouTube's automatic ones, at no cost but upload
quota. A sentence too long for two lines on a phone is split where it breaks naturally, with its time shared by length."""
from studio.core.timing import sentence_times

MAX_CHARS = 84  # two lines of 42, the usual caption limit


def _clock(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def pieces(text: str, limit: int = MAX_CHARS) -> list[str]:
    """Whole words in as few pieces as fit the limit, about equal in length, so no line is left with a stray word or two."""
    words = text.split()
    n = -(-len(text) // limit)
    while True:
        target, out, cur = len(text) / n, [], ""
        for w in words:
            if cur and len(out) < n - 1 and len(cur) + 1 + len(w) / 2 > target:
                out.append(cur)
                cur = ""
            cur = f"{cur} {w}".strip()
        out.append(cur)
        if all(len(x) <= limit for x in out):
            return out
        n += 1


def srt(script: dict, words: list[dict], seconds: float) -> str:
    sentences = [s["text"] for c in script["chapters"] for s in c["sentences"]]
    cues = []
    for text, (start, end) in zip(sentences, sentence_times(script, words, seconds)):
        parts = pieces(text)
        total = sum(len(p) for p in parts) or 1
        t = start
        for part in parts:
            span = (end - start) * len(part) / total
            cues.append((t, t + span, part))
            t += span
    return "\n".join(f"{n}\n{_clock(a)} --> {_clock(b)}\n{line}\n" for n, (a, b, line) in enumerate(cues, 1))
