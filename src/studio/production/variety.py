"""The edit's rhythm (visuals v5, 15 Nov 2026). A scene holds as long as what it shows still says something: a photograph
under its camera move can carry several sentences, a chart holds while it is drawing, a title only a moment. A hold
past that is cut only with something the film has to show for those words (scenes.filler): another of its photographs,
its source, or a second look at the same photograph. Never the story's place as a filler, and no count of scenes, kinds
or shares a minute: those counts, measured from top channels and enforced, filled the dollar's dry plan with its orange
map eighteen times and the same quotes three times (the owner, 15 Nov 2026: "a smaller number of exceptional scenes
is preferable to hundreds of meaningless visual cards"). Two alike neighbours are still one picture twice."""
import copy
import math

HOLD = {"picture": 12.0, "drawing": 7.0, "footage": 12.0, "portrait": 8.0, "map": 10.0, "document": 9.0, "title": 5.0, "paper": 5.0}  # a drawing: a new one every 4 to 7 seconds (plan, 16 Nov 2026)
DRAWN = 8.0  # any other drawn scene, once its parts have arrived
SETTLE = 3.5  # seconds a drawn scene stays after its last part arrives, to be read
MOST_HELD = 12.0  # no drawn scene, however late its parts, sits longer than a photograph
OVER = 1.15  # a hold this much past its time is cut; a little past is a breath, not a fault
LAYOUTS = 3
AGAIN = {"push": "pull", "pull": "left", "left": "right", "right": "push", "rise": "pull"}  # a second look at one photograph


def _repeat(a: dict, b: dict) -> bool:
    """Two neighbours that read as one picture twice. Two different people are two pictures: each is shown when named."""
    if a.get("kind") != b.get("kind"):
        return False
    if a["kind"] == "picture":  # two photographs are a cut, unless they are the same one
        return a.get("picture") == b.get("picture") and not b.get("again")
    return not (a["kind"] == "portrait" and a.get("entity") != b.get("entity"))


def hold(s: dict) -> float:
    """How long this scene may stay on screen: what it shows, and for a drawn scene, until its last part has been read."""
    k = s.get("kind")
    if k in HOLD:
        return HOLD[k]
    times = [p["at"] for p in parts(s) if isinstance(p.get("at"), (int, float)) and not isinstance(p.get("at"), bool)]
    return min(MOST_HELD, max(DRAWN, (max(times) - s["start"] + SETTLE) if times else 0.0))


def problems(states: list[dict], seconds: float, near: bool = False) -> list[str]:
    """What the planner is told to change: one picture twice in a row, and a scene kept past what it shows."""
    out = []
    for a, b in zip(states, states[1:]):
        if _repeat(a, b):
            out.append(f"the scenes at {a['start']:.1f}s and {b['start']:.1f}s are both {a['kind']} in a row: change one to another kind")
    for s in states:
        if s["end"] - s["start"] > hold(s) * (OVER + (0.25 if near else 0)):
            out.append(f"the {s['kind']} at {s['start']:.1f}s holds {s['end'] - s['start']:.1f}s, past what it shows "
                       f"({hold(s):.0f}s): give the later words a scene of their own, or a photograph that carries them")
    return out


def _convert(a: dict, b: dict) -> dict | None:
    """b, redrawn as another kind its own data supports, or None."""
    keep = {k: b[k] for k in ("start", "end", "overlays", "dissolve", "facts", "cite", "pan") if k in b}
    if b["kind"] == "bars" and len(b["bars"]) >= 3:
        return {**keep, "kind": "ranking", "title": b.get("title", ""), "unit": b.get("unit", ""), "items": b["bars"]}
    if b["kind"] == "ranking" and len(b["items"]) <= 5:
        return {**keep, "kind": "bars", "title": b.get("title", ""), "unit": b.get("unit", ""), "bars": b["items"]}
    if b["kind"] == "bars":
        last = b["bars"][-1]
        unit = b.get("unit", "")
        shown = f"{unit[0]}{last['value']}{unit[1:]}" if unit[:1] in ("$", "£", "€") else f"{last['value']}{unit}"  # "$2bn", never "2$bn"
        return {**keep, "kind": "counter", "number": shown, "value": last["value"], "unit": unit, "label": last["label"]}
    if b["kind"] == "timeline" and len(b["events"]) == 2:
        x, y = b["events"]
        return {**keep, "kind": "versus", "title": "", "left": {"name": x["date"], "note": x["text"]}, "right": {"name": y["date"], "note": y["text"]}}
    if b["kind"] == "map" and a["kind"] == "map":
        return None  # joined below, with both places on one flight
    return None


PARTS = {"timeline": "events", "bars": "bars", "ranking": "items", "icons": "actors"}
FIRST_AT_ONCE = ("bars", "ranking", "icons", "versus")  # the beat starts on the words of its first element
KEEP = 2.0  # seconds the scene after keeps when it gives some to the one before
READ = 2.5  # seconds the last part of a drawn scene stays on screen: the Panama Canal's comparison showed its right side 0.6 s
COUNT_WAIT = 2.0  # seconds a counter may wait for its number to be said, past that it counts at once
STEP = 1.2  # seconds between elements no words time


def parts(s: dict) -> list[dict]:
    """The elements of a drawn scene that arrive one by one, in order."""
    k = s.get("kind")
    if k in PARTS:
        return [x for x in s.get(PARTS[k]) or [] if isinstance(x, dict)]
    if k == "versus":
        return [x for x in (s.get("left"), s.get("right")) if isinstance(x, dict)]
    return [s] if k in ("counter", "flow") or (k == "picture" and s.get("number")) else []


