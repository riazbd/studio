"""What to make next, from what the data says: nothing here names a subject. A subject earns its place by breaking out on
channels that did not expect it, by people looking it up, and by nobody having done it well lately.

Gap = demand x repeatability x freshness x fit, less a penalty for a crowd. Other channels' titles stay only in the census
file, which housekeeping deletes on the same 30-day rule as the clone test; what is kept is our own subject names and counts."""
import hashlib
import math
import re
from datetime import datetime, timedelta, timezone
from statistics import median

from studio.core import jsonio, runtime
from studio.providers import llm, wikipedia, youtube_public

MIN_VIDEOS = 3
SHORT_SECONDS = 180
BREAKOUT = 3.0  # this many times the channel's own median
DEMAND_TOP = 1_000_000  # a month's page views that count as all the demand there is
REPEAT_AT = 3  # three separate channels is a pattern rather than luck
FRESH_DAYS = 365
FRESH_FLOOR = .1
CROWD_PENALTY = 10.0
RECENT_DAYS = 90
ROSTER_DAYS = 365
MAX_CHANNELS = 300
MAX_TITLES = 3000
BATCH = 150  # titles a call: one call on the first 400 by alphabet, of 1,707, gave four subjects and an idle line (14 Nov 2026)
KEEP_DAYS = 30
SCORED = 2  # the scoring's version: a list scored before the last change is found afresh (2: viewers' own lives, 16 Nov 2026)
EXPLORE_EVERY = 5  # four in five go to the best subject, the fifth somewhere new
SENSITIVE = ("war", "casualties", "partisan", "living_person", "crime", "advice")  # advice: YouTube does not pay for AI voices giving financial advice
MODEL = ("gemini-3.5-flash-lite",)  # 500 requests a day; a run makes one

SCHEMA = {"type": "object", "properties": {"subjects": {"type": "array", "items": {"type": "object", "properties": {
    "name": {"type": "string"}, "wikipedia": {"type": "string"}, "titles": {"type": "array", "items": {"type": "string"}},
    "fit": {"type": "number"}, **{k: {"type": "boolean"} for k in SENSITIVE}},
    "required": ["name", "wikipedia", "titles", "fit", *SENSITIVE]}}}, "required": ["subjects"]}

PROMPT = """These titles are videos that did far better than usual on their own YouTube channels, in the field of {niche}.
Group them by the real-world subject each is about. Only group titles truly about the same thing; leave out any title with no clear subject.

For each subject give:
- name: the plain name of the subject
- wikipedia: the exact title of its English Wikipedia article
- angle: in your own words, the one surprising question these videos make people want answered
- titles: the titles in the group, copied exactly
- fit: 0 to 1, how well it can be told truthfully with maps, charts, public documents and archive pictures, with nobody on camera
- pull: 0 to 1, how strongly the subject itself makes people click: a famous face or household brand, a country everyone knows,
  one shocking number, a clear before and after, and a story with a shape (a rise and fall, a mystery, a turning point)
- everyday: 0 to 1, how much the subject touches viewers' own lives: something they buy, pay for, use or see every day
  (prices, food, shops, rent, cars, phones, jobs, gyms, subscriptions), or a household brand behind it. A distant
  institution, an abstract policy or a financial firm few people meet scores low.
- war: is it mainly about a war or armed conflict happening now or in living memory?
- casualties: is it mainly about deaths or human suffering?
- partisan: is it about party politics or a political side?
- living_person: is it mainly about a living person?
- crime: does it mainly make claims about a crime?
- advice: is it personal financial advice, telling viewers what to buy, invest in, save or do with their own money?

Return JSON: {{"subjects": [{{"name": "...", "wikipedia": "...", "angle": "...", "titles": ["..."], "fit": 0.8, "pull": 0.7, "everyday": 0.6, "war": false, "casualties": false, "partisan": false, "living_person": false, "crime": false, "advice": false}}]}}

Titles:
{titles}"""


def _folder():
    d = runtime.cfg().data_dir / "discovery"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _long(videos: list[dict]) -> list[dict]:
    return [v for v in videos if youtube_public.is_long(v, SHORT_SECONDS)]


def breakouts(videos: list[dict]) -> list[dict]:
    """The videos that beat their own channel's median. A big channel's ordinary video proves nothing."""
    long = _long(videos)
    if len(long) < MIN_VIDEOS:
        return []
    mid = median(v["views"] for v in long)
    return [{**v, "ratio": v["views"] / mid} for v in long if mid and v["views"] / mid >= BREAKOUT]


