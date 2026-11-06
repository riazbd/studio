"""A channel is a folder: channels/<slug>/channel.toml says who it is, and the engine does the rest."""
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from studio.core import runtime

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class ChannelError(ValueError):
    pass


@dataclass(frozen=True)
class Voice:
    name: str
    direction: str
    models: tuple[str, ...]


@dataclass(frozen=True)
class Channel:
    slug: str
    name: str
    youtube_id: str
    format: str
    voice: Voice
    language: str = "en"
    active: bool = True
    audited: bool = False  # the Google project passed the YouTube API audit; before that uploads lock private
    publish_mode: str = "approve"  # "approve": the owner clicks; "slots": published on a schedule
    slots: tuple[tuple[int, int], ...] = field(default_factory=tuple)  # (weekday, UTC hour)
    category: str = "27"
    synthetic_media: bool = True
    google_client: str = ""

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

    @property
    def upload_url(self) -> str:
        return f"https://studio.youtube.com/channel/{self.youtube_id}/videos/upload?d=ud"


def _load(path: Path) -> Channel:
    slug = path.parent.name
    if not SLUG.fullmatch(slug):
        raise ChannelError(f"{slug}: a channel folder is lowercase words joined by hyphens")
    with path.open("rb") as f:
        d = tomllib.load(f)
    try:
        c, v, p = d["channel"], d["voice"], d.get("publish", {})
        mode = p.get("mode", "approve")
        if mode not in ("approve", "slots"):
            raise ChannelError(f"{slug}: publish.mode is 'approve' or 'slots', not {mode!r}")
        return Channel(slug=slug, name=c["name"], youtube_id=c["youtube_id"], format=c["format"], language=c.get("language", "en"),
                       active=c.get("active", True), google_client=c.get("google_client", ""),
                       voice=Voice(v["name"], " ".join(v["direction"].split()), tuple(v["models"])),
                       audited=p.get("audited", False), publish_mode=mode,
                       slots=tuple((int(a), int(b)) for a, b in p.get("slots", ())), category=str(p.get("category", "27")),
                       synthetic_media=p.get("synthetic_media", True))
    except KeyError as e:
        raise ChannelError(f"{slug}/channel.toml is missing {e}") from e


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
