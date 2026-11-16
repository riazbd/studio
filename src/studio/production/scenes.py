"""What the screen shows (visuals v3, 10 Nov 2026). The measured top channels change the picture every 4-5 s and put
numbers, dates and names on screen as the narrator says them. Eight pilots of searched pictures went wrong in eight new
ways, so the picture is now drawn from the film's own facts (kinds.py), except people, who are their editors' choice.

A model proposes beats: a scene plus overlays pinned to the words they name. Code checks every scene against the facts,
times every beat, overlay and timed part from the voice's own word timings, and applies the rules the pilots taught."""
import hashlib
import math
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError
from studio.core.timing import ROUND, _flat, _tokens
from studio.production import assets, direction, icons, kinds, look, pictures, variety
from studio.production.shots import _backed, _fact_id, chapter_starts
from studio.core.timing import people as timing_people
from studio.core.timing import sentence_times
from studio.providers import llm

MODELS = ("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite")  # 3.6 first: 3.8 is often 503 and writes less
TRIES = 1  # each minute asked once, and code builds the plan to the rules: re-asks cost quota and never converged (11 Nov 2026)
OVERLAYS = ("label", "chart", "counter", "headline")
MIN_STATE, LONG_STATE, MAX_GAP = 2.5, 5.0, 4.0  # the pilots changed 7.7 and 10.5 times a minute; the measured channels 13-15
PICTURED = ("picture", "archive", "drawing", "footage", "photo")  # photographs and clips: never given spoken labels
PHOTOS = ("portrait",)  # a long portrait is cut in two for a second photograph of the person; the film's own photograph
# has no second one, and its halves were jump cuts to itself (15 Nov 2026): variety cuts it with another of the film's photographs
MAX_LABEL = 40
HEADLINE_EVERY = 15.0  # seconds between two headlines at least: the fourth pilot showed six in a minute, a wall of reading
LEAD = 0.3  # an overlay with no word to land on arrives this long after its picture
SCALE = re.compile(r"^(billion|million|trillion|percent|per)$", re.I)
MONTH = re.compile(r"^(January|February|March|April|May|June|July|August|September|October|November|December)$")
YEAR = re.compile(r"(1[5-9]|20)\d\d")
UNIT = re.compile(r"^(days?|weeks?|months?|years?|hours?|minutes?|times|people|banks|countries|companies)$", re.I)

PROMPT = """You are the film editor of {channel}, a documentary YouTube channel drawn in one illustrated style. What is on
screen shows what the voice says. The people the narration names appear as their faces, and the film's own photographs
show the real thing, each once. Everything else the viewer should see, the ordinary people, places, objects and moments
the story is about, is a drawing: the drawings are most of the film. A number, a place on a map, a date, two sides
compared or the source's own words is a chart, map, timeline or document. Never decorate: every scene shows something
the narrator is saying.
Think in scenes, not sentences. A scene lasts as long as it has something to show: one photograph may carry two or
three sentences while the narrator explains what is in it, and a chart holds while it is drawn. Cut when the story
moves to something new to see, never to fill time; a few strong scenes beat many cards. Every number, date and name
on screen appears as the narrator says it.

Plan "beats" for the narration below. A beat starts at a word of a sentence and lasts until the next beat. Never the
same kind twice in a row. Each beat has:
- "sentence": the sentence number; "from": the first 2 to 4 words of the beat, copied exactly from that sentence.
- "scene", one of:
  {{"kind":"portrait","entity":"full name of a person the narration names"}}
  {{"kind":"map","places":["places the story is about"],"route":["from","to"]}}  (only where geography matters: a route, a border, a place the viewer may not know; never the country the whole story is about; each place once; route optional)
{picture_line}  {{"kind":"drawing","shows":"one concrete scene in plain words: who or what, doing what, where","move":"push|pull|left|right|rise"}}  (the film's main picture: the people, places, objects and moments the narration describes, from the film's own subject, ordinary people in everyday life included; one moment a viewer could see, never text, a chart, a logo or a symbol; a real person the narration names is a portrait, never a drawing; under 160 characters)
  {{"kind":"counter","number":"$24 billion","label":"what it counts","fact":"E2","on":"the exact words saying the number"}}
  {{"kind":"bars","title":"the finding, e.g. Rates jumped in a day","unit":"%","bars":[{{"label":"Morning","value":10,"fact":"E1","on":"exact words saying it"}}]}}  (2 to 5 bars)
  {{"kind":"ranking","title":"...","unit":"...","items":[{{"label":"...","value":0,"fact":"E1","on":"exact words naming it"}}]}}  (3 to 6 items, biggest first)
  {{"kind":"line","title":"...","unit":"...","points":[{{"label":"1990","value":0,"fact":"E1"}}],"mark":2}}  (3 to 12 points over time; mark = the turning point's index)
  {{"kind":"versus","title":"Who won, who lost","left":{{"name":"...","number":"...","fact":"E2","note":"...","on":"exact words naming it"}},"right":{{...}}}}  (two sides, each with its own number from a fact; without two numbers, do not compare)
  {{"kind":"timeline","events":[{{"date":"October 1990","text":"Britain joins the ERM","on":"exact words naming it"}}]}}  (2 to 6 dated events)
  {{"kind":"flow","source":{{"name":"Bank of England","icon":"building-bank"}},"target":{{"name":"Traders","icon":"users"}},"amount":"$24 billion","fact":"E2","label":"reserves sold","on":"the exact words saying the amount"}}  (only for money or goods moving, with its amount)
  "on": copy the words exactly from the narration; each part then arrives as it is said, in this sentence or the next three.
  {{"kind":"document","fact":"E3","mark":"words copied exactly from that fact"}}  (the source itself, for a claim a viewer might doubt; each fact at most once in the film)
  {{"kind":"title","text":"a short question or statement"}}  (only to open a chapter)
  Icons: {icons}
  Every number must be in its fact, exactly. Lengths: titles under 60 characters, names under 30, notes and labels under
  40 (bar and point labels under 20), dates under 24, event texts under 50, title scenes under 90. Longer text is dropped, not cut.
- "overlays": 0 to 2 labels laid over the scene: {{"type":"label","text":"a date, name or amount, under 40 characters","on":"the exact words it names","style":"date|name|money"}}
Also give "place": the story's main city or country.
Return JSON: {{"place":"...","beats":[{{"sentence":0,"from":"...","scene":{{...}},"overlays":[...]}}]}}

{direction}
Facts:
{facts}
{picture_list}
Sentences (number: text [fact ids]):
{lines}"""


