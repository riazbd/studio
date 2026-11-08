"""The monthly check on the niche itself: are new channels in it getting out, or is it a crowd of clones nobody sees?

Published figures describe channels that already made it, so this samples channels born in the last 12 months and still
active in the last 90 days, found by date rather than by relevance.

The first run on 7 November 2026 found 64-72% of new channels under 100 views in every niche, so that number says little
about any one of them. A niche now has to clearly beat the worst control niche, one the research rejected as a crowd of
clones: more of its new channels must reach a median of 1,000 views. Titles are measured for sameness. Thumbnails are not yet."""
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

from studio.core import jsonio, runtime
from studio.providers import youtube_public

NEWBORN_DAYS = 365
ACTIVE_DAYS = 90
SHORT_SECONDS = 180
MIN_LONG_VIDEOS = 3
MIN_CHANNELS = 20  # fewer than this is no verdict
Z_95 = 1.645
UNDER = 100
ESCAPED = 1000
OPENING_WORDS = 2
SHARED_BY = 3  # a title opening used by this many channels is a template
MIN_LATIN = 0.8  # the audience is English-speaking; other languages only blur the sample
KEEP_DAYS = 30  # until the API audit accepts our use case, other people's numbers are not kept longer


def _folder():
    return runtime.cfg().data_dir / "discovery"


def _opening(title: str) -> str:
    words = re.sub(r"\d+", "#", title.lower()).split()
    return " ".join(words[:OPENING_WORDS])


def _latin(titles: list[str]) -> bool:
    text = "".join(c for c in "".join(titles) if c.isalpha())
    return bool(text) and sum(c.isascii() for c in text) / len(text) >= MIN_LATIN


def measure(stats: list[dict]) -> dict:
    n = len(stats)
    if not n:
        return {"channels": 0, "under_100": None, "escaped": None, "templated": None, "top_tenth_median": None}
    views = sorted(s["median_views"] for s in stats)
    users = defaultdict(set)
    for s in stats:
        for t in s["titles"]:
            users[_opening(t)].add(s["channel_id"])
    common = {o for o, who in users.items() if len(who) >= SHARED_BY}
    templated = sum(1 for s in stats if s["titles"] and sum(_opening(t) in common for t in s["titles"]) / len(s["titles"]) >= 0.5)
    return {"channels": n, "under_100": round(sum(v < UNDER for v in views) / n, 3), "escaped": round(sum(v >= ESCAPED for v in views) / n, 3),
            "templated": round(templated / n, 3), "top_tenth_median": median(views[-max(1, n // 10):])}


def sample(ids: list[str], now: datetime) -> list[dict]:
    out = []
    for ch in youtube_public.channels(ids):
        if now - ch["created"] > timedelta(days=NEWBORN_DAYS):
            continue
        try:
            uploads = youtube_public.recent_uploads(ch["uploads"])
        except youtube_public.PublicDataError:
            continue  # one channel the network lost is not worth the whole run
        vids = [v for v in uploads if youtube_public.is_long(v, SHORT_SECONDS)]
        if len(vids) < MIN_LONG_VIDEOS or now - max(v["published"] for v in vids) > timedelta(days=ACTIVE_DAYS):
            continue
        titles = [v["title"] for v in vids]
        if _latin(titles):
            out.append({"channel_id": ch["id"], "median_views": median(v["views"] for v in vids), "titles": titles})
    return out


def _clearly_above(r: dict, floor: dict) -> bool:
    """One-sided two-proportion test at 95%: the lead over the floor is not the luck of which channels the search found."""
    p1, n1, p0, n0 = r["escaped"], r["channels"], floor["escaped"], floor["channels"]
    se = math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / max(n0, 1))
    return se > 0 and (p1 - p0) / se >= Z_95


def choose(rows: list[dict]) -> dict | None:
    """A candidate passes when more of its new channels get out than in the worst control, clearly. The passing niche
    where most new channels get out wins.

    The first real run (November 2026) asked candidates to beat every control and chose nothing: the top-ten listicle
    control let 11% of new channels out, more than any candidate. Rejected for other reasons is not the same as dead,
    so the bar is the control that really is a crowd nobody watches."""
    controls = [r for r in rows if r.get("control") and r["escaped"] is not None and r["channels"] >= MIN_CHANNELS]
    if not controls:
        return None
    floor = min(controls, key=lambda r: r["escaped"])
    passing = [r for r in rows if not r.get("control") and r["escaped"] is not None and r["channels"] >= MIN_CHANNELS and _clearly_above(r, floor)]
    return max(passing, key=lambda r: r["escaped"], default=None)  # max keeps the first on a tie: the research's order


def verdict(result: dict) -> str | None:
    """The niche a saved test points to, judged by the current rule when its numbers are there."""
    if "rows" in result and result["rows"]:
        chosen = choose(result["rows"])
        return chosen["name"] if chosen else None
    return result.get("chosen")


def run(candidates, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    rows = []
    found = _folder() / f"found-{now:%Y-%m}.json"
    seen = jsonio.read(found, {"at": now.isoformat(timespec="seconds"), "queries": {}})  # searches are scarce: a crash must not repeat them
    for niche in candidates:
        ids = set()
        for q in niche.queries:
            if q not in seen["queries"]:
                seen["queries"][q] = sorted(youtube_public.search_channels(q, now - timedelta(days=ACTIVE_DAYS)))
                jsonio.write(found, seen)
            ids |= set(seen["queries"][q])
        rows.append({"name": niche.name, "control": niche.control, "found": len(ids), **measure(sample(sorted(ids), now))})
    chosen = choose(rows)
    out = {"at": now.isoformat(timespec="seconds"), "rows": rows, "chosen": chosen["name"] if chosen else None}
    jsonio.write(_folder() / f"clone_test-{now:%Y-%m}.json", out)  # numbers only: no titles and no channel ids are kept
    found.unlink(missing_ok=True)
    return out


def current(candidates):
    """The niche to work in: the latest test's choice, or the research's first until a test has chosen."""
    rows = sorted(_folder().glob("clone_test-*.json"), key=lambda f: f.stat().st_mtime)
    chosen = verdict(jsonio.read(rows[-1], {})) if rows else None
    usable = [n for n in candidates if not n.control]
    return next((n for n in usable if n.name == chosen), usable[0])


def purge(now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    for f in _folder().glob("*.json"):
        at = jsonio.read(f, {}).get("at")
        if at and now - datetime.fromisoformat(at) > timedelta(days=KEEP_DAYS):
            f.unlink()
