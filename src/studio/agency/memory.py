"""What the agency has learned about one channel, kept in its own agency/memory.json (never shared between channels):
each film's findings as lessons, updated as the film's numbers grow, and the brief the next film's director reads
(production.direction). A lesson from a film with few views is marked thin, so it steers lightly."""
from datetime import datetime

from studio.core import jsonio, lessons


def _path(channel):
    return channel.data / "agency" / "memory.json"


def read(channel) -> dict:
    got = jsonio.read(_path(channel), None)
    return got if isinstance(got, dict) else {"lessons": []}


def learn(channel, video: str, title: str, found: list[dict], now: datetime) -> dict:
    """The film's findings kept as lessons: one per film and finding, its evidence brought up to date."""
    kept = read(channel)
    lessons = {(x["video"], x["code"]): x for x in kept.get("lessons", []) if x["video"] != video}  # the film's newest numbers decide
    for f in found:
        if not f.get("change"):
            continue
        key = (video, f["code"])
        old = next((x for x in kept.get("lessons", []) if (x["video"], x["code"]) == key), {})
        lessons[key] = {"video": video, "title": title, "code": f["code"], "change": f["change"], "confidence": f["confidence"],
                        "evidence": f["evidence"], "hypothesis": f["hypothesis"], "first": old.get("first", now.isoformat(timespec="seconds")),
                        "last": now.isoformat(timespec="seconds")}
    kept["lessons"] = sorted(lessons.values(), key=lambda x: x["last"], reverse=True)
    jsonio.write(_path(channel), kept)
    return kept


def brief(channel) -> str:
    """The lessons as the next film's director reads them (core.lessons); empty when there are none."""
    return lessons.brief(channel)