def _token_times(script: dict, words: list[dict], seconds: float) -> tuple[list[list[str]], list[list[float]]]:
    """Every script word's start time, aligned to what the voice was heard to say; unmatched words are interpolated."""
    per = [_tokens(s["text"]) or ["x"] for s in _flat(script)]
    flat = [t for p in per for t in p]
    heard = [ROUND.sub("", w["word"].lower()) for w in words]
    anchors = []
    for a, b, n in SequenceMatcher(None, flat, heard, autojunk=False).get_matching_blocks():
        anchors += [(a + k, words[b + k]["start"]) for k in range(n)]
    anchors = anchors or [(0, 0.0)]

    def at(i: int) -> float:
        lo = max((x for x in anchors if x[0] <= i), default=(0, 0.0))
        hi = min((x for x in anchors if x[0] >= i), default=(len(flat), seconds))
        return lo[1] if hi[0] == lo[0] else lo[1] + (hi[1] - lo[1]) * (i - lo[0]) / (hi[0] - lo[0])
    times, k = [], 0
    for p in per:
        times.append([round(at(k + j), 3) for j in range(len(p))])
        k += len(p)
    times[0][0] = 0.0
    return per, times


def _find(phrase: str, tokens: list[str]) -> int | None:
    want = _tokens(str(phrase or ""))
    if not want:
        return None
    for i in range(len(tokens) - len(want) + 1):
        if tokens[i:i + len(want)] == want:
            return i
    for i, t in enumerate(tokens):
        if t == want[0]:
            return i
    return None


def _when(phrase, si: int, per: list[list[str]], times: list[list[float]], default: float) -> float:
    """When the words a timed part names are said: in its own sentence or one of the next three; else default."""
    want = _tokens(str(phrase or ""))
    for i in range(si, min(si + 4, len(per))):
        for j in range(len(per[i]) - len(want) + 1 if want else 0):
            if per[i][j:j + len(want)] == want:  # the whole phrase: a first-word match found an earlier "Soros"
                return times[i][j]
    return default


def _in_words(text: str, pack: list[dict], sentence: str) -> bool:
    """A number on screen must be said in the sentence or held by a fact."""
    held = sentence + " " + " ".join(e["quote"] for e in pack)
    return _backed(text, {"quote": held})


def _overlay(raw, pack: list[dict], sentence: str) -> dict | None:
    facts = {e["id"]: e for e in pack}
    if not isinstance(raw, dict) or raw.get("type") not in OVERLAYS:
        return None
    kind = raw["type"]
    if kind == "label":
        text = " ".join(str(raw.get("text", "")).split())
        if not text or len(text) > MAX_LABEL or not _in_words(text, pack, sentence):
            return None
        return {"type": "label", "text": text, "style": raw.get("style") if raw.get("style") in ("date", "name", "money") else "name", "on": raw.get("on")}
    if kind == "chart":
        bars = raw.get("bars") or []
        if not 1 <= len(bars) <= 5:
            return None
        for b in bars:
            fact = facts.get(_fact_id(b.get("fact"), pack))
            if not isinstance(b.get("value"), (int, float)) or not _backed(b["value"], fact):
                return None
        labels = [kinds._short(b.get("label"), kinds.LABEL) for b in bars]
        if not all(labels):  # never cut text: a cut label can change its meaning
            return None
        return {"type": "chart", "title": kinds._short(raw.get("title"), kinds.TITLE), "unit": kinds._short(raw.get("unit"), kinds.UNIT), "on": raw.get("on"),
                "bars": [{"label": label, "value": b["value"]} for label, b in zip(labels, bars)]}
    if kind == "counter":
        fact = facts.get(_fact_id(raw.get("fact"), pack))
        number = str(raw.get("number", ""))
        if not re.search(r"\d", number) or not _backed(number, fact):  # "Billions" showed as 0 in the second pilot
            return None
        value, unit = kinds.number(number)
        return {"type": "counter", "number": number, "value": value, "unit": unit, "label": kinds._short(raw.get("label"), kinds.NOTE), "on": raw.get("on")}
    fact = facts.get(_fact_id(raw.get("fact"), pack))
    mark = str(raw.get("mark", ""))
    if not fact or not mark or mark not in fact["quote"]:
        return None
    return {"type": "headline", "source": fact.get("source", ""), "title": kinds.quote_window(fact["quote"], mark), "mark": mark, "on": raw.get("on")}


def _faces(states: list[dict], people: list[str], per: list[list[str]], times: list[list[float]], place: str) -> list[dict]:
    """When the story names one of its people, the picture is that person. The fourth and sixth pilots named John Major
    over buildings and maps: the plan had no beat starting on his sentence. A scene the name falls in is cut on the
    name, never replaced whole when it has its own things to show: the lab pilot of 10 Nov 2026 lost its "Intervention
    Battle" to Soros's photo. Where no cut fits, the face waits for the next time the name is said."""
    for person in people:
        last = _tokens(person.split()[-1])
        said = [times[i][j] for i, toks in enumerate(per) for j, t in enumerate(toks) if last and t == last[0]]
        for at in said:
            s = next((x for x in states if x["start"] <= at < x["end"]), None)
            if s and s.get("kind") == "portrait" and s.get("entity") == person:
                break
            if any(x.get("kind") == "portrait" and x.get("entity") == person and x["end"] <= at for x in states):
                break  # already shown
            if s and _face_on(states, s, at, person, place):
                break
        else:
            _face_forced(states, said, person, place)
    return states


def _face_forced(states: list[dict], said: list[float], person: str, place: str) -> None:
    """Where no cut fitted, the face anyway, on the first time the name is said: the scene there keeps its time up to
    the name (all of it, when the name comes in its first MIN_STATE). Code shows everyone the story names; the planner
    is never asked again for it (the owner, 11 Nov 2026)."""
    for at in said:
        s = next((x for x in states if x["start"] <= at < x["end"]), None)
        if s is None or s.get("kind") == "portrait":
            continue
        k = states.index(s)
        nxt = states[k + 1] if k + 1 < len(states) else None
        cut = at if at - s["start"] >= MIN_STATE else s["start"]  # never more than MIN_STATE before the name
        end = s["end"]
        if end - cut < MIN_STATE:  # named near the scene's end: the face runs on into the next scene's first seconds
            if not nxt or nxt.get("kind") == "portrait" or nxt["end"] - (cut + MIN_STATE) < MIN_STATE:
                continue
            end = round(cut + MIN_STATE, 3)
            states[k + 1] = {**nxt, "start": end, "dissolve": False}
        face = {"kind": "portrait", "entity": person, "place": place, "pan": s.get("pan", 1), "words": [], "start": cut, "end": end,
                "dissolve": s.get("dissolve", False) if cut == s["start"] else False, "overlays": [o for o in s.get("overlays") or [] if o["at"] >= cut]}
        before = {**s, "end": cut, "overlays": [o for o in s.get("overlays") or [] if o["at"] < cut]}
        states[k:k + 1] = ([variety.inside(before)] if cut > s["start"] else []) + [face]
        return


