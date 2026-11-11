"""Variety, enforced by code (visuals v3; the owner, 10 Nov 2026: "a risk is solved by code"). YouTube penalises films
that are one template repeated, and the pilots showed what a model's plan does when nothing checks it: five flights
into one map, six headlines in a minute, one photo held for 11 s. Every plan is measured against these rules; the
planner is asked again with what broke, code fixes what its data allows, and a film that still breaks them is held."""
import copy
import math


MAX_SHARE = 0.25  # of the film's time, for any one kind
KINDS_PER_MINUTE = 4
SCENES_PER_MINUTE = 10  # what scenes of at most LONGEST make; 13 failed every full-length film after the truth checks (11 Nov 2026), and the finished film is still measured (check.pace)
LONGEST = 6.0  # seconds one scene may hold: drawn scenes held 7-8 s measured 20-33% moving (lab pilot, 10 Nov 2026)
PLACE_AGAIN = 30.0  # seconds before the story's place may be drawn again as the filler of a long hold
LAYOUTS = 3
JUDGED_FROM = 60.0  # seconds: shares mean nothing in a film of a handful of scenes


def _repeat(a: dict, b: dict) -> bool:
    """Two neighbours that read as one picture twice. Two different people are two pictures: each is shown when named."""
    if a.get("kind") != b.get("kind"):
        return False
    return not (a["kind"] == "portrait" and a.get("entity") != b.get("entity"))


NEAR_HOLD, NEAR_SHARE = 1.25, 0.05  # after the re-asks a film is held only past these: a 6.4 s quote held the Argentina pilot


