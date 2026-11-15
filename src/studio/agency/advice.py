"""Topic intelligence (16 Nov 2026; the owner: "feed channel-specific performance lessons into topic discovery and
scoring ... avoid selecting topics solely because a previous video received views ... explain why a topic is
recommended"). Discovery's score stays the ground: demand (Wikipedia readers), other channels breaking out on the
subject (competition proven to pay), freshness and crowding, fit. On it the agency lays what this channel knows:

- a subject near one of the channel's films that did better or worse than its others moves a little, and only as far as
  that film's evidence allows: WEAK for a film with few views, PROVEN for one with many. Never more: views alone are
  never the reason to make something again.
- a subject too close to one already made, in the making or waiting, falls (the viewer has seen it).
- a subject with no source article cannot be researched, and is dropped.
- the channel's pillars (agency.strategy) say where it belongs; the same pillar as the last film costs a little.
Each topic carries its reasons, and the advice is kept in agency/topics.json for the owner."""
import math
import re
from datetime import datetime
from statistics import median

from studio.agency import diagnose
from studio.core import jsonio

WEAK, MEDIUM, PROVEN = 0.05, 0.15, 0.3  # most a film's performance moves a near subject, by how sure its numbers are
NEAR = 0.25  # word overlap at which a subject is near a film
CLOSE = 0.75  # and at which it is close to repeating one ("US national debt ceiling" after "US national debt"; not
# "Chinese electric vehicle exports" after "BYD electric vehicles", which shares two words of three)
REPEAT = 0.6  # what a subject close to a made film keeps of its score
SAME_PILLAR = 0.9  # what a subject in the last film's pillar keeps
FILLER = {"the", "a", "an", "of", "and", "in", "on", "for", "to", "how", "why", "what", "is", "its", "it", "us"}


def _words(text) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", str(text or "").casefold()) if w not in FILLER and len(w) > 1}


def similar(a, b) -> float:
    x, y = _words(a), _words(b)
    return len(x & y) / min(len(x), len(y)) if x and y else 0.0


def _films(films, measured: dict) -> list[dict]:
    """Each film's subject, and for a published one how it did against the channel's other published films."""
    rows = {v.get("project"): v for v in measured.get("videos") or []}
    rates = {k: (v.get("views") or 0) / max(v.get("age_days") or 0, 0.5) for k, v in rows.items()}
    mid = median(rates.values()) if len(rates) >= 2 else None
    out = []
    for p in films:
        v = rows.get(p.id)
        ratio = rates[p.id] / mid if v and mid else None
        out.append({"id": p.id, "name": (p.topic or {}).get("name") or p.title, "title": p.title, "status": p.status, "ratio": ratio,
                    "sure": diagnose._confidence(int((v or {}).get("views") or 0)) if v else None})
    return out


def _pillar(name: str, pillars: list[dict]) -> str:
    best = max(pillars or [], key=lambda p: len(_words(name) & {k.casefold() for k in p.get("keywords") or []}), default=None)
    return best["name"] if best and _words(name) & {k.casefold() for k in best.get("keywords") or []} else ""


def advise(channel, found: dict, films, now: datetime) -> dict:
    """found (discovery's topics.json) with each subject re-scored and explained; dropped subjects named with why."""
    made = _films(films, jsonio.read(channel.data / "agency" / "analytics.json", {}) or {})
    pillars = (jsonio.read(channel.data / "agency" / "strategy.json", {}) or {}).get("pillars") or []
    published = sorted((p for p in films if p.status == "published"), key=lambda p: (p.steps.get("publish") or {}).get("at", ""))
    last_pillar = _pillar((published[-1].topic or {}).get("name") or published[-1].title, pillars) if published and pillars else ""
    dropped = []

    def one(t: dict) -> dict | None:
        name = f"{t['name']} {t.get('angle', '')}"
        if not t.get("wikipedia"):
            dropped.append({"name": t["name"], "why": "no source article: the film could not be researched"})
            return None
        base = float(t.get("score") or 0)
        factor, reasons, signal = 1.0, [t["why"]] if t.get("why") else [], "none"
        near = max(((similar(name, f["name"]), f) for f in made), key=lambda x: x[0], default=(0.0, None))
        if near[1] and near[0] >= CLOSE:
            factor *= REPEAT
            reasons.append(f"close to \"{near[1]['title']}\" ({near[1]['status']}): the viewer has seen it")
        elif near[1] and near[0] >= NEAR and near[1]["ratio"]:
            f = near[1]
            weight = {"high": PROVEN, "medium": MEDIUM}.get(f["sure"], WEAK)
            move = max(-1.0, min(1.0, math.log2(f["ratio"]))) * weight * min(1.0, near[0] / CLOSE)
            factor *= 1 + move
            signal = "proven" if f["sure"] == "high" else "weak"
            reasons.append(f"near \"{f['title']}\", which drew {f['ratio']:.1f}x the channel's median views a day"
                           + (" (proven)" if signal == "proven" else " (a weak signal: few views)"))
        pillar = _pillar(name, pillars)
        if pillar:
            reasons.append(f"pillar: {pillar}")
            if pillar == last_pillar:
                factor *= SAME_PILLAR
                reasons.append("the last film was in this pillar too")
        if (t.get("demand") or 0) < 1000:
            reasons.append("few people read about it: demand unproven")
        return {**t, "score": round(base * factor, 3), "agency": {"base": base, "factor": round(factor, 3), "signal": signal, "pillar": pillar, "reasons": reasons}}

    out = {**found}
    for key in ("topics", "explore"):
        out[key] = sorted((x for x in (one(t) for t in found.get(key) or []) if x), key=lambda t: -t["score"])
    out["dropped"] = dropped
    jsonio.write(channel.data / "agency" / "topics.json", {"at": now.isoformat(timespec="seconds"), "topics": out["topics"][:20],
                                                           "explore": out["explore"][:10], "dropped": dropped})
    return out
