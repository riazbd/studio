"""What the screen shows while each sentence is spoken. The principle measured from the best channels: the picture proves what the voice says.
A model proposes; code refuses anything a cited fact does not back, and a refused or missing shot falls back to the sentence's own evidence."""
import re
from difflib import SequenceMatcher

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.core.numbers import backed, numbers, value
from studio.providers import llm

MODELS = ("gemini-3.5-flash-lite", "gemini-3.6-flash")  # on a real script Lite covered all 98 sentences in 7 seconds; 3.6 Flash covered 21 in 120
MAX_SHOT = 25.0  # the long data-map shots of the best channels stay interesting because labels keep arriving; past this the eye leaves
LIMIT = {"footage": 6.0, "stat": 5.0, "question": 4.5, "title": 4.5, "document": 10.0, "chart": 13.0, "map": 18.0, "photo": 8.0}  # seconds before the eye wants something new
CLIP_SECONDS = 5.5
KINDS = ("map", "chart", "document", "stat", "question", "photo", "footage", "title")
ROUND = re.compile(r"[^a-z0-9]")

PROMPT = """You are the editor of a documentary YouTube channel. The rule: the picture proves what the voice is saying, and something new arrives often.
Plan what is on screen for this narration. The sentences are numbered, and each lists its fact ids in brackets. Wherever a shot asks for "fact", give the id, like E12. Use these kinds, changing kind often and never the same kind more than twice in a row:

- map: {{"kind":"map","places":["the main place","other named places"],"route":["from place","to place"],"chip":"a few words"}}. For anything about where. route and chip are optional. Use real place names a map search can find.
- chart: {{"kind":"chart","title":"...","unit":"$B","bars":[{{"label":"2023","value":10.25,"fact":"E1"}}]}}. For comparing numbers. Every value must be in the cited fact.
- document: {{"kind":"document","fact":"E3","mark":"exact words copied from that fact"}}. Shows the source itself with those words highlighted. For a surprising claim.
- stat: {{"kind":"stat","number":"67%","label":"a few words","fact":"E3"}}. One number, big.
- photo: {{"kind":"photo","search":"words to find a real archive photograph or engraving","caption":"a few words"}}. For a real thing or moment in history, named plainly: what is in the picture, not an event's nickname.
- footage: {{"kind":"footage","search":"2 to 4 plain words"}}. Real stock video for general things: container ship at sea, factory assembly line, desert, port cranes. Never for a specific named event or person. Use this for sentences that explain.
- question: {{"kind":"question","text":"..."}}. Only for a question the narrator asks.

Every shot also has "broll": 2 or 3 searches of 2 to 4 plain words for stock video of what is being said, for when the shot runs long.
The first shot must be a map or a photo: never open on a card.
Each shot also has "from" and "to", the first and last sentence it covers. Most shots cover 2 to 4 sentences, because a picture stays while the narrator explains it. Cover every sentence once, in order, with no gaps. Aim for about a third maps, a quarter footage, and the rest split between charts, stats, documents and photos.
Return JSON: {{"shots":[...]}}

Facts:
{facts}

Sentences:
{lines}"""


def _tokens(text: str) -> list[str]:
    return [t for t in (ROUND.sub("", w.lower()) for w in text.replace("-", " ").split()) if t]


def _flat(script: dict) -> list[dict]:
    return [s for c in script["chapters"] for s in c["sentences"]]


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


def chapter_starts(script: dict, times: list[tuple[float, float]]) -> list[dict]:
    out, i = [], 0
    for c in script["chapters"]:
        out.append({"title": c["title"], "start": round(times[i][0]) if i < len(times) else 0})
        i += len(c["sentences"])
    return out


def _backed(shown, fact: dict | None) -> bool:
    if not fact:
        return False
    return all(backed(n, "", [value(x) for x in numbers(fact["quote"])]) for n in numbers(str(shown)))


def _fact_id(ref, pack: list[dict]):
    """Models sometimes quote the fact instead of naming it."""
    if any(e["id"] == ref for e in pack):
        return ref
    return next((e["id"] for e in pack if isinstance(ref, str) and ref and (ref == e["quote"] or ref in e["quote"])), ref)


def tidy(shot: dict, pack: list[dict]) -> dict:
    """Small slips are repaired before the check, so a good shot isn't lost to one."""
    s = dict(shot)
    if "fact" in s:
        s["fact"] = _fact_id(s["fact"], pack)
    if s.get("bars"):
        s["bars"] = [{**b, "fact": _fact_id(b.get("fact"), pack)} for b in s["bars"]]
    if s.get("kind") == "document":
        fact = next((e for e in pack if e["id"] == s.get("fact")), None)
        if fact and s.get("mark") not in fact["quote"]:
            s["mark"] = fact["quote"]
    return s