def _face_on(states: list[dict], s: dict, at: float, person: str, place: str) -> bool:
    """The person's face from the moment they are named: the scene before keeps its time up to the name."""
    drawn = s.get("kind") in kinds.DRAWN
    whole = at - s["start"] < MIN_STATE
    times = [p.get("at") for p in variety.parts(s)]
    first = min(times) if times and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in times) else None
    if drawn and whole and first is not None and first - s["start"] >= MIN_STATE and s["end"] - first >= MIN_STATE:
        # named as the drawing begins, its first element said later: the face until then, the drawing on its own words
        # (the server pilot of 10 Nov 2026 never showed Norman Lamont, named as a counter began)
        k = states.index(s)
        face = {"kind": "portrait", "entity": person, "place": place, "pan": s.get("pan", 1), "words": [], "start": s["start"], "end": first,
                "dissolve": s.get("dissolve", False), "overlays": [o for o in s["overlays"] if o["at"] < first]}
        states[k:k + 1] = [face, {**s, "start": first, "dissolve": False, "overlays": [o for o in s["overlays"] if o["at"] >= first]}]
        return True
    if s["end"] - at < MIN_STATE or (whole and (drawn or s.get("kind") == "portrait")):
        return False  # named at the very end, or at the start of a scene that has its own things to show
    if drawn and any(not isinstance(p.get("at"), (int, float)) or p["at"] >= at for p in variety.parts(s)):
        return False  # its chart or sides are still to arrive
    face = {"kind": "portrait", "entity": person, "place": place, "pan": s.get("pan", 1), "words": [],
            "start": s["start"] if whole else at, "end": s["end"], "dissolve": s.get("dissolve", False) if whole else False,
            "overlays": [o for o in s["overlays"] if whole or o["at"] >= at]}
    k = states.index(s)
    if whole:
        states[k] = face
    else:
        states[k:k + 1] = [{**s, "end": at, "overlays": [o for o in s["overlays"] if o["at"] < at]}, face]
    return True


EARLY = 1.0  # seconds a face may come before its name is said: the beat may start on the words just before it


def _named_at(person: str, per: list[list[str]], times: list[list[float]]) -> float | None:
    """When the narration first says the person's last name."""
    last = _tokens(person.split()[-1])
    return next((times[i][j] for i, toks in enumerate(per) for j, t in enumerate(toks) if last and t == last[0]), None)


def _too_early(person: str, start: float, sentence: list[str], per: list[list[str]], times: list[list[float]]) -> bool:
    """A face planned before its person is named: neither said already (within EARLY) nor in the beat's own sentence."""
    named = _named_at(person, per, times)
    last = _tokens(person.split()[-1])[:1]
    return named is None or (start < named - EARLY and not (last and last[0] in sentence))


def unshown(states: list[dict], script: dict, words: list[dict], seconds: float) -> list[str]:
    """The story's people the narration names whose face (or name card) the plan never shows, as rules for the re-ask:
    the fifteenth pilot named Norman Lamont at the start of a three-second flow, where no face fitted (11 Nov 2026)."""
    per, times = _token_times(script, words, seconds)
    shown = {str(s.get("entity") or s.get("card")) for s in states if s.get("kind") in ("portrait", "paper")}
    out = []
    for person in timing_people(script):
        at = _named_at(person, per, times)
        if at is not None and at < seconds and person not in shown:
            out.append(f"{person} is named at {at:.1f}s but never shown: start a portrait beat on the words that name them")
    return out


def faces_after(states: list[dict], script: dict, words: list[dict], seconds: float, place: str) -> list[dict]:
    """Faces placed again once the words judge has dropped what it must: the scene before a dropped one carries on, and
    the twelfth pilot carried a title over John Major's name and a flow over Norman Lamont's (10 Nov 2026)."""
    per, times = _token_times(script, words, seconds)
    people = timing_people(script)
    return _no_wrong_names(_faces([dict(x) for x in states], people, per, times, place), people)


def _no_wrong_names(states: list[dict], people: list[str]) -> list[dict]:
    """A person's name never sits on someone else's face."""
    for s in states:
        if s.get("kind") != "portrait":
            continue
        others = [p.split()[-1].lower() for p in people if p != s.get("entity")]
        s["overlays"] = [o for o in s["overlays"] if not (o["type"] == "label" and any(n in str(o.get("text", "")).lower() for n in others))]
    return states


def _no_blanks(states: list[dict]) -> list[dict]:
    """A plain page with nothing on it gives its time to the shot before: the sixth pilot ended on four blank seconds."""
    out = []
    for s in states:
        if s.get("kind") == "paper" and not s.get("card") and not s.get("overlays") and out:
            out[-1]["end"] = s["end"]
            continue
        out.append(s)
    return out


def _maps_once(states: list[dict]) -> list[dict]:
    """A map flies in once and may be come back to once, already landed; the fifth pilot flew into London three times.
    A third visit keeps its numbers and headlines on a plain page."""
    shown = {}
    for s in states:
        if s.get("kind") != "map":
            continue
        key = map_key(s)
        shown[key] = shown.get(key, 0) + 1
        if shown[key] == 2:
            s["again"] = True
        elif shown[key] > 2:
            for k in ("places", "route"):
                s.pop(k, None)
            s["kind"] = "paper"
    return states


def map_key(s: dict) -> tuple:
    return tuple(sorted(str(p).split(",")[0].strip().lower() for p in s.get("places") or []))


def _a_person(base: dict, script: dict, said: str) -> bool:
    """A portrait is of someone the writer named among the story's people (the review saw "Bank of England" fetch a
    building); with no people listed, of a name the narration says. A last name alone becomes the listed full name."""
    who, people = base["entity"], timing_people(script)
    if not people:
        return who.lower() in said.lower()
    match = next((p for p in people if p.lower() == who.lower() or p.split()[-1].lower() == who.split()[-1].lower()), None)
    if match:
        base["entity"] = match
    return match is not None


