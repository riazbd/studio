"""The monthly check on the niche itself: are new channels in it getting watched, or is it a crowd of clones nobody sees?

Published figures describe channels that already made it, so this samples channels born in the last 12 months and still
active in the last 90 days, found by date rather than by relevance. Titles are measured for sameness. Thumbnails are not yet."""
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
UNDER = 100
OPENING_WORDS = 2
SHARED_BY = 3  # a title opening used by this many channels is a template
KEEP_DAYS = 30  # until the API audit accepts our use case, other people's numbers are not kept longer


def _folder():
    return runtime.cfg().data_dir / "discovery"


def _opening(title: str) -> str:
    words = re.sub(r"\d+", "#", title.lower()).split()
    return " ".join(words[:OPENING_WORDS])


def measure(stats: list[dict]) -> dict:
    n = len(stats)
    if not n:
        return {"channels": 0, "under_100": None, "templated": None, "top_tenth_median": None, "saturated": None}
    views = sorted(s["median_views"] for s in stats)
    users = defaultdict(set)
    for s in stats:
        for t in s["titles"]:
            users[_opening(t)].add(s["channel_id"])
    common = {o for o, who in users.items() if len(who) >= SHARED_BY}
    templated = sum(1 for s in stats if s["titles"] and sum(_opening(t) in common for t in s["titles"]) / len(s["titles"]) >= 0.5)
    under = sum(v < UNDER for v in views) / n
    return {"channels": n, "under_100": round(under, 3), "templated": round(templated / n, 3),
            "top_tenth_median": median(views[-max(1, n // 10):]), "saturated": (under > 0.5) if n >= MIN_CHANNELS else None}


def sample(ids: list[str], now: datetime) -> list[dict]:
    out = []
    for ch in youtube_public.channels(ids):
        if now - ch["created"] > timedelta(days=NEWBORN_DAYS):
            continue
        try:
            uploads = youtube_public.recent_uploads(ch["uploads"])
        except youtube_public.PublicDataError:
            continue  # one channel the network lost is not worth the whole run
        vids = [v for v in uploads if v["seconds"] >= SHORT_SECONDS]
        if len(vids) < MIN_LONG_VIDEOS or now - max(v["published"] for v in vids) > timedelta(days=ACTIVE_DAYS):
            continue
        out.append({"channel_id": ch["id"], "median_views": median(v["views"] for v in vids), "titles": [v["title"] for v in vids]})
    return out


def choose(rows: list[dict]) -> dict | None:
    """Candidates are in order of the research's preference; the first that passes wins. Unknown is not a pass."""
    return next((r for r in rows if r["saturated"] is False), None)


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
        rows.append({"name": niche.name, "found": len(ids), **measure(sample(sorted(ids), now))})
    chosen = choose(rows)
    out = {"at": now.isoformat(timespec="seconds"), "rows": rows, "chosen": chosen["name"] if chosen else None}
    jsonio.write(_folder() / f"clone_test-{now:%Y-%m}.json", out)  # numbers only: no titles and no channel ids are kept
    found.unlink(missing_ok=True)
    return out


def purge(now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    for f in _folder().glob("*.json"):
        at = jsonio.read(f, {}).get("at")
        if at and now - datetime.fromisoformat(at) > timedelta(days=KEEP_DAYS):
            f.unlink()
