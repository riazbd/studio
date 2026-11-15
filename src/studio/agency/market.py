"""Competitor and market intelligence from public data only (16 Nov 2026; the owner: "never fabricate competitor metrics
or claim access to unavailable private analytics"). Discovery's census already holds the newest long uploads of the
channels in the field (titles, public views, lengths, dates; data/discovery/census-*.json, deleted after 30 days); here
they are read as a market: who uploads how often, whose videos break out (three times their own median), what the
breakouts look like against everything else (questions, "how/why" openings, numbers, length), the phrases that recur in
breakouts, what changed since the census before, and what people type into YouTube's search box (the free autocomplete,
without volumes). Other channels' titles are never kept here: only counts, phrases and channel ids."""
import re
from collections import Counter
from datetime import datetime, timedelta
from statistics import median

from studio.core import jsonio, runtime
from studio.discovery import topics as discovery
from studio.providers import youtube_public

RECENT = timedelta(days=30)
LEADERS, PHRASES, QUESTIONS = 10, 15, 20
STOP = {"the", "a", "an", "of", "and", "in", "on", "for", "to", "is", "this", "that", "with", "you", "your", "are", "was", "it", "its"}


def _folder():
    return runtime.cfg().data_dir / "discovery"


def _census() -> list[tuple[datetime, dict]]:
    out = []
    for f in sorted(_folder().glob("census-*.json")):
        got = jsonio.read(f, None)
        if isinstance(got, dict) and got.get("videos"):
            out.append((datetime.fromisoformat(got["at"]), got["videos"]))
    return out


def _parse(videos: dict) -> dict[str, list[dict]]:
    return {c: [{**v, "published": datetime.fromisoformat(v["published"])} for v in vids] for c, vids in videos.items()}


def _shape(titles: list[str]) -> dict:
    n = len(titles) or 1
    return {"titles": len(titles), "question": round(sum("?" in t for t in titles) / n, 2),
            "starts_how_why": round(sum(bool(re.match(r"(how|why)\b", t.strip(), re.I)) for t in titles) / n, 2),
            "number": round(sum(bool(re.search(r"\d", t)) for t in titles) / n, 2),
            "median_length": round(median([len(t) for t in titles])) if titles else 0}


def _phrases(titles: list[str]) -> list[list]:
    count = Counter()
    for t in titles:
        w = [x for x in re.findall(r"[a-z0-9']+", t.casefold())]
        count.update({f"{a} {b}" for a, b in zip(w, w[1:]) if a not in STOP and b not in STOP})
    return [[p, n] for p, n in count.most_common(PHRASES) if n >= 2]


def _rates(videos: dict[str, list[dict]], at: datetime) -> dict[str, int]:
    return {c: sum(1 for v in discovery._long(vids) if at - v["published"] <= RECENT) for c, vids in videos.items()}


def study(now: datetime, queries) -> dict:
    """The market as the newest census shows it; without one, it says so."""
    found = _census()
    if not found:
        return {"at": now.isoformat(timespec="seconds"), "unavailable": ["no census of the field yet: discovery makes one when it looks for subjects"]}
    at, raw = found[-1]
    videos = _parse(raw)
    rows, hits, rest = [], [], []
    for c, vids in videos.items():
        long = discovery._long(vids)
        broke = discovery.breakouts(vids)
        hits += [b["title"] for b in broke]
        rest += [v["title"] for v in long if v not in broke]
        rows.append({"id": c, "uploads_30d": sum(1 for v in long if at - v["published"] <= RECENT), "median_views": round(median([v["views"] for v in long])) if long else 0,
                     "breakouts": len(broke), "median_minutes": round(median([v["seconds"] for v in long if v.get("seconds")]) / 60, 1) if any(v.get("seconds") for v in long) else None})
    changes = {}
    if len(found) > 1:
        before = _rates(_parse(found[-2][1]), found[-2][0])
        now_rates = _rates(videos, at)
        changes = {"since": found[-2][0].isoformat(timespec="seconds"), "new_channels": len(set(videos) - set(before)),
                   "busier": sorted(({"id": c, "uploads_30d": n, "before": before[c]} for c, n in now_rates.items() if c in before and n - before[c] >= 2),
                                    key=lambda x: -(x["uploads_30d"] - x["before"]))[:LEADERS]}
    asked = []
    for q in list(queries)[:5]:
        for prefix in ("why", "how", ""):
            asked += youtube_public.suggestions(f"{prefix} {q}".strip())
    return {"at": now.isoformat(timespec="seconds"), "census": at.isoformat(timespec="seconds"), "channels": len(rows), "breakouts": len(hits),
            "leaders": sorted(rows, key=lambda r: (-r["breakouts"], -r["median_views"]))[:LEADERS],
            "formats": {"breakouts": _shape(hits), "others": _shape(rest)}, "phrases": _phrases(hits),
            "questions": list(dict.fromkeys(a for a in asked if a))[:QUESTIONS], "changes": changes, "unavailable": []}


def run(channel, now: datetime) -> dict:
    chosen = (jsonio.read(channel.data / "topics.json", {}) or {}).get("niche")  # the niche discovery chose, not every one tried
    out = study(now, [q for n in channel.niches if not chosen or n.name == chosen for q in n.queries][:5])
    jsonio.write(channel.data / "agency" / "market.json", out)
    return out