def _few_headlines(states: list[dict]) -> list[dict]:
    """One headline at a time and never beside a chart, at most one every HEADLINE_EVERY seconds. A document is v3's
    headline: one come too soon gives its time to the scene before."""
    last = -HEADLINE_EVERY
    out = []
    for s in states:
        if s.get("kind") == "document":
            if s["start"] - last < HEADLINE_EVERY and out:
                out[-1]["end"] = s["end"]
                continue
            last = s["start"]
        out.append(s)
    states = out
    for s in states:
        keep = []
        for o in sorted(s["overlays"], key=lambda o: o["at"]):
            if o["type"] == "headline":
                if o["at"] - last < HEADLINE_EVERY or any(x["type"] == "chart" for x in s["overlays"]):
                    continue
                last = o["at"]
            keep.append(o)
        s["overlays"] = keep
    return states


def _named(state: dict, o: dict) -> bool:
    """A label repeating the name a portrait or name card already shows: the first pilot wrote Soros twice."""
    name = str(state.get("entity") if state.get("kind") == "portrait" else state.get("card") or "").lower()
    text = str(o.get("text", "")).lower()
    return o.get("type") == "label" and bool(name) and bool(text) and (text in name or name in text)


def _spoken(script: dict, per: list[list[str]], times: list[list[float]]) -> list[tuple[float, str, str]]:
    """(time, text, style) of each name and number the narrator says: what a long hold can show as it is said."""
    out = []
    for si, s in enumerate(_flat(script)):
        raw = s["text"].split()
        if len(raw) != len(per[si]):
            continue
        clean = [w.strip(".,;:!?\"'()") for w in raw]
        used = set()
        for j, word in enumerate(clean):
            if j in used or not re.search(r"\d", word):
                continue
            nxt = clean[j + 1] if j + 1 < len(clean) else ""
            if re.fullmatch(r"[0-3]?\d", word) and MONTH.match(nxt):  # "16 September 1992", never a bare "16"
                k = j + 2 if j + 2 < len(clean) and YEAR.fullmatch(clean[j + 2]) else j + 1
                used.update(range(j, k + 1))
                out.append((times[si][j], " ".join(clean[j:k + 1]), "date"))
            elif j and MONTH.match(clean[j - 1]) and re.fullmatch(r"[0-3]?\d", word):  # "September 16"
                out.append((times[si][j - 1], f"{clean[j - 1]} {word}", "date"))
            elif YEAR.fullmatch(word):
                out.append((times[si][j], word, "date"))
            elif SCALE.match(nxt) or re.search(r"[$£€%]", word):
                text = word + (" " + nxt if SCALE.match(nxt) else "")
                used.add(j + 1)
                out.append((times[si][j], text, "money" if re.search(r"[$£€]|billion|million", text) else "name"))
            elif UNIT.match(nxt):
                out.append((times[si][j], f"{word} {nxt}", "name"))
            # a bare number says nothing about what it counts: the tenth pilot showed "16"
    return out


def _fill(states: list[dict], spoken: list[tuple[float, str, str]]) -> list[dict]:
    """A photograph held longer than the eye wants is cut in two, and the second half gets another photograph of the same
    subject. A map or a card, which move or have nothing else to show, gets the numbers said during it instead."""
    out = []
    queue = list(states)
    while queue:
        s = queue.pop(0)
        if s["end"] - s["start"] <= LONG_STATE:
            out.append(s)
            continue
        if s.get("kind") in PHOTOS:
            cut = round((s["start"] + s["end"]) / 2, 3)
            first = {**s, "end": cut, "overlays": [o for o in s["overlays"] if o["at"] < cut]}
            second = {**s, "start": cut, "dissolve": False, "pan": -s.get("pan", 1), "overlays": [o for o in s["overlays"] if o["at"] >= cut]}
            queue[:0] = [first, second]
            continue
        if s.get("kind") in PICTURED:  # a label on a photograph says the photograph is of it: "2025" on a 1960s trading floor
            out.append(s)
            continue
        marks = lambda: [s["start"]] + sorted(o["at"] for o in s["overlays"]) + [s["end"]]
        while True:
            m = marks()
            gaps = [(b - a, a, b) for a, b in zip(m, m[1:])]
            size, a, b = max(gaps)
            if size <= MAX_GAP:
                out.append(s)
                break
            shown = {o.get("text") for o in s["overlays"]} | set(str(s.get("entity") or s.get("card") or "").split())
            cand = [x for x in spoken if a + 0.8 < x[0] < b - 0.8 and x[1] not in shown]
            if cand:
                t, text, style = min(cand, key=lambda x: abs(x[0] - (a + b) / 2))
                s["overlays"].append({"type": "label", "text": text, "style": style, "at": t, "place": "bl"})
                continue
            out.append(s)
            break
    return out


def _may_return(picture, start: float, used: dict) -> bool:
    """A photograph planned again comes back when it was last on screen AWAY before and has not been shown SHOWN_MOST
    times: each minute is planned on its own, and a film has only so many photographs."""
    if not picture or picture not in used:
        return True
    return len(used[picture]) < SHOWN_MOST and all(abs(start - x["start"]) >= AWAY for x in used[picture])


def _true_labels(states: list[dict]) -> list[dict]:
    """A label on a photograph or clip says the picture is of it: one whose words the caption does not hold comes off,
    however it got there (a portrait too short to stand left "Abraham Lincoln" on the Treasury building, 16 Nov 2026)."""
    for s in states:
        if s.get("kind") in PICTURED:
            shows = set(_tokens(s.get("caption", "")))
            s["overlays"] = [o for o in s.get("overlays") or [] if o.get("type") != "label" or set(_tokens(o.get("text", ""))) <= shows]
    return states


def _said_as(counter: dict) -> tuple:
    """A counter's number however it is written: "5.3 US$ million" and "$5.3 million" are one number (16 Nov 2026)."""
    unit = re.sub(r"\bus\b|[^a-z%]", "", str(counter.get("unit", "")).casefold().replace("us$", "$"))
    return round(float(counter.get("value") or 0), 6), unit