def problem(shot: dict, pack: list[dict]) -> str | None:
    """Why this shot may not be shown, or None if it may."""
    facts = {e["id"]: e for e in pack}
    kind = shot.get("kind")
    if kind not in KINDS:
        return f"unknown kind {kind}"
    if kind == "map" and not shot.get("places"):
        return "a map with no place"
    if kind == "chart":
        bars = shot.get("bars") or []
        if not bars:
            return "a chart with no bars"
        for b in bars:
            if not isinstance(b.get("value"), (int, float)) or not _backed(b["value"], facts.get(b.get("fact"))):
                return f"chart value {b.get('value')} is not in {b.get('fact')}"
    if kind == "stat" and not _backed(shot.get("number"), facts.get(shot.get("fact"))):
        return f"number {shot.get('number')} is not in {shot.get('fact')}"
    if kind == "document":
        fact = facts.get(shot.get("fact"))
        if not fact or not shot.get("mark") or shot["mark"] not in fact["quote"]:
            return f"marked words are not in {shot.get('fact')}"
    if kind == "photo" and not shot.get("search"):
        return "a photo with nothing to search for"
    if kind == "footage" and not shot.get("search"):
        return "footage with nothing to search for"
    if kind in ("question", "title") and not shot.get("text"):
        return "a card with no words"
    return None


def _fallback(sentence: dict, pack: list[dict], title: str) -> dict | None:
    """A sentence with evidence shows that evidence, and a real question is asked on screen. Anything else returns None: it keeps the picture already showing."""
    facts = {e["id"]: e for e in pack}
    fact = next((facts[s] for s in sentence.get("sources", []) if s in facts), None)
    if fact:
        return {"kind": "document", "fact": fact["id"], "mark": fact["quote"]}
    if sentence["text"].rstrip().endswith("?"):
        return {"kind": "question", "text": sentence["text"]}
    return None


def build(reply: dict, script: dict, pack: list[dict], times: list[tuple[float, float]]) -> list[dict]:
    sentences = _flat(script)
    planned = {}
    for raw in reply.get("shots", []):
        s = tidy(raw, pack)
        a, b = s.get("from"), s.get("to")
        if isinstance(a, int) and isinstance(b, int) and 0 <= a <= b < len(sentences) and not problem(s, pack):
            if not any(i in planned for i in range(a, b + 1)):
                for i in range(a, b + 1):
                    planned[i] = (a, b, s)
    out, i = [], 0
    while i < len(sentences):
        if i in planned:
            a, b, s = planned[i]
            data = {k: v for k, v in s.items() if k not in ("from", "to")}
        else:
            data = _fallback(sentences[i], pack, script.get("title", ""))
            if data is None:
                if out and times[i][1] - out[-1]["start"] <= MAX_SHOT:
                    out[-1]["end"] = times[i][1]  # the narrator is explaining what is on screen
                    i += 1
                    continue
                data = {k: v for k, v in out[-1].items() if k not in ("start", "end", "words")} if out else {"kind": "title", "text": script.get("title", "")}
            a, b = i, i
        # a shot longer than the eye holds is split on a sentence boundary
        start = a
        while start <= b:
            end = start
            while end < b and times[end + 1][1] - times[start][0] <= MAX_SHOT:
                end += 1
            out.append({**data, "start": times[start][0], "end": times[end][1], "words": []})
            start = end + 1
        i = b + 1
    return out


def pace(planned: list[dict]) -> list[dict]:
    """The measured top channels cut every 3 to 5 seconds. A shot past its limit gives the rest of its time to stock clips of what is being said; with nothing to cut to, it stays whole."""
    out = []
    for s in planned:
        limit = LIMIT[s["kind"]]
        terms = [s["search"]] if s["kind"] == "footage" else s.get("broll") or []
        if s["end"] - s["start"] <= limit + 1 or not terms:
            out.append(s)
            continue
        head = dict(s)
        t = s["start"]
        if s["kind"] != "footage":
            head["end"] = t = s["start"] + limit
            out.append(head)
        rest = s["end"] - t
        pieces = max(1, round(rest / CLIP_SECONDS))
        for n in range(pieces):
            a, b = t + rest * n / pieces, t + rest * (n + 1) / pieces
            out.append({"kind": "footage", "search": terms[n % len(terms)], "start": round(a, 2), "end": round(b, 2) if n < pieces - 1 else s["end"], "words": []})
    return out


def run(store, p) -> dict:
    wd = store.workdir(p)
    script = jsonio.read(wd / "script.json", None)
    pack = jsonio.read(wd / "evidence.json", None)
    voice = jsonio.read(wd / "audio" / "words.json", None)
    if not script or not pack or not voice:
        raise CheckFailed("the script, evidence or word timing is missing")
    times = sentence_times(script, voice["words"], voice["seconds"])
    lines = "\n".join(f'{i}: {s["text"]} [{",".join(s.get("sources", []))}]' for i, s in enumerate(_flat(script)))
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    reply = llm.keyed(llm.complete(PROMPT.format(facts=facts, lines=lines), json_schema={}, temperature=0.4, models=MODELS), "shots")
    planned = pace(build(reply, script, pack, times))
    jsonio.write(wd / "shots.json", {"seconds": voice["seconds"], "chapters": chapter_starts(script, times), "shots": planned})
    kinds = {}
    for s in planned:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    return {"shots": len(planned), "kinds": kinds}
