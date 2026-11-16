"""Content strategy: the channel's pillars, its series and an editorial calendar (16 Nov 2026; the owner: "create
channel-specific content pillars, recurring series, topic pipelines, and editorial calendars ... prevent repetitive
topics and maintain a coherent channel identity"). Once a week a model reads the channel's niche and audience, the films
it has made and the subjects discovery found, and names three to five pillars (what the channel keeps promising, with
the words that place a subject in one) and a few series (a run of films a viewer wants the next of). The calendar puts
the agency's ranked subjects (agency.advice) on the line's daily slots, after the films already being made or waiting,
turning between pillars so the channel never says the same thing twice running. It plans; it starts nothing."""
from datetime import datetime, timedelta

from studio.agency import advice
from studio.core import jsonio, slots
from studio.core.errors import LLMError
from studio.providers import llm

PUBLISH_HOUR = 15  # UTC, the line's daily slot (pipeline.housekeeping.PUBLISH_HOUR; a test keeps them equal)
DAYS = 14  # slots planned ahead
EVERY = timedelta(days=7)  # the pillars are thought again once a week
MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")
WAITING = ("draft", "working", "ready")
ASK = """You plan the content strategy of a YouTube channel: {channel}. {audience}
Name 3 to 5 content pillars: the few things this channel promises again and again, so a viewer knows why to subscribe.
For each: a short name, the promise in one sentence, and 4 to 10 lowercase keywords that place a subject in it.
Then name 2 to 4 series: a run of films a viewer would want the next of, each tied to a pillar, with the idea in one line.
Build them from what the channel has made and what people are looking for below; never invent facts.
Then place each subject below in the pillar it belongs to (by its exact name), or leave it out if none fits.
Return JSON {{"pillars": [{{"name": "", "promise": "", "keywords": [""]}}], "series": [{{"name": "", "pillar": "", "idea": ""}}],
 "place": {{"<subject>": "<pillar name>"}}}}

Films made: {made}
Subjects people are looking for: {subjects}"""


def _think(channel, advised: list[dict], films) -> dict:
    who = f"{channel.name}, a channel of {channel.niche or channel.format}"
    try:
        got = llm.complete(ASK.format(channel=who, audience=f"Its viewers: {channel.audience}." if channel.audience else "",
                                      made="; ".join(p.title for p in films) or "(none yet)", subjects="; ".join(t["name"] for t in advised[:25]) or "(none yet)"),
                           json_schema={}, temperature=0.4, models=MODELS)
    except LLMError:
        got = {}
    got = got if isinstance(got, dict) else {}
    pillars = [{"name": str(p["name"])[:60], "promise": str(p.get("promise", ""))[:200], "keywords": [str(k).casefold()[:30] for k in p.get("keywords") or []][:10]}
               for p in got.get("pillars") or [] if isinstance(p, dict) and p.get("name")][:5]
    names = {p["name"] for p in pillars}
    series = [{"name": str(s["name"])[:80], "pillar": s.get("pillar") if s.get("pillar") in names else "", "idea": str(s.get("idea", ""))[:200]}
              for s in got.get("series") or [] if isinstance(s, dict) and s.get("name")][:4]
    place = {str(k): v for k, v in (got.get("place") or {}).items() if v in names} if isinstance(got.get("place"), dict) else {}
    return {"pillars": pillars, "series": series, "place": place}


def _first_slot(films, now: datetime, days: tuple[str, ...] = ()) -> datetime:
    slot = now.replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0)
    if slot <= now - timedelta(hours=1) or not slots.allowed(slot, days):
        slot = slots.following(slot, days)
    for _ in range(sum(p.status in WAITING for p in films)):  # one film a slot, the ones already on the line first
        slot = slots.following(slot, days)
    return slot


def calendar(advised: list[dict], pillars: list[dict], films, now: datetime, place: dict | None = None, days: tuple[str, ...] = ()) -> list[dict]:
    """The next DAYS slots, each with a subject, turning between pillars while another pillar has a subject left. A
    subject's pillar is the strategist's placing, else the pillar its words match."""
    left = [{**t, "pillar": (place or {}).get(t["name"]) or (t.get("agency") or {}).get("pillar") or advice._pillar(t["name"], pillars)} for t in advised]
    out, last, slot = [], None, _first_slot(films, now, days)
    while left and len(out) < DAYS:
        pick = next((t for t in left if t["pillar"] != last or not t["pillar"]), left[0])
        left.remove(pick)
        out.append({"at": slot.isoformat(timespec="minutes"), "subject": pick["name"], "pillar": pick["pillar"],
                    "why": "; ".join((pick.get("agency") or {}).get("reasons") or [pick.get("why", "")])[:300]})
        last, slot = pick["pillar"], slots.following(slot, days)
    return out


def run(channel, advised: list[dict], films, now: datetime) -> dict:
    path = channel.data / "agency" / "strategy.json"
    kept = jsonio.read(path, {}) or {}
    fresh = kept.get("thought") and now - datetime.fromisoformat(kept["thought"]) < EVERY and kept.get("pillars")
    plan = {"pillars": kept["pillars"], "series": kept.get("series", []), "place": kept.get("place", {})} if fresh else _think(channel, advised, films)
    out = {"at": now.isoformat(timespec="seconds"), "thought": kept["thought"] if fresh else now.isoformat(timespec="seconds"), **plan,
           "calendar": calendar(advised, plan["pillars"], films, now, plan.get("place"), getattr(channel, "publish_days", ()))}
    jsonio.write(path, out)
    return out
