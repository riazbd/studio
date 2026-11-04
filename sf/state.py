"""Resumable per-video state: one JSON file per video, each finished step recorded with its result."""
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from sf import jsonio

# voice comes before motion: clip lengths are rendered to fit each beat's narration window
STEPS = ["story", "script", "cast", "keys", "voice", "motion", "music", "sound", "cut", "review", "meta",
         "upload"]


@dataclass
class Video:
    id: str
    kind: str  # "short" | "long"
    status: str = "new"  # new | working | ready | published | failed
    steps: dict[str, dict] = field(default_factory=dict)
    created: str = ""
    note: str = ""
    fails: int = 0

    @property
    def dir(self) -> str:
        return self.id


def next_step(v: Video) -> str | None:
    for s in STEPS:
        if s not in v.steps:
            return s
    return None


class VideoStore:
    def __init__(self, dir):
        self.dir = Path(dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, vid: str) -> Path:
        return self.dir / vid / "video.json"

    def workdir(self, v: Video) -> Path:
        p = self.dir / v.id
        p.mkdir(parents=True, exist_ok=True)
        return p

    def new(self, kind: str) -> Video:
        now = datetime.now(timezone.utc)
        v = Video(id=f"{now:%Y%m%d-%H%M%S}-{kind}-{uuid.uuid4().hex[:4]}", kind=kind,
                  created=now.isoformat(timespec="seconds"))
        self.save(v)
        return v

    def save(self, v: Video) -> None:
        jsonio.write(self._path(v.id), asdict(v))

    def get(self, vid: str) -> Video:
        return Video(**jsonio.read(self._path(vid), None))

    def all(self) -> list[Video]:
        return sorted((Video(**jsonio.read(p, None)) for p in self.dir.glob("*/video.json")), key=lambda v: v.created)

    def mark(self, v: Video, step: str, **result) -> None:
        v.steps[step] = result
        if v.status == "new":
            v.status = "working"
        self.save(v)
