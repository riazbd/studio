"""What each published film did, from what YouTube actually gives this channel's sign-in (checked 16 Nov 2026):
YouTube Analytics gives views, watch time, average view, subscribers gained and lost, likes, comments, shares, where
views came from and the retention curve. It does not give impressions or click rate (a 400) nor returning viewers (no
such metric): impressions and click rate come instead from the reach reports YouTube's Reporting API sends a few days
late (pipeline.housekeeping.reports keeps them in the channel's reports folder). What cannot be had is named, never
guessed. What the owner reads off YouTube Studio (agency/studio.json: its source, when it was read, each video's
figures) fills what the API cannot give, and its counts stand where they are fresher than the API's, which lag two or
three days (129 views in Studio against 41 through the API, 15 Nov 2026); each film says where its figures came from.
Kept in the channel's agency/analytics.json."""
import csv
from datetime import datetime, timedelta

from studio.core import jsonio
from studio.learning import retention as learning
from studio.providers import youtube

REACH = "channel_reach_basic_a1"
UNAVAILABLE = ("returning viewers: YouTube Analytics has no such metric for this sign-in",
               "subscribed and not subscribed viewers: YouTube Analytics answered with an internal error (500) when asked")


def reach(channel) -> dict[str, dict]:
    """Each video's thumbnail impressions and click rate (impression-weighted) over the days the reach reports cover."""
    out = {}
    for f in sorted((channel.data / "reports" / REACH).glob("*.csv")):
        with f.open(encoding="utf-8") as h:
            for row in csv.DictReader(h):
                try:
                    n, ctr = int(float(row["video_thumbnail_impressions"] or 0)), float(row["video_thumbnail_impressions_ctr"] or 0)
                except (KeyError, ValueError):
                    continue
                v = out.setdefault(row.get("video_id", ""), {"impressions": 0, "clicks": 0.0, "days": set()})
                v["impressions"] += n
                v["clicks"] += n * ctr
                v["days"].add(row.get("date", ""))
    return {k: {"impressions": v["impressions"], "ctr": round(v["clicks"] / v["impressions"], 4) if v["impressions"] else 0.0, "days": len(v["days"])}
            for k, v in out.items() if k}


COUNTS = ("views", "minutes", "avg_seconds", "avg_percent", "subs_gained", "subs_lost", "likes", "comments", "shares")


def studio(channel) -> dict:
    """What the owner read off YouTube Studio: {"source", "at", "videos": {id: figures}}, or nothing."""
    got = jsonio.read(channel.data / "agency" / "studio.json", None)
    return got if isinstance(got, dict) and isinstance(got.get("videos"), dict) else {}


def _merge(v: dict, read: dict, source: str) -> dict:
    """A film's measures with the owner's Studio reading: what only Studio gives always, its counts when fresher (more views)."""
    if not read:
        return v
    out = {**v, "source": f"{v['source']} and {source}"}
    for k in ("impressions", "ctr", "unique_viewers"):
        if read.get(k) is not None:
            out[k] = read[k]
    if (read.get("views") or 0) > (v.get("views") or 0):
        out.update({k: read[k] for k in COUNTS if read.get(k) is not None})
        if read.get("traffic"):
            out["traffic"] = read["traffic"]
    return out


def _published(store) -> list:
    return [p for p in store.all() if p.status == "published" and (p.steps.get("upload") or {}).get("video_id") and (p.steps.get("publish") or {}).get("at")]


def measure(store, now: datetime) -> dict:
    """Every published film of the channel, measured; a question YouTube will not answer leaves that measure empty."""
    films = _published(store)
    seen = reach(store.channel)
    owner = studio(store.channel)
    told = (owner.get("source") or "YouTube Studio") + (f", read {owner['at']}" if owner.get("at") else "") if owner else ""
    unavailable = list(UNAVAILABLE)
    if not any(p.steps["upload"]["video_id"] in seen or p.steps["upload"]["video_id"] in owner.get("videos", {}) for p in films):
        unavailable.insert(0, "impressions and click rate: YouTube Analytics refuses them (400); the Reporting API's reach "
                              "reports carry them a few days late, and none has covered these films yet")
    ids = [p.steps["upload"]["video_id"] for p in films]
    start = min((datetime.fromisoformat(p.steps["publish"]["at"]) for p in films), default=now).date().isoformat()
    end = now.date().isoformat()
    stats = youtube.video_stats(store.channel, ids, start, end) if ids else {}
    videos = []
    for p in films:
        vid, public = p.steps["upload"]["video_id"], datetime.fromisoformat(p.steps["publish"]["at"])
        s = stats.get(vid) or {}
        try:
            where = youtube.traffic(store.channel, vid, public.date().isoformat(), end)
        except Exception as e:  # noqa: BLE001 - one measure missing never loses the others
            print(f"{p.id}: traffic not measured: {e}"[:200])
            where = {}
        seconds = float((p.steps.get("voice") or {}).get("seconds") or 0)
        try:
            curve = youtube.retention(store.channel, vid, public.date().isoformat(), end)
        except Exception as e:  # noqa: BLE001
            print(f"{p.id}: retention not measured: {e}"[:200])
            curve = {}
        lesson = learning.lesson(curve, seconds, []) if curve else None
        r = seen.get(vid) or {}
        videos.append(_merge({"source": "YouTube Analytics API", "id": vid, "project": p.id, "title": p.title, "published": p.steps["publish"]["at"],
                       "age_days": round((now - public).total_seconds() / 86400, 1), "seconds": seconds,
                       **{k: s.get(k, 0) for k in ("views", "minutes", "avg_seconds", "avg_percent", "subs_gained", "subs_lost", "likes", "comments", "shares")},
                       "traffic": where, "kept_at_30s": lesson["kept_at_30s"] if lesson else None, "drops": lesson["drops"] if lesson else [],
                       "impressions": r.get("impressions"), "ctr": r.get("ctr"), "reach_days": r.get("days", 0)},
                             (owner.get("videos") or {}).get(vid) or {}, told))
    out = {"at": now.isoformat(timespec="seconds"), "videos": videos, "unavailable": unavailable}
    jsonio.write(store.channel.data / "agency" / "analytics.json", out)
    return out


def year_back(now: datetime) -> tuple[str, str]:
    return (now - timedelta(days=365)).date().isoformat(), now.date().isoformat()