def build(reply: dict, script: dict, pack: list[dict], words: list[dict], seconds: float, photos: list[dict] = ()) -> list[dict]:
    sentences = _flat(script)
    used = {}  # each photograph's scenes so far: it returns only after AWAY, and SHOWN_MOST times in all
    drawn = set()  # and a map of the same places, and a source's own words: nothing comes back to fill time (visuals v5)
    dated = set()  # the dates timelines have shown: two of the canal's both began "1 January 1881" (16 Nov 2026)
    per, times = _token_times(script, words, seconds)
    place = str((reply or {}).get("place") or "")
    beats = []
    for raw in (reply or {}).get("beats", []):
        si = raw.get("sentence") if isinstance(raw, dict) else None
        if not isinstance(si, int) or not 0 <= si < len(sentences):
            continue
        j = _find(raw.get("from"), per[si])
        start = times[si][j if j is not None else 0]
        said = " ".join(x["text"] for x in sentences)
        base = kinds.scene(raw.get("scene") or raw.get("base"), pack, sentences[si]["text"], said, place, photos)
        if base is not None and base["kind"] == "portrait" and _too_early(base["entity"], start, per[si], per, times):
            continue  # never a face before the sentence that names them: the fifteenth pilot showed Soros at "speculators"
        if base is None or (base["kind"] == "portrait" and not _a_person(base, script, said)) or not _may_return(base.get("picture"), start, used):
            continue  # a scene that failed its check: the scene before carries on (a card of a cut sentence said nothing)
        again = ("map", tuple(sorted(map(str, base.get("places") or []))), tuple(map(str, base.get("route") or []))) if base["kind"] == "map" else             ("document", base.get("fact")) if base["kind"] == "document" else \
            ("counter", _said_as(base)) if base["kind"] == "counter" else \
            ("title", re.sub(r"[^a-z0-9]", "", str(base.get("text", "")).casefold())) if base["kind"] == "title" else \
            ("chart", re.sub(r"[^a-z0-9]", "", str(base.get("title", "")).casefold())) if base["kind"] in ("bars", "line", "ranking") and base.get("title") else None
        if base["kind"] == "timeline":
            base["events"] = [e for e in base["events"] if re.sub(r"[^a-z0-9]", "", e["date"].casefold()) not in dated]
            if len(base["events"]) < 2:
                continue
            dated.update(re.sub(r"[^a-z0-9]", "", e["date"].casefold()) for e in base["events"])
        if again is not None and again in drawn:
            continue
        if again is not None:
            drawn.add(again)
        if base.get("with") in used:  # the second of a pair already shown: the first stands alone
            base = {k: v for k, v in base.items() if k not in ("with", "image2", "credit2")} | {"frame": "full"}
        if base.get("picture") in used:  # a return, seen anew
            before = used[base["picture"]][-1].get("move")
            base = {**base, "again": True, "move": base.get("move") if base.get("move") != before else variety.AGAIN.get(before, "pull")}
        for x in (base.get("picture"), base.get("with")):
            if x:
                used.setdefault(x, []).append({"start": start, "move": base.get("move")})
        for part in variety.parts(base):  # each element on the words that name it; variety.inside spreads the rest
            said_at = _when(part.pop("on", None), si, per, times, None) if part.get("on") else None
            if said_at is not None:
                part["at"] = said_at
        overlays = []
        for o in raw.get("overlays") or []:
            ov = _overlay(o, pack, sentences[si]["text"])
            if ov and ov["type"] == "label" and base["kind"] in PICTURED and not set(_tokens(ov["text"])) <= set(_tokens(base.get("caption", ""))):
                continue  # a label on a photograph says it is of that: never one the photograph does not show
            if ov:
                k = _find(ov.pop("on", None), per[si])
                ov["at"] = times[si][k] if k is not None else start + LEAD
                overlays.append(ov)
        beats.append({**base, "start": start, "overlays": overlays + base.pop("overlays", [])})
    beats.sort(key=lambda b: b["start"])
    if not beats:  # nothing planned survived: the film's title, never the story's map (visuals v5)
        beats.insert(0, {**assets.instead({"entity": script.get("title", "")}), "start": 0.0, "overlays": []})
    beats[0]["start"] = 0.0  # the first scene opens the film
    states = []
    for i, b in enumerate(beats):
        end = beats[i + 1]["start"] if i + 1 < len(beats) else seconds
        if end - b["start"] <= 0:
            continue
        states.append({**b, "end": end})
    merged = []
    for s in states:
        if merged and s["end"] - s["start"] < MIN_STATE:
            merged[-1]["end"] = s["end"]
            merged[-1]["overlays"] += s["overlays"]
        else:
            merged.append(s)
    if len(merged) > 1 and merged[0]["end"] - merged[0]["start"] < MIN_STATE:
        merged[1]["start"] = 0.0
        merged[1]["overlays"] = merged[0]["overlays"] + merged[1]["overlays"]
        merged.pop(0)
    for s in _true_labels(merged):
        s["overlays"] = [o for o in s["overlays"] if s["start"] <= o["at"] < s["end"] and not _named(s, o)]
        s.setdefault("pan", 1)
        s["words"] = []
    out = _no_wrong_names(_fill(_faces(merged, timing_people(script), per, times, place), _spoken(script, per, times)), timing_people(script))
    firsts, k = [], 0
    for c in script["chapters"]:
        firsts.append(times[k][0])
        k += len(c["sentences"])
    for s in out:
        s["dissolve"] = any(abs(s["start"] - f) < 1e-6 or (s["start"] > f and not any(f < x["start"] < s["start"] for x in out)) for f in firsts[1:])
    out = _no_blanks(_few_headlines(_maps_once(assets.join_same(out))))  # never across a chapter: the dissolve is set first
    for s in out:
        if s.get("kind") == "paper" and s["overlays"] and min(o["at"] for o in s["overlays"]) > s["start"] + .5:
            first = min(s["overlays"], key=lambda o: o["at"])  # a bare page waited a second for its headline in the third pilot
            first["at"] = round(s["start"] + .2, 3)
    for a, b in zip(out, out[1:]):
        b["pan"] = -a["pan"] if b.get("kind") == a.get("kind") else b["pan"]
    for s in out:
        if s.get("kind") in kinds.DRAWN:
            s["overlays"] = []  # a drawn scene writes its own words; a label covered a chart's title and axis (review)
        variety.inside(s)
    return out


