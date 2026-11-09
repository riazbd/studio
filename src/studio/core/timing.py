"""When each sentence of a script is spoken, from the voice's word timings: shared by the shot plan and the captions."""
import re
from difflib import SequenceMatcher

ROUND = re.compile(r"[^a-z0-9]")


def _tokens(text: str) -> list[str]:
    return [t for t in (ROUND.sub("", w.lower()) for w in text.replace("-", " ").split()) if t]


def _flat(script: dict) -> list[dict]:
    return [s for c in script["chapters"] for s in c["sentences"]]


def people(script: dict) -> list[str]:
    """The people the story is about, as the writer named them in its beats."""
    raw = str((script.get("beats") or {}).get("people", ""))
    return [p.strip(" .") for p in re.split(r"[;,\n]| and ", raw) if p.strip(" .")]  # "and Helmut Schlesinger." kept its full stop


def sentence_times(script: dict, words: list[dict], seconds: float) -> list[tuple[float, float]]:
    """When each sentence is spoken. Whisper hears 2023 as three words, so script and speech are aligned, and anything unmatched is interpolated."""
    sentences = _flat(script)
    first, tokens = [], []
    for s in sentences:
        first.append(len(tokens))
        tokens += _tokens(s["text"]) or ["x"]
    heard = [ROUND.sub("", w["word"].lower()) for w in words]
    anchors = []
    for a, b, n in SequenceMatcher(None, tokens, heard, autojunk=False).get_matching_blocks():
        anchors += [(a + k, words[b + k]["start"]) for k in range(n)]
    if not anchors:
        anchors = [(0, 0.0)]

    def at(i: int) -> float:
        before = [x for x in anchors if x[0] <= i]
        after = [x for x in anchors if x[0] >= i]
        lo = before[-1] if before else (0, 0.0)
        hi = after[0] if after else (len(tokens), seconds)
        return lo[1] if hi[0] == lo[0] else lo[1] + (hi[1] - lo[1]) * (i - lo[0]) / (hi[0] - lo[0])

    starts = [0.0] + [round(at(i), 2) for i in first[1:]]
    return list(zip(starts, starts[1:] + [seconds]))