def gap(s: dict) -> float:
    demand = min(1.0, math.log10(1 + s["demand"]) / math.log10(DEMAND_TOP))
    repeat = min(1.0, s["broke_out"] / REPEAT_AT)
    fresh = max(FRESH_FLOOR, min(1.0, s["days_since"] / FRESH_DAYS))
    return round(10 * demand * repeat * fresh * s["fit"] - CROWD_PENALTY * s["crowd"], 3)


def reason(s: dict) -> str:
    who = "1 channel" if s["broke_out"] == 1 else f"{s['broke_out']} channels"
    return (f"{who} broke out on this (best {s['best_ratio']:.1f}x its own median); Wikipedia {s['demand']:,} views a month; "
            f"nothing strong for {s['days_since']} days; {s['crowd']:.0%} of recent videos are on it")


def allowed(subject: dict) -> bool:
    """A model that did not answer has not cleared anything."""
    return all(subject.get(k) is False for k in SENSITIVE)


def pick(ranked: list[dict], made: list, explore: list[dict]) -> dict | None:
    """The next subject, or None: with nothing left it makes nothing rather than inventing a topic. When no subject has
    broken out on two channels yet, the ones that broke out on one are made instead."""
    done = set()
    for m in made:  # names, or the made films' topics: one Wikipedia article is one subject whatever it is called
        done |= {_key(m.get("name") or ""), _key(m.get("wikipedia") or "")} if isinstance(m, dict) else {_key(m)}
    done.discard("")
    names = [w for w in (_words(m.get("name") if isinstance(m, dict) else m) for m in made) if len(w) >= 2]

    def new(t):  # nor a subject whose name holds a made one's whole name ("US National Debt and Treasury Bonds"), or the other way
        mine = _words(t["name"])
        held = any(w <= mine or (len(mine) >= 2 and mine <= w) for w in names)
        return not held and _key(t["name"]) not in done and _key(t.get("wikipedia") or "") not in done
    best = [t for t in ranked if new(t)]
    far = [t for t in explore if new(t)]
    if far and (len(made) + 1) % EXPLORE_EVERY == 0:
        return far[0]
    if best:
        return best[0]
    return far[0] if far else None  # a subject one channel broke out on beats making nothing (the owner, 8 November 2026)


FILLER = {"the", "a", "an", "of", "and", "in", "on", "for", "to", "how", "why", "what"}


def _words(name) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", str(name or "").casefold()) if w not in FILLER}


def _key(title: str) -> str:
    """A title as the model may copy it back: spacing and case changed."""
    return " ".join(str(title).casefold().split())


def _grouped(niche: str, titles: list[str], now: datetime) -> list[dict]:
    """One batch's subjects, kept as they come: a run the quota stops resumes without asking again."""
    path = _folder() / f"groups-{now:%Y-%m-%d}.json"
    kept = jsonio.read(path, {})
    k = hashlib.sha1("\n".join([niche, *titles]).encode()).hexdigest()[:20]
    if k not in kept:
        got = llm.complete(PROMPT.format(niche=niche, titles="\n".join(titles)), json_schema=SCHEMA, temperature=0.1, models=MODEL)
        kept[k] = llm.keyed(got, "subjects").get("subjects", [])
        jsonio.write(path, kept)
    return [g for g in kept[k] if isinstance(g, dict)]


def _merge(groups: list[dict]) -> list[dict]:
    """A subject found in two batches is one subject, with the titles of both; sensitive if either batch said so."""
    out = {}
    for g in groups:
        k = _key(g.get("wikipedia") or g.get("name") or "")
        if not k:
            continue
        if k not in out:
            out[k] = {**g, "titles": list(g.get("titles") or [])}
            continue
        m = out[k]
        m["titles"] += [x for x in g.get("titles") or [] if x not in m["titles"]]
        for s in SENSITIVE:
            m[s] = not (m.get(s) is False and g.get(s) is False)
        for s in ("fit", "pull", "everyday"):
            m[s] = max(float(m.get(s, 0) or 0), float(g.get(s, 0) or 0))
    return list(out.values())