TRUTH_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")
TRUTH = """A documentary shows these words on screen. Check each numbered item against the facts and the narration below.
An item is supported only if they say the same thing. An item that adds a claim they do not make, or says the opposite
(for example "reserves remaining" where they say the reserves were sold), is not supported. Wording may differ;
meaning may not. Questions are supported when the narration asks or answers them.

Facts:
{facts}

Narration:
{said}

Items:
{items}

Return JSON: {{"unsupported": ["the id of every item that is not supported, exactly as given (such as 3.label)"]}}"""


def _claims(i: int, s: dict) -> list[tuple[str, str]]:
    """(id, text) of every claim a drawn scene puts on screen besides its checked numbers and quoted documents."""
    k, out = s.get("kind"), []
    if k == "counter" and s.get("label"):
        out.append((f"{i}.label", f"{s['label']}  (shown under {s.get('number', '')})"))
    if k in ("bars", "ranking", "line", "versus") and s.get("title"):
        out.append((f"{i}.title", s["title"]))
    if k == "versus":
        for side in ("left", "right"):
            x = s.get(side) or {}
            if x.get("note") or x.get("number"):
                out.append((f"{i}.{side}", " ".join(str(v) for v in (x.get("name"), "—", x.get("number"), x.get("note")) if v)))
    if k == "icons" and s.get("action"):
        names = [a.get("name", "") for a in s.get("actors") or []]
        out.append((f"{i}.action", f"{names[0]} {s['action']} {' and '.join(names[1:])}"))
    if k == "flow":
        amount = f"{s['amount']} " if s.get("amount") else ""
        out.append((f"{i}.claim", f"{s['source']['name']} send {amount}to {s['target']['name']}" + (f" ({s['label']})" if s.get("label") else "")))
    if k == "timeline":
        out += [(f"{i}.event{n}", f"{e.get('date')}: {e.get('text')}") for n, e in enumerate(s.get("events") or [])]
    if k == "title" and s.get("text"):
        out.append((f"{i}.text", s["text"]))
    if k == "picture" and s.get("label"):
        out.append((f"{i}.label", f"{s['label']}  (shown under {s.get('number', '')})"))
    return out


def _ids(named: list, ids: list[str]) -> set[str]:
    """The ids the judge named. It answered with scene numbers alone ("8" for "8.label") in the lab pilot of 10 Nov 2026,
    and every one was missed: a number alone means every claim of that scene."""
    out = set()
    for x in named:
        x = str(x).strip()
        whole = re.fullmatch(r"\D*?(\d+)\.?\s*", x)
        out |= {x} & set(ids) or ({i for i in ids if i.split(".")[0] == whole.group(1)} if whole else set())
    return out


def true_words(planned: list[dict], pack: list[dict], script: dict) -> list[dict]:
    return judged(planned, pack, script)[0]


def judged(planned: list[dict], pack: list[dict], script: dict, folder=None) -> tuple[list[dict], list[str]]:
    """Every claim a drawn scene shows, judged against the facts and the narration; what they do not support is taken
    off the screen, and named. A lab pilot showed "$24 billion RESERVES REMAINING" where its fact says the Bank sold
    $24 billion: numbers were checked against their facts, the words around them were not (12 Nov 2026). No judge, no
    film: a failed call raises, and the engine waits and asks again."""
    items = [c for i, s in enumerate(planned) for c in _claims(i, s)]
    if not items:
        return planned, []
    said = " ".join(x["text"] for x in _flat(script))
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    ask = TRUTH.format(facts=facts, said=said, items="\n".join(f"{a}: {b}" for a, b in items))
    reply = _kept(folder, ask, lambda: llm.complete(ask, json_schema={}, temperature=0.0, models=TRUTH_MODELS))
    if not isinstance(reply, dict) or not isinstance(reply.get("unsupported", []), list):
        raise LLMError("the words judge gave no answer")
    bad = _ids(reply.get("unsupported") or [], [a for a, _ in items])
    out = []
    for i, s in enumerate(planned):
        s = dict(s)
        if f"{i}.claim" in bad or f"{i}.text" in bad or (s.get("kind") == "counter" and f"{i}.label" in bad):
            s = None  # money going the wrong way, a card saying what is not so, a number counting the wrong thing
        elif s.get("kind") == "picture" and f"{i}.label" in bad:
            s = {k: v for k, v in s.items() if k not in ("number", "label", "facts", "on")} | {"frame": "full"}  # the picture stays
        else:
            for key in ("label", "title", "action"):
                if f"{i}.{key}" in bad:
                    s[key] = ""
            for side in ("left", "right"):
                if f"{i}.{side}" in bad:
                    s[side] = {k: v for k, v in s[side].items() if k not in ("note", "number")}
            if s.get("events"):
                s["events"] = [e for n, e in enumerate(s["events"]) if f"{i}.event{n}" not in bad]
                if len(s["events"]) < 2:
                    s = None
        if s is None:
            if out:
                out[-1]["end"] = planned[i]["end"]  # the scene before carries on
            elif i + 1 < len(planned):
                planned[i + 1] = {**planned[i + 1], "start": planned[i]["start"]}
            continue
        out.append(s)
    return out, [text for key, text in items if key in bad]


MOTIF_FILLS = 3  # holds one of the director's motifs fills at most, as a drawing of it
SHOWN_MOST = 4  # times one photograph is on screen in a film at most, its first showing and three returns
AWAY = 30.0  # seconds a photograph stays off screen before it may return to fill a hold
FILL_WORD = 4  # letters at least, for a caption's word to name what is said ("the", "of" name nothing)
SAID_WORDS = 4  # words of the narration in a row that no card shows: it would repeat what is heard (redundancy)
MARK_WORDS = 3  # words at least that a source and the narration share, to mark in the source


def _shared(sentence: str, quote: str) -> str:
    """The longest run of words the narration and its source both say, as the source writes it (one with a number
    first): what a document scene marks. Empty when they share fewer than MARK_WORDS words in a row."""
    q = quote.split()
    blocks = [b for b in SequenceMatcher(None, [ROUND.sub("", w.lower()) for w in q], _tokens(sentence), autojunk=False).get_matching_blocks()
              if b.size >= MARK_WORDS]
    if not blocks:
        return ""
    b = max(blocks, key=lambda b: (any(c.isdigit() for w in q[b.a:b.a + b.size] for c in w), b.size))
    mark = " ".join(q[b.a:b.a + b.size]).strip(",.;:!?\"'")
    return mark if mark in quote else ""


