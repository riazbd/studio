"""A channel is a folder: channels/<slug>/channel.toml says who it is, and the engine does the rest."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from studio.core import runtime, slots

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class ChannelError(ValueError):
    pass


@dataclass(frozen=True)
class Voice:
    name: str
    style: str  # one short constant delivery line (Gemini 3.8); empty is allowed
    models: tuple[str, ...]
    say: tuple[tuple[str, str], ...] = ()  # how the channel's hard words are said: ("Seppala", "SEP-uh-lah"); the script keeps its spelling


@dataclass(frozen=True)
class Niche:
    name: str
    queries: tuple[str, ...]
    control: bool = False  # known to be clone-filled: a bar for the others to beat, never chosen


@dataclass(frozen=True)
class Channel:
    slug: str
    name: str
    youtube_id: str
    format: str
    voice: Voice
    language: str = "en"
    active: bool = True
    category: str = "27"
    synthetic_media: bool = True
    auto_publish: bool = False  # true: a ready film goes public by itself at the daily slot; false: the owner's yes on the dashboard
    google_client: str = ""
    niches: tuple[Niche, ...] = ()  # in order of preference; the clone test picks from them
    niche: str = ""  # the niche this channel is built for; the monthly clone test then only watches it (the owner, 8 November 2026)
    audience: str = ""  # who the channel is for, in a sentence: every prompt that decides how a film looks reads it
    publish_days: tuple[str, ...] = ()  # the days films go public on (core.slots); none named: every day
    drawing: str = ""  # the channel's one drawn style, in the words every drawing is asked in (providers.drawing); empty: nothing is drawn

    @property
    def folder(self) -> Path:
        return runtime.cfg().channels_dir / self.slug

    @property
    def data(self) -> Path:
        return runtime.cfg().data_dir / "channels" / self.slug

    @property
    def token_path(self) -> Path:
        return runtime.cfg().secrets_dir / "youtube" / f"{self.slug}.json"

    @property
    def client_secret(self) -> Path:
        return runtime.cfg().secrets_dir / "google" / f"{self.google_client}.json"


def _load(path: Path) -> Channel:
    slug = path.parent.name
    if not SLUG.fullmatch(slug):
        raise ChannelError(f"{slug}: a channel folder is lowercase words joined by hyphens")
    with path.open("rb") as f:
        d = tomllib.load(f)
    try:
        c, v, p = d["channel"], d["voice"], d.get("publish", {})
        out = Channel(slug=slug, name=c["name"], youtube_id=c["youtube_id"], format=c["format"], language=c.get("language", "en"),
                       active=c.get("active", True), google_client=c.get("google_client", ""),
                       voice=Voice(v["name"], " ".join(v.get("style", "").split()), tuple(v["models"]),
                                   tuple((str(k), str(x)) for k, x in (v.get("say") or {}).items())),
                       category=str(p.get("category", "27")), synthetic_media=p.get("synthetic_media", True),
                       auto_publish=p.get("auto", False),
                       niches=tuple(Niche(n["name"], tuple(n["queries"]), n.get("control", False)) for n in d.get("niche", ())),
                       niche=c.get("niche", ""), audience=" ".join(str(c.get("audience", "")).split()),
                       drawing=" ".join(str(d.get("drawing", {}).get("style", "")).split()),
                       publish_days=tuple(str(x).casefold() for x in p.get("days", ())))
    except KeyError as e:
        raise ChannelError(f"{slug}/channel.toml is missing {e}") from e
    ch = out
    wrong = [x for x in ch.publish_days if x not in slots.DAYS]
    if wrong:
        raise ChannelError(f"{slug}: publish days {wrong} are not among {', '.join(slots.DAYS)}")
    if ch.niche and ch.niche not in [n.name for n in ch.niches if not n.control]:
        raise ChannelError(f"{slug}: niche {ch.niche!r} is not one of its candidate niches")
    return ch


def all_channels() -> list[Channel]:
    root = runtime.cfg().channels_dir
    return sorted((_load(p) for p in root.glob("*/channel.toml")), key=lambda c: c.slug)


def get(slug: str) -> Channel:
    if not SLUG.fullmatch(slug):
        raise ChannelError(f"no such channel: {slug}")
    path = runtime.cfg().channels_dir / slug / "channel.toml"
    if not path.exists():
        raise ChannelError(f"no such channel: {slug}")
    return _load(path)
