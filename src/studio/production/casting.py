"""Voice casting by audition (15 Nov 2026; the owner: "select the strongest candidate based on actual audio quality, not
provider marketing descriptions"). Five passages are taken from a real script: one that explains, one that turns, one
thick with names and numbers, one that ends quietly, one that asks the viewer something. Each candidate voice reads each
passage; each take is measured (was every word read, at what pace) and listened to by a model (natural or robotic,
clear, right for this kind of passage). The ranking and every take are kept for the owner, whose ear decides: nothing
here changes a channel's voice by itself."""
import base64
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from studio.core import jsonio
from studio.core.channel import Voice
from studio.core.errors import QuotaExhausted
from studio.core.timing import _flat
from studio.providers import llm, speech

LONGEST = 400  # characters of a passage: about 25 seconds read
PACE = (125, 160)  # words a minute the owner found right (voice.PACE)
CAUSE = re.compile(r"\b(because|so|which meant|that meant|means)\b", re.I)
TURN = re.compile(r"^(but|yet|then|instead)\b", re.I)
WHAT = {"explain": "a calm explanation of cause and effect", "drama": "a turn in the story, told with restraint",
        "names": "a sentence thick with names, places and numbers that must be pronounced exactly",
        "restraint": "the quiet last lines of a film", "conversation": "a question put directly to the viewer"}

# Passages for auditioning voices across documentary genres (16 Nov 2026; the owner: "Use passages that include: a
# compelling documentary opening, serious economic explanations, dramatic historical narration, scientific terminology,
# proper names, dates, numbers and abbreviations, conversational and restrained emotional passages"). Test material
# for the ear only, never narration of a film.
GENRES = {
    "opening": "Every morning, forty thousand ships wake up somewhere at sea. Almost none of us will ever see them. "
               "And yet, the shirt you are wearing, the phone in your hand, and the coffee you drank today all crossed an ocean to reach you.",
    "economics": "When a central bank raises interest rates, borrowing becomes more expensive. Businesses delay new factories, "
                 "families postpone buying homes, and slowly, spending cools. That is the theory. In practice, the effect takes "
                 "a year or more to arrive, and no one can say exactly when.",
    "history": "On the night of the fourteenth of April, 1912, the sea was flat and the sky was clear. The lookouts saw the "
               "iceberg at twenty minutes to midnight. Thirty-seven seconds later, the ship that could not sink had begun to.",
    "science": "Inside every one of your cells, mitochondria turn glucose and oxygen into adenosine triphosphate, or ATP. "
               "A single cell may hold a thousand of them, and together they recycle roughly your own body weight in ATP every day.",
    "names": "In 1971, Richard Nixon closed the gold window. By 1985, the Plaza Accord in New York had pushed the dollar down "
             "by roughly 40%, and Paul Volcker's Federal Reserve, the IMF and the Bundesbank were all watching Tokyo.",
    "conversation": "So why does any of this matter to you? Because the next time prices rise at the supermarket, "
                    "the reason may have started on the other side of the world, years before you noticed.",
}
WHAT.update({"opening": "the first seconds of a documentary, drawing the viewer in", "economics": "a clear, serious explanation of economics",
             "history": "dramatic historical narration, told with restraint", "science": "a scientific explanation with exact terminology",
             "names": "a sentence thick with names, places, dates, numbers and abbreviations that must be pronounced exactly",
             "conversation": "a question put directly to the viewer, conversational"})

LISTEN = """You are casting the narrator of a documentary. Listen to this take of: "{text}"
It should sound like {what}. Return JSON {{"natural": 1-5 (5: a skilled human narrator, 1: plainly synthetic),
"clear": 1-5 (every word intelligible, names and numbers pronounced right), "fits": 1-5 (right for that kind of passage:
not flat, not overacted, not an advert), "robotic": true|false, "notes": "one short sentence on what you heard"}}"""


