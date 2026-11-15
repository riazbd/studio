"""What a published film's numbers likely mean (16 Nov 2026; the owner: "diagnose performance problems rather than simply
display numbers ... these are diagnostic hypotheses, not automatic conclusions"). Each finding says what was seen (the
evidence), what it may mean (the hypothesis), which part of the next film it points at (change: subject, packaging,
opening, story, positioning) and how far it can be trusted: a film with a few dozen views proves nothing, and says so.
Thresholds are the channel's own median once it has films enough to have one, else plain floors."""
from statistics import median

FEW_VIEWS = 100  # below this nothing is more than a low-confidence hint
SURE_VIEWS = 1000  # above this a finding is trusted
EARLY_DAYS = 2.0  # YouTube's numbers settle after two days
CTR_FLOOR = 0.03  # under 3% of impressions clicked: the packaging is not earning the click
CTR_SEEN = 1000  # impressions before a click rate means anything
IMPRESSIONS_SHARE = 0.4  # under 40% of the channel's median impressions: the subject was not shown to people
KEPT_FLOOR = 0.65  # under 65% still watching at 0:30: the opening lost them
VIEWED_FLOOR = 30.0  # under 30% of a long film watched on average: the story or its pace lost them
SUBS_PER_K = 2.0  # under 2 subscribers per 1,000 views: viewers saw no reason to come back
OWN = 3  # films with numbers before the channel's own median is the bar


def baseline(videos: list[dict]) -> dict:
    """The channel's own medians, once it has OWN films measured."""
    def mid(key):
        xs = [v[key] for v in videos if isinstance(v.get(key), (int, float))]
        return median(xs) if len(xs) >= OWN else None
    daily = [{"per_day": _per_day(v)} for v in videos if _per_day(v) is not None]
    xs = [d["per_day"] for d in daily]
    return {"impressions": mid("impressions"), "per_day": median(xs) if len(xs) >= OWN else None, "ctr": mid("ctr"),
            "kept_at_30s": mid("kept_at_30s"), "avg_percent": mid("avg_percent")}


def _per_day(v: dict) -> float | None:
    """Impressions a day since it went public: a film a day old is never measured against one a week old."""
    imp = v.get("impressions")
    return imp / max(v.get("age_days") or 0, 0.5) if isinstance(imp, (int, float)) else None


def _confidence(views: int) -> str:
    return "low" if views < FEW_VIEWS else "medium" if views < SURE_VIEWS else "high"


def _clock(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def findings(v: dict, base: dict) -> list[dict]:
    views = int(v.get("views") or 0)
    sure = _confidence(views)
    out = []
    if views < FEW_VIEWS or (v.get("age_days") or 0) < EARLY_DAYS:
        out.append({"code": "too_early", "confidence": "low", "change": "",
                    "evidence": f"{views} views in {v.get('age_days', 0)} days",
                    "hypothesis": "too few views to tell what worked; every other finding here is only a hint"})
    imp, ctr = v.get("impressions"), v.get("ctr")
    daily = _per_day(v)
    if daily is not None and base.get("per_day") and daily < IMPRESSIONS_SHARE * base["per_day"]:
        out.append({"code": "few_impressions", "confidence": sure, "change": "subject",
                    "evidence": f"{round(daily)} impressions a day against the channel's median {round(base['per_day'])} a day",
                    "hypothesis": "YouTube showed it to few people: weak demand for the subject, or nothing tying it to what the channel's viewers watch"})
    if isinstance(imp, (int, float)) and isinstance(ctr, (int, float)) and imp >= CTR_SEEN and ctr < max(CTR_FLOOR, 0.7 * (base.get("ctr") or 0)):
        out.append({"code": "packaging", "confidence": sure, "change": "packaging",
                    "evidence": f"{ctr:.1%} of {imp} impressions clicked",
                    "hypothesis": "people saw it and did not click: the title and thumbnail did not promise enough, or promised the wrong thing"})
    kept = v.get("kept_at_30s")
    if isinstance(kept, (int, float)) and kept < KEPT_FLOOR:
        early = [d for d in v.get("drops") or [] if d.get("at", 99) <= 30 and d.get("said")]
        said = f"; they left while hearing \"{early[0]['said']}\" at {_clock(early[0]['at'])}" if early else ""
        out.append({"code": "weak_opening", "confidence": sure, "change": "opening",
                    "evidence": f"{round(kept * 100)}% still watching at 0:30{said}",
                    "hypothesis": "the opening did not hold them: no question raised, or the title's promise not met in the first seconds"})
    pct = v.get("avg_percent")
    if isinstance(pct, (int, float)) and pct and pct < VIEWED_FLOOR and (v.get("seconds") or 0) >= 300:
        late = [d for d in v.get("drops") or [] if d.get("at", 0) > 30 and d.get("said")]
        said = f"; the steepest drop at {_clock(late[0]['at'])} while hearing \"{late[0]['said']}\"" if late else ""
        out.append({"code": "low_retention", "confidence": sure, "change": "story",
                    "evidence": f"{pct:.0f}% of the film watched on average{said}",
                    "hypothesis": "they left in the middle: a stretch without a new question, too slow, or too dense"})
    if views >= FEW_VIEWS and 1000 * int(v.get("subs_gained") or 0) / views < SUBS_PER_K:
        out.append({"code": "weak_conversion", "confidence": sure, "change": "positioning",
                    "evidence": f"{v.get('subs_gained', 0)} subscribers from {views} views",
                    "hypothesis": "watched but not followed: nothing told them what the channel gives again, or no next film to want"})
    where = v.get("traffic") or {}
    total = sum(where.values())
    if total:
        top, n = max(where.items(), key=lambda kv: kv[1])
        out.append({"code": "found_by", "confidence": sure, "change": "",
                    "evidence": f"{round(100 * n / total)}% of views from {top}",
                    "hypothesis": {"YT_SEARCH": "people looked for it: subjects people search for work here",
                                   "RELATED_VIDEO": "YouTube suggested it beside other videos: subjects near what viewers already watch work here",
                                   "SUBSCRIBER": "subscribers brought it: the channel's own audience carried it"}.get(top, "a source to watch")})
    if sure == "low":
        for f in out:
            f["confidence"] = "low"
    return out
