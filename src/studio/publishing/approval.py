"""The owner's one gate: a finished video goes up privately, and only the owner's yes makes it public."""
from datetime import datetime, timezone

from studio.providers import notify, youtube


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def upload_private(store, p) -> dict:
    """The last step of a video. The id is saved before anything else can fail, so a retry never uploads twice."""
    if "upload" not in p.steps:
        wd = store.workdir(p)
        video_id = youtube.upload(store.channel, wd / "final.mp4", p.steps["package"])
        store.mark(p, "upload", video_id=video_id, at=_now())
        thumb = wd / "thumb.jpg"
        if thumb.exists():
            youtube.set_thumbnail(store.channel, video_id, thumb)
    return p.steps["upload"]


def _waiting(p) -> str:
    if p.status != "ready" or "upload" not in p.steps:
        raise ValueError(f"{p.id} is not waiting for approval (it is {p.status})")
    return p.steps["upload"]["video_id"]


def approve(store, p) -> None:
    video_id = _waiting(p)
    try:
        youtube.make_public(store.channel, video_id)
    except Exception as e:
        p.note = f"could not go public: {e}"[:300]
        store.save(p)
        raise
    p.status, p.note, p.fails = "published", "", 0
    store.mark(p, "publish", at=_now())
    notify.send(f"Published on {store.channel.name}: {p.title or p.id}\nhttps://youtu.be/{video_id}")


def reject(store, p, reason: str = "") -> None:
    """The reason stays with the video: it is what the system learns from. The files stay too."""
    video_id = _waiting(p)
    p.status, p.note = "dropped", f"rejected: {reason}"[:600]
    store.save(p)
    try:
        youtube.delete(store.channel, video_id)
    except Exception as e:  # noqa: BLE001 - it is private, so a leftover harms nothing; the owner just needs to know
        notify.send(f"Rejected {p.id}, but its private copy {video_id} is still on YouTube: {e}"[:500])