def filler(script: dict, pack: list[dict], words: list[dict], seconds: float, photos: list[dict] = (), motifs=()):
    """What the second part of a long hold shows (variety._split), from what the film has for those seconds: first one
    of its photographs not yet shown whose caption names something said then; else the source the narration cites
    then, its shared words marked, if the film has not shown it and never within HEADLINE_EVERY of another document or
    headline; else None, and the scene on screen carries on. Name and number cards made to fill a hold, and the
    story's map, read as a slideshow (the dollar's dry plan, 15 Nov 2026)."""
    sentences = _flat(script)
    per, times = _token_times(script, words, seconds)
    facts = {e["id"]: e for e in pack}
    ends = [times[i + 1][0] for i in range(len(times) - 1)] + [seconds]

    def near(x: dict, a: float, b: float) -> bool:
        def close(t0: float, t1: float) -> bool:
            return max(0.0, t0 - b, a - t1) < HEADLINE_EVERY
        return (x.get("kind") == "document" and close(x["start"], x["end"])) or any(
            o.get("type") == "headline" and close(o["at"], o["at"]) for o in x.get("overlays") or [])

    def fill(a: float, b: float, around: list[dict]) -> dict | None:
        span = [i for i in range(len(sentences)) if times[i][0] < b and ends[i] > a]
        heard = {t for i in span for t in per[i] if len(t) >= FILL_WORD}
        shown = {x.get("picture") for x in around if x.get("kind") == "picture"}
        score, pic = max(((len(set(_tokens(p["caption"])) & heard), p) for p in photos if p["id"] not in shown), key=lambda x: x[0], default=(0, None))
        if score:
            n = len(shown) + int(a)
            return {"kind": "picture", "picture": pic["id"], **{k: pic[k] for k in ("image", "credit", "source_title", "caption") if k in pic},
                    "frame": "inset" if pic.get("object") else "full", "move": kinds.MOVES[n % len(kinds.MOVES)]}
        quoted = {x.get("fact") for x in around if x.get("kind") == "document"}
        if not any(near(x, a, b) for x in around):
            for i in span:
                for fid in sentences[i].get("sources") or []:
                    fact = facts.get(fid)
                    mark = _shared(sentences[i]["text"], fact["quote"]) if fact and fid not in quoted else ""
                    if mark:
                        return {"kind": "document", "fact": fid, "mark": mark, "quote": kinds.quote_window(fact["quote"], mark), "source": fact.get("source", "")}
        # Then the film's own photographs, judged on its subject: one not yet shown, else one shown long enough before
        # that it returns as a motif, under another move. A counter held 57 s and a title 40 s in the dollar's fourth
        # dry plan, because every photograph had been shown once (15 Nov 2026).
        recent = {x.get("picture") for x in around if x.get("kind") == "picture" and max(0.0, x["start"] - b, a - x["end"]) < AWAY}
        last = {}
        for x in sorted((x for x in around if x.get("kind") == "picture"), key=lambda x: x["start"]):
            last[x.get("picture")] = x
        seen = Counter(x.get("picture") for x in around if x.get("kind") == "picture")
        free = [p for p in photos if p["id"] not in recent and seen[p["id"]] < SHOWN_MOST]
        if not any(p["id"] not in shown for p in free):  # a drawing before a photograph comes back (16 Nov 2026)
            drawn = _motif(a, b, around, heard, span)
            if drawn or not free:
                return drawn
        far = lambda p: min((abs(x["start"] - a) for x in around if x.get("kind") == "picture" and x.get("picture") == p["id"]), default=math.inf)  # noqa: E731
        pic = max(free, key=lambda p: (p["id"] not in shown, len(set(_tokens(p["caption"])) & heard), far(p)))
        before = (last.get(pic["id"]) or {}).get("move")
        move = next(m for m in kinds.MOVES[int(a) % len(kinds.MOVES):] + kinds.MOVES if m != before)
        return {"kind": "picture", "picture": pic["id"], **{k: pic[k] for k in ("image", "credit", "source_title", "caption") if k in pic},
                "frame": "inset" if pic.get("object") else "full", "move": move, **({"again": True} if pic["id"] in shown else {})}

    def _motif(a: float, b: float, around: list[dict], heard: set, span: list[int]) -> dict | None:
        """A drawing of one of the director's motifs, the one the narration names then if any, each at most MOTIF_FILLS
        times and never one on screen just now; with none left, a drawing of the words said then, each once. Stock footage
        of the motifs filled this until the owner turned the stitched-together films down (16 Nov 2026)."""
        drawn = Counter(x.get("shows") for x in around if x.get("kind") == "drawing")
        near = {x.get("shows") for x in around if x.get("kind") == "drawing" and max(0.0, x["start"] - b, a - x["end"]) < AWAY}
        move = kinds.MOVES[int(a) % len(kinds.MOVES)]
        left = [m for m in motifs if drawn[m] < MOTIF_FILLS and m not in near]
        if left:
            m = max(left, key=lambda m: (len(set(_tokens(m)) & heard), -drawn[m]))
            return {"kind": "drawing", "shows": m, "move": move}
        for i in span:
            said = kinds._short(sentences[i]["text"], kinds.SHOWS)
            if said and not drawn[said]:
                return {"kind": "drawing", "shows": said, "move": move}
        return None  # nothing left to show: the scene on screen carries on; no card is made up (visuals v5)

    return fill


PICTURE_LINE = """  {"kind":"picture","picture":"P1","frame":"full","move":"push"}  (one of the film's photographs below, on the words about what it shows: of the same time and the same thing the words are about, never an old photograph for something today, nor a picture of another event; each at most once)
    frame: "full" (the whole screen), "inset" (mounted on a dark ground, for a document, object or old photograph),
    "split" (beside a number the narrator says: add "number","label","fact","on" as for a counter),
    "duo" (beside a second photograph, for a comparison or a before and after: add "with":"P2")
    move: "push" (in, toward the detail that matters), "pull" (out, to reveal the whole), "left" or "right" (along a
    street, a crowd, a line of things), "rise" (up a building or a tall thing). Choose for what the picture shows.
"""


CHUNK_WORDS = 160  # about a minute of narration: what the pilots planned to the pace in one request (11 Nov 2026)
PART = "(part of a longer film: plan beats for these sentences only, by their numbers)"