def inside(s: dict) -> dict:
    """Each element arrives inside its own scene, in order and apart: on its words when they were found, else spread
    through the scene. The tenth pilot's elements all arrived in a scene's first second and then sat still, and a
    timeline event timed to words sentences later arrived after its scene had gone (review, 10 Nov 2026)."""
    ps = parts(s)
    if not ps:
        return s
    lo = s["start"] + (0 if s["kind"] in FIRST_AT_ONCE else .3)
    hi = max(lo, s["end"] - .6)
    step = min(STEP, (hi - lo) / max(len(ps) - 1, 1))
    spread = [lo + k * step for k in range(len(ps))]
    at = [min(max(p["at"], lo), hi) if isinstance(p.get("at"), (int, float)) and not isinstance(p.get("at"), bool) else spread[k] for k, p in enumerate(ps)]
    if s["kind"] in FIRST_AT_ONCE or (s["kind"] in ("counter", "flow") and at[0] > lo + COUNT_WAIT):
        at[0] = lo  # a number said long after its scene opens is counted at once: never an empty bar waiting for it
    at = sorted(at)
    if any(b - a < .35 for a, b in zip(at, at[1:])):
        at = spread
    for p, t in zip(ps, at):
        p["at"] = round(t, 3)
    return s


def _split(states: list[dict], fill=None) -> list[dict]:
    """A scene held past what it shows, cut into parts: the first is itself, the others what the film has to show for
    those seconds (fill(a, b, the other scenes)), else, for a photograph, a second look at it under another move. With
    neither, the scene stays whole: a long hold of something real is better than a card made to fill it."""
    out = []
    for i, s in enumerate(states):
        lim = hold(s)
        if s["end"] - s["start"] <= lim * OVER:
            out.append(s)
            continue
        n = math.ceil((s["end"] - s["start"]) / lim - 1e-9)
        step, made = (s["end"] - s["start"]) / n, []
        for k in range(n):
            a, b = round(s["start"] + k * step, 3), (s["end"] if k == n - 1 else round(s["start"] + (k + 1) * step, 3))
            mine = [o for o in s.get("overlays") or [] if a <= o["at"] < b]
            if k == 0:
                made.append(inside({**copy.deepcopy(s), "start": a, "end": b, "overlays": mine}))
                continue
            offered = fill(a, b, out + made + states[i + 1:]) if fill else None
            if offered and not _repeat(made[-1], offered):
                made.append({**offered, "start": a, "end": b, "overlays": mine, "dissolve": False, "pan": s.get("pan", 1)})
            elif s.get("kind") == "picture" and not (made[-1].get("picture") == s.get("picture") and made[-1].get("again")):
                last = made[-1] if made[-1].get("picture") == s.get("picture") else s  # one second look, never a run of jump cuts
                made.append({**copy.deepcopy(s), "start": a, "end": b, "overlays": mine, "dissolve": False, "again": True,
                             "move": AGAIN.get(last.get("move", "push"), "pull")})
            elif len(made) > 1 and made[-1].get("kind") == "footage" and s.get("kind") != "footage":
                made.append({**copy.deepcopy(s), "start": a, "end": b, "overlays": mine, "dissolve": False})  # stock fills a part, never the rest
            else:
                made[-1] = {**made[-1], "end": b, "overlays": (made[-1].get("overlays") or []) + mine}
        out += [inside(x) for x in made]
    return out


def fix(states: list[dict], place: str = "", fill=None) -> list[dict]:
    """Repeats redrawn as another kind where their data allows; otherwise joined to the scene before (two maps become
    one map of both places). Then a scene held past what it shows is cut with what the film has. One pass: it ends.
    place is kept for callers and no longer drawn: the story's place is not a filler."""
    out = []
    for s in states:
        s = dict(s)
        if out and _repeat(out[-1], s):
            other = _convert(out[-1], s)
            if other and not _repeat(out[-1], other):
                out.append(other)
                continue
            prev = out[-1]
            prev["end"] = s["end"]
            prev["overlays"] = (prev.get("overlays") or []) + (s.get("overlays") or [])
            if prev["kind"] == "map":
                prev["places"] = list(dict.fromkeys((prev.get("places") or []) + (s.get("places") or [])))
            continue
        out.append(s)
    return _room([inside(s) for s in _split(out, fill)])


def _room(states: list[dict]) -> list[dict]:
    """A drawn scene whose last part is said near its end keeps READ seconds to read it, taken from the start of the
    scene after (which keeps KEEP): its parts still arrive on their words."""
    for s, nxt in zip(states, states[1:]):
        times = [p["at"] for p in parts(s) if isinstance(p.get("at"), (int, float)) and not isinstance(p.get("at"), bool)]
        short = READ - (s["end"] - max(times)) if times else 0
        take = min(short, nxt["end"] - nxt["start"] - KEEP)
        if take > 0:
            s["end"] = nxt["start"] = round(s["end"] + take, 3)
    return states


def layouts(states: list[dict]) -> None:
    """Each scene's layout: the next of its kind's three, so one kind never shows the same layout twice running."""
    count = {}
    for s in states:
        k = count.get(s["kind"], 0)
        s["layout"] = k % LAYOUTS
        count[s["kind"]] = k + 1


def settle(states: list[dict], seconds: float, place: str = "", fill=None) -> list[dict]:
    """The plan built to the rules by code, laid out. Never refused: the owner, 11 Nov 2026: "the code makes the video
    by the rules; why is there a test that stops it?" Code cuts, fills and redraws with all the film has; a rule its
    material cannot meet is met as far as it can be, and the film goes on."""
    out = fix(states, place, fill)
    layouts(out)
    return out