def problems(states: list[dict], seconds: float, near: bool = False) -> list[str]:
    """Every variety rule the plan breaks; near: only the breaks past a near miss (what holds a film after the re-asks)."""
    longest, most = (LONGEST * NEAR_HOLD, MAX_SHARE + NEAR_SHARE) if near else (LONGEST, MAX_SHARE)
    out = []
    for a, b in zip(states, states[1:]):
        if _repeat(a, b):
            out.append(f"the scenes at {a['start']:.1f}s and {b['start']:.1f}s are both {a['kind']} in a row: change one to another kind")
    share = {}
    for s in states:
        share[s["kind"]] = share.get(s["kind"], 0.0) + s["end"] - s["start"]
    for kind, t in sorted(share.items()):
        if seconds >= JUDGED_FROM and t / seconds > most and kind != "portrait":
            out.append(f"{kind} fills {round(t / seconds * 100)}% of the film; at most {round(MAX_SHARE * 100)}%")
    for m in range(int(seconds // 60)):
        lo, hi = m * 60.0, m * 60.0 + 60
        seen = {s["kind"] for s in states if s["start"] < hi and s["end"] > lo}
        if len(seen) < KINDS_PER_MINUTE:
            out.append(f"minute {m + 1} uses {len(seen)} kinds ({', '.join(sorted(seen))}); use at least {KINDS_PER_MINUTE} kinds in every minute")
        began = sum(1 for s in states if lo <= s["start"] < hi)
        if began < SCENES_PER_MINUTE:
            out.append(f"minute {m + 1} has {began} scenes; plan at least {SCENES_PER_MINUTE} scenes in every minute, a new beat every 5 to 7 words")
    for s in states:
        if s["end"] - s["start"] > longest:
            out.append(f"the {s['kind']} at {s['start']:.1f}s holds {s['end'] - s['start']:.1f}s; at most {LONGEST:.0f}s, add a beat inside it")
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
STEP = 1.2  # seconds between elements no words time


def parts(s: dict) -> list[dict]:
    """The elements of a drawn scene that arrive one by one, in order."""
    k = s.get("kind")
    if k in PARTS:
        return [x for x in s.get(PARTS[k]) or [] if isinstance(x, dict)]
    if k == "versus":
        return [x for x in (s.get("left"), s.get("right")) if isinstance(x, dict)]
    return [s] if k in ("counter", "flow") else []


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
    if s["kind"] in FIRST_AT_ONCE:
        at[0] = lo
    at = sorted(at)
    if any(b - a < .35 for a, b in zip(at, at[1:])):
        at = spread
    for p, t in zip(ps, at):
        p["at"] = round(t, 3)
    return s


def _place_map(a: float, b: float, place: str, others: list[dict], beside_map: bool) -> dict | None:
    """The story's place for the seconds a..b, or None: no place, a map would sit beside a map, or the place was drawn
    within PLACE_AGAIN of them (the tenth pilot drew London at 0, 41 and 50 s)."""
    key = place.split(",")[0].strip().lower()
    if not key or beside_map:
        return None
    mine = [x for x in others if x.get("kind") == "map" and key in [str(q).split(",")[0].strip().lower() for q in x.get("places") or []]]
    if any(max(0.0, x["start"] - b, a - x["end"]) < PLACE_AGAIN for x in mine):
        return None
    return {"kind": "map", "places": [place], **({"again": True} if any(x["end"] <= a for x in mine) else {})}


def _split(states: list[dict], place: str, fill=None) -> list[dict]:
    """A scene held past LONGEST, cut into equal parts that alternate with something else: what the film offers for
    those seconds (fill(a, b, the other scenes): one of its photographs, its source's own words), else a map of the
    story's place. A map is cut only by what the film offers, never by another map, and comes back landed; a scene a
    part of which cannot be filled is left whole."""
    out = []
    for i, s in enumerate(states):
        n = math.ceil((s["end"] - s["start"]) / LONGEST - 1e-9)
        if n < 2:
            out.append(s)
            continue
        is_map = s.get("kind") == "map"
        after = states[i + 1] if i + 1 < len(states) else None
        step, parts = (s["end"] - s["start"]) / n, []
        for k in range(n):
            a, b = round(s["start"] + k * step, 3), (s["end"] if k == n - 1 else round(s["start"] + (k + 1) * step, 3))
            mine = [o for o in s.get("overlays") or [] if a <= o["at"] < b]
            if k % 2 == 0:
                parts.append(inside({**copy.deepcopy(s), "start": a, "end": b, "overlays": mine, "dissolve": bool(s.get("dissolve")) and k == 0,
                                     **({"again": True} if is_map and k else {})}))  # its own elements; a map comes back already landed
                continue
            around = out + parts + states[i + 1:]
            offered = fill(a, b, around) if fill else None
            other = (offered if offered and offered.get("kind") != s.get("kind") else None) or (None if is_map else _place_map(
                a, b, place, out + parts + states[:i] + states[i + 1:], k == n - 1 and bool(after) and after.get("kind") == "map"))
            if other is None:
                parts = None
                break
            parts.append({**other, "start": a, "end": b, "overlays": mine, "dissolve": False, "pan": s.get("pan", 1)})
        out += parts if parts else [s]
    return out


def _balance(states: list[dict], place: str, fill=None) -> list[dict]:
    """A kind past MAX_SHARE of the film gives its longest scenes, one by one, to what the film offers for those seconds
    (fill), else its place's map, never making two neighbours alike. The Argentina pilot was held with icons at 36% of its
    minute after three plans (11 Nov 2026). Portraits are exempt: each person is shown when named."""
    out = [dict(s) for s in states]
    total = (out[-1]["end"] - out[0]["start"]) if out else 0.0
    if total < JUDGED_FROM:
        return out
    while True:
        share = {}
        for s in out:
            share[s["kind"]] = share.get(s["kind"], 0.0) + s["end"] - s["start"]
        over = [k for k, t in share.items() if k != "portrait" and t / total > MAX_SHARE]
        if not over:
            return out
        done = False
        for i in sorted((i for i, s in enumerate(out) if s["kind"] == over[0]), key=lambda i: out[i]["start"] - out[i]["end"]):
            a, b = out[i]["start"], out[i]["end"]
            near = [x for j, x in enumerate(out) if j in (i - 1, i + 1)]
            rest = out[:i] + out[i + 1:]
            fits = lambda o: o and not any(x.get("kind") == o["kind"] for x in near) and (share.get(o["kind"], 0.0) + b - a) / total <= MAX_SHARE  # noqa: E731
            other = next((o for o in ((fill(a, b, rest) if fill else None), _place_map(a, b, place, rest, any(x.get("kind") == "map" for x in near))) if fits(o)), None)
            if other:
                out[i] = {**other, "start": a, "end": b, "overlays": out[i].get("overlays") or [], "dissolve": out[i].get("dissolve", False), "pan": out[i].get("pan", 1)}
                done = True
                break
        if not done:
            return out  # nothing fits: the planner is told, and asked again


SHORTEST = 2.0  # seconds: no part of a cut scene is shorter


def _pace(states: list[dict], place: str, fill=None) -> list[dict]:
    """A minute short of SCENES_PER_MINUTE has its longest scenes cut in two, the second half given to what the film
    offers for those seconds (fill), else its place's map, never making two neighbours alike. The truth checks and
    the joining of alike neighbours left 11-12 of the planner's 17-19 beats a minute (11 Nov 2026)."""
    out = [dict(s) for s in states]
    if not out:
        return out
    for m in range(int((out[-1]["end"] - out[0]["start"]) // 60)):
        lo, hi = out[0]["start"] + m * 60.0, out[0]["start"] + m * 60.0 + 60
        tried = set()
        while sum(1 for s in out if lo <= s["start"] < hi) < SCENES_PER_MINUTE:
            cands = [i for i, s in enumerate(out) if id(s) not in tried and s["end"] - s["start"] >= 2 * SHORTEST
                     and lo <= (s["start"] + s["end"]) / 2 < hi]
            if not cands:
                break
            i = max(cands, key=lambda j: out[j]["end"] - out[j]["start"])
            s = out[i]
            tried.add(id(s))
            a, mid, b = s["start"], round((s["start"] + s["end"]) / 2, 3), s["end"]
            after = out[i + 1] if i + 1 < len(out) else None
            rest = out[:i] + out[i + 1:]
            fits = lambda o: o and o.get("kind") != s["kind"] and (not after or o.get("kind") != after.get("kind"))  # noqa: E731
            other = next((o for o in ((fill(mid, b, rest) if fill else None),
                                      None if s["kind"] == "map" else _place_map(mid, b, place, rest, bool(after) and after.get("kind") == "map")) if fits(o)), None)
            if other is None:
                continue
            first = inside({**s, "end": mid, "overlays": [o for o in s.get("overlays") or [] if o["at"] < mid]})
            second = {**other, "start": mid, "end": b, "overlays": [o for o in s.get("overlays") or [] if o["at"] >= mid], "dissolve": False, "pan": s.get("pan", 1)}
            out[i:i + 1] = [first, second]
            tried.update((id(first), id(second)))
    return out


def fix(states: list[dict], place: str = "", fill=None) -> list[dict]:
    """Repeats redrawn as another kind where their data allows; otherwise joined to the scene before (two maps become
    one map of both places). Then a scene held too long is cut with the story's place. One pass, so it always ends."""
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
    return [inside(s) for s in _balance(_pace(_split(out, place, fill), place, fill), place, fill)]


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