def passages(script: dict) -> dict[str, str]:
    """The five kinds of passage, each one or two whole sentences of the script."""
    ss = [s["text"] for s in _flat(script) if s.get("text")]
    last = [s["text"] for s in (script.get("chapters") or [{}])[-1].get("sentences") or [] if s.get("text")]

    def two(i: int) -> str:
        both = " ".join(ss[i:i + 2])
        return both if len(both) <= LONGEST else ss[i][:LONGEST]

    def first(test, default: int = 0) -> int:
        return next((i for i, t in enumerate(ss) if test(t)), default)

    def heavy(t: str) -> int:
        return len(re.findall(r"(?<!^)(?<![.?!] )\b[A-Z][a-z]+", t)) + len(re.findall(r"\d", t))
    out = {"explain": ss[first(lambda t: bool(CAUSE.search(t)), len(ss) // 2)][:LONGEST],
           "drama": two(first(lambda t: bool(TURN.match(t)), len(ss) // 2)),
           "names": max(ss, key=heavy)[:LONGEST],
           "restraint": " ".join(last[-2:])[-LONGEST:] if last else ss[-1][:LONGEST],
           "conversation": two(first(lambda t: t.rstrip().endswith("?"), 0))}
    return {k: v for k, v in out.items() if v}


def _listen(wav: bytes, text: str, what: str) -> dict:
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}},
                                    {"text": LISTEN.format(text=text.replace('"', "'"), what=what)}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    def read(text):
        got = json.loads(text)
        return got if isinstance(got, dict) and all(isinstance(got.get(k), int) for k in ("natural", "clear", "fits")) else None
    got = llm.generate(body, read)
    if got:
        return got
    raise QuotaExhausted("no model could listen to the audition; trying later")


def _take_score(t: dict) -> float:
    lo, hi = PACE
    off = 0 if lo <= t["wpm"] <= hi else 1
    return t["natural"] + t["clear"] + t["fits"] - 2 * bool(t["robotic"]) - (0 if t["read_right"] else 3) - off


def audition(voices: list[str], texts: dict[str, str], style: str, models: tuple, folder) -> list[dict]:
    """Every voice reads every passage with every model, as many takes at once as there are keys free for the voice.
    Each take is kept as it is made (<voice>_<passage>.wav, or <model>_<voice>_<passage>.wav with several models, and
    its measures in takes.json), so an audition cut short by quota resumes with only what is missing, and names no
    winner until every take is in: then the ranking, best first, goes to ranking.json."""
    folder.mkdir(parents=True, exist_ok=True)
    kept = jsonio.read(folder / "takes.json", {}) or {}
    name = (lambda m, v, k: f"{v}_{k}.wav") if len(models) == 1 else (lambda m, v, k: f"{m}_{v}_{k}.wav")  # noqa: E731
    jobs = [(m, v, k) for m in models for v in voices for k in texts
            if not (f"{m}|{v}|{k}" in kept and (folder / name(m, v, k)).exists())]
    lock, faults = threading.Lock(), []

    def take(m: str, v: str, k: str) -> None:
        text = texts[k]
        wav, _ = speech.synth(text, Voice(v, style, (m,)), models=(m,))
        (folder / name(m, v, k)).write_bytes(wav)
        heard = _listen(wav, text, WHAT.get(k, "documentary narration"))
        vp = speech.voice_print(wav, len(text.split()))
        got = {"read_right": bool(speech.heard_right(wav, text)), "wpm": round(vp.get("wpm") or 0), "f0": round(vp.get("f0") or 0),
               "natural": heard["natural"], "clear": heard["clear"], "fits": heard["fits"], "robotic": bool(heard.get("robotic")),
               "notes": str(heard.get("notes", ""))[:200]}
        with lock:
            kept[f"{m}|{v}|{k}"] = got
            jsonio.write(folder / "takes.json", kept)

    if jobs:
        with ThreadPoolExecutor(max_workers=max(1, min(len(jobs), max(speech.workers(m) for m in models)))) as pool:
            for job in as_completed([pool.submit(take, *j) for j in jobs]):
                try:
                    job.result()
                except Exception as e:  # noqa: BLE001 - the other takes are still made and kept
                    faults.append(e)
    if faults:
        spent = [e for e in faults if isinstance(e, QuotaExhausted)]
        missing = sum(1 for m in models for v in voices for k in texts if f"{m}|{v}|{k}" not in kept)
        if spent:
            raise QuotaExhausted(f"{missing} takes wait for the voice's allowance; run again to finish", retry_at=min((e.retry_at for e in spent if e.retry_at), default=None))
        raise faults[0]
    out = []
    for m in models:
        for v in voices:
            takes = {k: kept[f"{m}|{v}|{k}"] for k in texts}
            out.append({"voice": v, "model": m, "score": round(sum(_take_score(t) for t in takes.values()) / max(len(takes), 1), 2), "takes": takes})
    ranked = sorted(out, key=lambda r: -r["score"])
    jsonio.write(folder / "ranking.json", {"passages": texts, "ranking": ranked})
    return ranked
