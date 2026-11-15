"""Where the channel stands for the YouTube Partner Program, from its own numbers. YouTube's published thresholds
(YouTube Help, "YouTube Partner Program overview & eligibility"): the first tier (fan funding) asks 500 subscribers,
3 public uploads in the last 90 days, and 3,000 public watch hours of long videos in the last 12 months or 3 million
Shorts views in the last 90 days; the full tier (ad revenue) asks 1,000 subscribers and 4,000 watch hours in 12 months or
10 million Shorts views in 90 days. Progress is measured, never turned into a date: growth is not a straight line."""

TIERS = (
    {"name": "fan funding", "subscribers": 500, "uploads_90d": 3, "hours": 3000, "short_views": 3_000_000},
    {"name": "full", "subscribers": 1000, "uploads_90d": 0, "hours": 4000, "short_views": 10_000_000},
)


def progress(subscribers: int, long_hours: float, short_views: int, uploads_90d: int) -> dict:
    tiers = []
    for t in TIERS:
        parts = {"subscribers": min(1.0, subscribers / t["subscribers"]),
                 "watch": max(min(1.0, long_hours / t["hours"]), min(1.0, short_views / t["short_views"]))}
        if t["uploads_90d"]:
            parts["uploads"] = min(1.0, uploads_90d / t["uploads_90d"])
        tiers.append({"name": t["name"], "met": all(x >= 1.0 for x in parts.values()),
                      "percent": round(100 * min(parts.values()), 1), "parts": {k: round(100 * x, 1) for k, x in parts.items()},
                      "needs": {"subscribers": t["subscribers"], "watch_hours": t["hours"], "or_short_views": t["short_views"],
                                **({"uploads_90d": t["uploads_90d"]} if t["uploads_90d"] else {})}})
    return {"subscribers": subscribers, "watch_hours_12m": round(long_hours, 1), "short_views_90d": short_views,
            "uploads_90d": uploads_90d, "tiers": tiers}
