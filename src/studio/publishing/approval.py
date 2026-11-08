"""The owner's one gate: a finished video goes up privately, and only the owner's yes makes it public."""
from datetime import datetime, timedelta, timezone

from studio.core.errors import BudgetWait, CheckFailed
from studio.providers import notify, youtube

HD_PATIENCE = timedelta(hours=12)  # YouTube's HD usually takes minutes to a few hours; past this the owner decides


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
        subs = wd / "captions.srt"
        if subs.exists():
            youtube.set_captions(store.channel, video_id, subs, store.channel.language)
        series = p.steps["package"].get("series")
        if series:
            _playlist(store, series, video_id)
    return p.steps["upload"]


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def wait_for_hd(store, p) -> dict:
    """The owner is asked only once YouTube has made the HD version: published earlier, the first viewers get a blurry
    picture, and how the first hours go decides how far YouTube shows a video. The video stays private meanwhile."""
    up = p.steps["upload"]
    st = youtube.processing(store.channel, up["video_id"])
    if st["upload"] in ("failed", "rejected", "deleted") or st["processing"] in ("failed", "terminated"):
        raise CheckFailed(f"YouTube could not process the video ({st['upload']}, {st['processing']})")
    if st["upload"] == "processed" and st["definition"] == "hd":
        return {"hd": True, "at": _now()}
    if _now_dt() - datetime.fromisoformat(up["at"]) > HD_PATIENCE:
        return {"hd": False, "at": _now()}
    raise BudgetWait(f"YouTube is still making the HD version ({st['upload']}, {st['definition']})")


def _playlist(store, series: str, video_id: str) -> None:
    """Best effort: a playlist that could not be made is no reason to stop the film."""
    from studio.core import jsonio
    path = store.channel.data / "playlists.json"
    try:
        known = youtube.add_to_playlist(store.channel, series, f"{store.channel.name}: {series}", video_id, jsonio.read(path, {}))
        path.parent.mkdir(parents=True, exist_ok=True)
        jsonio.write(path, known)
    except Exception as e:  # noqa: BLE001 - quota or a refusal
        print("playlist not set:", e)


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