def _census(queries, now: datetime) -> dict[str, list[dict]]:
    """The newest long videos of channels in this field, saved as it goes: a run that hits the daily quota resumes."""
    path = _folder() / f"census-{now:%Y-%m-%d}.json"
    state = jsonio.read(path, {"at": now.isoformat(timespec="seconds"), "queries": [], "ids": [], "videos": {}})
    for q in queries:
        if q not in state["queries"]:
            state["ids"] = sorted(set(state["ids"]) | youtube_public.search_channels(q, now - timedelta(days=ROSTER_DAYS), order="viewCount"))
            state["queries"].append(q)
            jsonio.write(path, state)
    todo = [i for i in state["ids"][:MAX_CHANNELS] if i not in state["videos"]]
    for ch in todo:
        try:
            ups = youtube_public.deep_uploads(ch)  # 50 videos, not the feed's 15: a breakout needs the channel's real median
        except youtube_public.PublicDataError:
            continue  # one channel the network lost is not worth the run
        state["videos"][ch] = [{**v, "published": v["published"].isoformat()} for v in ups]
        jsonio.write(path, state)
    return {c: [{**v, "published": datetime.fromisoformat(v["published"])} for v in vids] for c, vids in state["videos"].items()}


def _measure(found: dict, census: dict[str, list[dict]], now: datetime) -> dict | None:
    titles = {_key(t) for t in found.get("titles", [])}
    hits = [(c, b) for c, vids in census.items() for b in breakouts(vids) if _key(b["title"]) in titles]
    if not hits:
        return None  # a title the model made up counts for nothing
    recent = [v for vids in census.values() for v in _long(vids) if now - v["published"] <= timedelta(days=RECENT_DAYS)]
    name = found["name"].casefold()
    near = [v for v in recent if _key(v["title"]) in titles or name in v["title"].casefold()]
    s = {"name": found["name"], "wikipedia": found["wikipedia"], "demand": wikipedia.monthly_views(found["wikipedia"], now),
         "broke_out": len({c for c, _ in hits}), "best_ratio": round(max(b["ratio"] for _, b in hits), 1),
         "days_since": (now - max(b["published"] for _, b in hits)).days,
         "crowd": round(len(near) / len(recent), 3) if recent else 0.0, "fit": max(0.0, min(1.0, float(found["fit"]))),
         "pull": max(0.0, min(1.0, float(found.get("pull", 0.5)))), "everyday": max(0.0, min(1.0, float(found.get("everyday", 0.5))))}
    # what the subject is, more than any design, is what wins the click (thumbnail research, Nov 2026)
    # and a mystery from viewers' own lives keeps them watching (16 Nov 2026: Modern MBA's buffets and gyms, against our
    # BlackRock, US debt and BYD, which lost half their viewers in 90 seconds)
    score = gap(s) * (0.6 + 0.4 * s["pull"]) * (0.5 + 0.5 * s["everyday"])
    return {**s, "angle": found.get("angle", ""), "score": round(score, 3), "why": reason(s)}


def run(slug: str, niche, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    census = _census(niche.queries, now)
    strongest = {}
    for vids in census.values():
        for b in breakouts(vids):
            strongest[b["title"]] = max(b["ratio"], strongest.get(b["title"], 0))
    titles = sorted(strongest, key=lambda x: -strongest[x])[:MAX_TITLES]
    groups = _merge(sum((_grouped(niche.name, titles[i:i + BATCH], now) for i in range(0, len(titles), BATCH)), []))
    measured = [m for m in (_measure(g, census, now) for g in groups if allowed(g)) if m and m["score"] > 0]
    measured.sort(key=lambda t: -t["score"])
    out = {"at": now.isoformat(timespec="seconds"), "scored": SCORED, "niche": niche.name, "channels": len(census),
           "topics": [t for t in measured if t["broke_out"] > 1], "explore": [t for t in measured if t["broke_out"] == 1],
           "left_out": [g["name"] for g in groups if not allowed(g)]}
    folder = runtime.cfg().data_dir / "channels" / slug
    folder.mkdir(parents=True, exist_ok=True)
    jsonio.write(folder / "topics.json", out)
    return out


def purge(now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    for f in [*_folder().glob("census-*.json"), *_folder().glob("groups-*.json")]:  # both hold other channels' titles
        at = datetime.strptime(f.stem.split("-", 1)[1], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if now - at > timedelta(days=KEEP_DAYS):
            f.unlink()
