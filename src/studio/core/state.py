"""One video's resumable state: a JSON file per production, with each finished step recorded with its result.

A production can only be created from a scored topic, so a video can never start from a hand-picked idea."""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from studio.core import jsonio
from studio.core.channel import SLUG, Channel

# ready: uploaded privately and waiting for the owner's approval
STATUSES = ("draft", "working", "held", "ready", "published", "dropped")


@dataclass
class Production:
    id: str
    channel: str
    format: str
    topic: dict = field(default_factory=dict)
    title: str = ""
    status: str = "draft"
    steps: dict[str, dict] = field(default_factory=dict)
    created: str = ""
    note: str = ""
    fails: int = 0
    retry_after: str = ""


def next_step(p: Production, order: list[str]) -> str | None:
    for s in order:
        if s not in p.steps:
            return s
    return None


def _is_scored(topic) -> bool:
    if not isinstance(topic, dict):
        return False
    score, why = topic.get("score"), topic.get("why")
    return isinstance(score, (int, float)) and not isinstance(score, bool) and isinstance(why, str) and bool(why.strip())


class ProductionStore:
    """The productions of one channel, under data/channels/<slug>/productions/<id>/."""

    def __init__(self, channel: Channel):
        self.channel = channel
        self.dir = channel.data / "productions"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, pid: str) -> Path:
        return self.dir / pid / "state.json"

    def workdir(self, p: Production | str) -> Path:
        pid = p if isinstance(p, str) else p.id
        if not SLUG.fullmatch(pid):
            raise ValueError(f"bad production id: {pid}")
        d = self.dir / pid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def create(self, pid: str, topic: dict, title: str = "") -> Production:
        if not SLUG.fullmatch(pid):
            raise ValueError(f"bad production id: {pid}")
        if not _is_scored(topic):
            raise ValueError(f"{pid}: a production needs a scored topic with a reason")
        p = Production(id=pid, channel=self.channel.slug, format=self.channel.format, topic=topic, title=title,
                       created=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.save(p)
        return p

    def save(self, p: Production) -> None:
        if p.status not in STATUSES:
            raise ValueError(f"bad status: {p.status}")
        self.workdir(p)
        jsonio.write(self._path(p.id), asdict(p))

    def exists(self, pid: str) -> bool:
        return SLUG.fullmatch(pid) is not None and self._path(pid).exists()

    def get(self, pid: str) -> Production:
        if not self.exists(pid):
            raise KeyError(pid)
        return Production(**jsonio.read(self._path(pid), None))

    def all(self) -> list[Production]:
        return sorted((Production(**jsonio.read(f, None)) for f in self.dir.glob("*/state.json")), key=lambda p: (p.created, p.id))

    def retry(self, p: Production) -> None:
        """A held film goes back to work from the step it stopped at; what it already made is kept."""
        if p.status != "held":
            raise ValueError(f"{p.id} is {p.status}, not held")
        p.status, p.note, p.fails, p.retry_after = "working", "", 0, ""
        self.save(p)

    def mark(self, p: Production, step: str, **result) -> None:
        p.steps[step] = result
        if p.status == "draft":
            p.status = "working"
        self.save(p)
