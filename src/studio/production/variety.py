"""Variety, enforced by code (visuals v3; the owner, 10 Nov 2026: "a risk is solved by code"). YouTube penalises films
that are one template repeated, and the pilots showed what a model's plan does when nothing checks it: five flights
into one map, six headlines in a minute, one photo held for 11 s. Every plan is measured against these rules; the
planner is asked again with what broke, code fixes what its data allows, and a film that still breaks them is held."""
from studio.core.errors import CheckFailed

MAX_SHARE = 0.25  # of the film's time, for any one kind
KINDS_PER_MINUTE = 4
LONGEST = 8.0  # seconds one scene may hold
LAYOUTS = 3
JUDGED_FROM = 60.0  # seconds: shares mean nothing in a film of a handful of scenes


def _repeat(a: dict, b: dict) -> bool:
    """Two neighbours that read as one picture twice. Two different people are two pictures: each is shown when named."""
    if a.get("kind") != b.get("kind"):
        return False
    return not (a["kind"] == "portrait" and a.get("entity") != b.get("entity"))


def problems(states: list[dict], seconds: float) -> list[str]:
    out = []
    for a, b in zip(states, states[1:]):
        if _repeat(a, b):
            out.append(f"the scenes at {a['start']:.1f}s and {b['start']:.1f}s are both {a['kind']} in a row: change one to another kind")
    share = {}
    for s in states:
        share[s["kind"]] = share.get(s["kind"], 0.0) + s["end"] - s["start"]
    for kind, t in sorted(share.items()):
        if seconds >= JUDGED_FROM and t / seconds > MAX_SHARE and kind != "portrait":
            out.append(f"{kind} fills {round(t / seconds * 100)}% of the film; at most {round(MAX_SHARE * 100)}%")
    for m in range(int(seconds // 60)):
        lo, hi = m * 60.0, m * 60.0 + 60
        seen = {s["kind"] for s in states if s["start"] < hi and s["end"] > lo}
        if len(seen) < KINDS_PER_MINUTE:
            out.append(f"minute {m + 1} uses {len(seen)} kinds ({', '.join(sorted(seen))}); use at least {KINDS_PER_MINUTE} kinds in every minute")
    for s in states:
        if s["end"] - s["start"] > LONGEST:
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


def fix(states: list[dict]) -> list[dict]:
    """Repeats redrawn as another kind where their data allows; otherwise joined to the scene before (two maps become
    one map of both places). One pass over the film, so it always ends."""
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
    return out


def layouts(states: list[dict]) -> None:
    """Each scene's layout: the next of its kind's three, so one kind never shows the same layout twice running."""
    count = {}
    for s in states:
        k = count.get(s["kind"], 0)
        s["layout"] = k % LAYOUTS
        count[s["kind"]] = k + 1


def settle(states: list[dict], seconds: float) -> list[dict]:
    """The plan fixed and laid out, or CheckFailed naming every rule it still breaks."""
    out = fix(states)
    layouts(out)
    left = problems(out, seconds)
    if left:
        raise CheckFailed("the shot plan breaks the variety rules: " + "; ".join(left))
    return out
