"""Nobody starts a film by hand. When a channel has room, the planner refreshes what the data says and starts the best subject not yet made."""
import re
from datetime import datetime, timedelta, timezone

from studio.agency import advice
from studio.core import jsonio, runtime
from studio.core.errors import QuotaExhausted
from studio.core.state import ProductionStore
from studio.discovery import clone_test, topics

MAX_WAITING = 4  # films waiting for the owner; more than this and the owner is the bottleneck, not the machine
TOPICS_EVERY = timedelta(days=7)
USED_UP_AGAIN = timedelta(days=1)  # the census is a day's; the same day would find the same list
UNFINISHED = ("draft", "working")  # a held film waits for attention without stopping the line
MAX_UNFINISHED = 3  # films being made at once: one waiting to try again lets the next start, but only so many


def _busy(store, now) -> bool:
    """A film waiting to try again after a fault does not stop the line (the owner, 11 Nov 2026)."""
    unfinished = [p for p in store.all() if p.status in UNFINISHED]
    trying = [p for p in unfinished if not (p.retry_after and now < datetime.fromisoformat(p.retry_after))]
    return bool(trying) or len(unfinished) >= MAX_UNFINISHED


def _clone_verdict(channel, now):
    """This month's test, run once. None when no niche passed; a niche may not be chosen by default after a real verdict."""
    if channel.niche:  # a channel built for one niche stays in it; the monthly test only watches (housekeeping.watch)
        return next(n for n in channel.niches if n.name == channel.niche)
    path = runtime.cfg().data_dir / "discovery" / f"clone_test-{now:%Y-%m}.json"
    result = jsonio.read(path, None) or clone_test.run(channel.niches, now=now)
    return next((n for n in channel.niches if n.name == clone_test.verdict(result)), None)


def _topics(channel, niche, now, used_up: bool = False) -> dict:
    """The week's list; one whose every subject is made is found afresh after a day, not left idle for the week, and one
    scored by an older rule at once (the first film after the everyday weight came from the old list, 16 Nov 2026)."""
    saved = jsonio.read(runtime.cfg().data_dir / "channels" / channel.slug / "topics.json", None)
    age = now - datetime.fromisoformat(saved["at"]) if saved else None
    if saved and saved.get("scored") == topics.SCORED and age < TOPICS_EVERY and not (used_up and age >= USED_UP_AGAIN):
        return saved
    return topics.run(channel.slug, niche, now=now)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]


def plan(channel, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    store = ProductionStore(channel)
    if _busy(store, now):
        return "busy"
    films = store.all()
    if sum(p.status == "ready" for p in films) >= MAX_WAITING:
        return "enough waiting"
    try:
        niche = _clone_verdict(channel, now)
        if niche is None:
            return "no niche passed the clone test"
        made = [p.topic for p in films]
        found = advice.advise(channel, _topics(channel, niche, now), films, now)  # the agency's order and reasons (agency.advice)
        topic = topics.pick(found["topics"], made=made, explore=found.get("explore", []))
        if topic is None:
            found = advice.advise(channel, _topics(channel, niche, now, used_up=True), films, now)
            topic = topics.pick(found["topics"], made=made, explore=found.get("explore", []))
    except QuotaExhausted as e:
        return f"waiting: {e}"
    taken = {p.id for p in films}
    while topic is not None and _slug(topic["name"]) in taken:  # never over a film already made under that folder name
        made.append(topic)
        topic = topics.pick(found["topics"], made=made, explore=found.get("explore", []))
    if topic is None:
        return "nothing to make"
    pid = _slug(topic["name"])
    store.create(pid, topic, topic["name"])
    return f"started {pid}"