def spans(script: dict) -> list[tuple[int, int]]:
    """The film's sentences in runs of about a minute, each planned on its own: a whole 14-minute film asked at once came
    back with half the scenes it needs, try after try (11 Nov 2026). A short last run joins the one before."""
    sents, out, lo, n = _flat(script), [], 0, 0
    for i, x in enumerate(sents):
        n += len(x["text"].split())
        if n >= CHUNK_WORDS:
            out.append((lo, i + 1))
            lo, n = i + 1, 0
    if lo < len(sents):
        if out and n < CHUNK_WORDS / 3:
            out[-1] = (out[-1][0], len(sents))
        else:
            out.append((lo, len(sents)))
    return out


def _in_span(problem: str, t0: float, t1: float) -> bool:
    """Whether a broken rule is about this stretch of the film; a rule about the whole film is about every stretch."""
    m = re.search(r"minute (\d+)", problem)
    if m:
        k = int(m.group(1))
        return 60 * (k - 1) < t1 and t0 < 60 * k
    m = re.search(r" at (\d+(?:\.\d+)?)s", problem)
    return t0 <= float(m.group(1)) < t1 if m else True


def prompt_for(script: dict, pack: list[dict], photos: list[dict], span: tuple[int, int] | None = None, channel=None, steer: dict | None = None) -> str:
    sents = _flat(script)
    lo, hi = span or (0, len(sents))
    lines = "\n".join(f'{i}: {sents[i]["text"]} [{",".join(sents[i].get("sources", []))}]' for i in range(lo, hi))
    if (lo, hi) != (0, len(sents)):
        lines = PART + "\n" + lines
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    shown = "\n".join(f'{x["id"]}: {x["caption"]}' + (" (an object on plain ground: inset, split or duo)" if x.get("object") else "") for x in photos)
    name = f"{channel.name} ({channel.niche or channel.format})" if channel else "an explainer channel"
    steered = f"\n{direction.brief(steer)}\n" if steer else ""
    return PROMPT.format(channel=name, direction=steered, facts=facts, lines=lines, icons=", ".join(icons.NAMES),
                         picture_line=PICTURE_LINE if photos else "",
                         picture_list=f"\nThe film's photographs (id: what it shows):\n{shown}\n" if photos else "")


AT_ONCE = 6  # minutes asked at the same time, each starting on its own Google key: the same requests, minutes not hours


PATIENCE = 150  # seconds on one model before the next: a busy Gemini took 4-17 minutes a minute, the next 13 s


KEPT = "plans"  # the film's folder of answers already paid for; the shots step clears it when it is planned afresh


def _kept(folder, ask: str, get, go: int = 0):
    """The answer to ask kept from an earlier try, else get()'s, kept. A quota that runs out part way through a long
    film's minutes no longer costs the minutes already planned (11 Nov 2026)."""
    f = folder / KEPT / (hashlib.sha1(f"{go}|{ask}".encode("utf-8")).hexdigest()[:20] + ".json") if folder else None
    if f is not None and f.exists():
        got = jsonio.read(f, None)
        if isinstance(got, dict):
            return got
    got = get()
    if f is not None and isinstance(got, dict):
        jsonio.write(f, got)
    return got


def _plan_minute(i: int, ask: str, folder=None, go: int = 0):
    def get():
        with llm.first_key(i), llm.patience(PATIENCE):
            return llm.complete(ask, json_schema={}, temperature=0.4, models=MODELS)
    return _kept(folder, ask, get, go)  # by try: a re-ask of the same words wants a new answer


def run(store, p) -> dict:
    wd = store.workdir(p)
    script = jsonio.read(wd / "script.json", None)
    pack = jsonio.read(wd / "evidence.json", None)
    voice = jsonio.read(wd / "audio" / "words.json", None)
    if not script or not pack or not voice:
        raise CheckFailed("the script, evidence or word timing is missing")
    steer = direction.run(store, p)  # the whole story read once, before any minute of it is planned (visuals v4)
    shown = pictures.run(store, p, motifs=steer.get("motifs") or [])
    fill = filler(script, pack, voice["words"], voice["seconds"], shown, steer.get("motifs") or [])
    times = sentence_times(script, voice["words"], voice["seconds"])
    parts = spans(script)
    base = [prompt_for(script, pack, shown, span, store.channel, steer) for span in parts]
    asks, got, again, place, planned = list(base), [{} for _ in parts], set(range(len(parts))), "", []
    for go in range(TRIES):
        order = sorted(again)  # each minute its own request; on a re-ask only the minutes that broke a rule
        with ThreadPoolExecutor(max_workers=max(1, min(AT_ONCE, len(order)))) as pool:
            for i, r in zip(order, pool.map(lambda i: _plan_minute(i, asks[i], wd, go), order)):
                got[i] = r if isinstance(r, dict) else {}
        place = next((str(g["place"]) for g in got if g.get("place")), "")
        reply = {"place": place, "beats": [b for g in got for b in (g.get("beats") or [])]}
        planned, wrong = judged(build(reply, script, pack, voice["words"], voice["seconds"], shown), pack, script, wd)
        planned = faces_after(planned, script, voice["words"], voice["seconds"], place)  # in each try: what it drops can break the rules
        broke = variety.problems(variety.fix(planned, place, fill), voice["seconds"]) + unshown(planned, script, voice["words"], voice["seconds"])
        if not broke:
            break
        untrue = [f'"{w}" is not what the facts say: do not show it' for w in wrong]
        again = set()
        for i, (lo, hi) in enumerate(parts):
            t0, t1 = times[lo][0], times[hi][0] if hi < len(times) else voice["seconds"]
            mine = [b for b in broke if _in_span(b, t0, t1)]
            if mine:
                again.add(i)
                asks[i] = base[i] + "\n\nYour last plan broke these rules; plan again and fix every one:\n- " + "\n- ".join(mine + untrue)
    planned = variety.settle(planned, voice["seconds"], place, fill)
    before = jsonio.read(wd / "shots.json", {}) or {}
    chosen = before.get("look") or look.choose(look.past_looks(store, p), p.id)  # a re-plan keeps the film's look
    chosen = {**chosen, "visuals": 4, "grade": steer.get("grade", "natural")}  # what the page draws a v4 film with
    jsonio.write(wd / "shots.json", {"seconds": voice["seconds"], "chapters": chapter_starts(script, times), "place": place,
                                     "look": chosen, "shots": planned})
    count = {}  # not "kinds": that name is the module, and shadowing it broke every real run
    for s in planned:
        count[s["kind"]] = count.get(s["kind"], 0) + 1
    return {"shots": len(planned), "kinds": count}
