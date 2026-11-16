"""The owner's one gate: a finished video goes up privately, and only the owner's yes makes it public."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from studio.core.errors import BudgetWait, CheckFailed, QuotaExhausted
from studio.providers import drive, notify, youtube

HD_PATIENCE = timedelta(hours=12)  # YouTube's HD usually takes minutes to a few hours; past this the owner decides


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def upload_private(store, p) -> dict:
    """The last step of a video. The id is saved before anything else can fail, so a retry never uploads twice."""
    if "upload" not in p.steps:
        wd = store.workdir(p)
        video_id = youtube.upload(store.channel, wd / "final.mp4", p.steps["package"])
        store.mark(p, "upload", video_id=video_id, at=_now(), extras={})
    finish(store, p)
    return p.steps["upload"]


def finish(store, p) -> dict:
    """The thumbnail, the exact captions and the series playlist, each done once. A spent quota leaves the rest for
    later (QuotaExhausted, a wait); a refusal is noted and not asked again. Called after the upload, while waiting for
    HD and before going public, so nothing the quota stopped is lost and nothing is done twice (9 November 2026)."""
    up = p.steps["upload"]
    done = dict(up.get("extras") or {})
    wd, video_id = store.workdir(p), up["video_id"]
    series = (p.steps.get("package") or {}).get("series")
    jobs = {"thumb": (wd / "thumb.jpg", lambda f: youtube.set_thumbnail(store.channel, video_id, f)),
            "captions": (wd / "captions.srt", lambda f: youtube.set_captions(store.channel, video_id, f, store.channel.language)),
            "playlist": (series, lambda s: _playlist(store, s, video_id))}
    try:
        for name, (what, job) in jobs.items():
            if done.get(name) or not what or (isinstance(what, Path) and not what.exists()):
                continue
            done[name] = "done" if job(what) else "refused"
    finally:
        if done != (up.get("extras") or {}):
            store.mark(p, "upload", **{**up, "extras": done})
    return done


def _now_dt() -> datetime:
    return datetime.now(timezone.utc)


def wait_for_hd(store, p) -> dict:
    """The owner is asked only once YouTube has made the HD version: published earlier, the first viewers get a blurry
    picture, and how the first hours go decides how far YouTube shows a video. The video stays private meanwhile."""
    finish(store, p)
    up = p.steps["upload"]
    st = youtube.processing(store.channel, up["video_id"])
    if st["upload"] in ("failed", "rejected", "deleted") or st["processing"] in ("failed", "terminated"):
        raise CheckFailed(f"YouTube could not process the video ({st['upload']}, {st['processing']})", redo="upload")
    if st["upload"] == "processed" and st["definition"] == "hd":
        return {"hd": True, "at": _now()}
    if _now_dt() - datetime.fromisoformat(up["at"]) > HD_PATIENCE:
        return {"hd": False, "at": _now()}
    raise BudgetWait(f"YouTube is still making the HD version ({st['upload']}, {st['definition']})")


def _playlist(store, series: str, video_id: str) -> bool:
    """A playlist YouTube will not make is no reason to stop the film; a spent quota is a wait."""
    from studio.core import jsonio
    path = store.channel.data / "playlists.json"
    try:
        known = youtube.add_to_playlist(store.channel, series, f"{store.channel.name}: {series}", video_id, jsonio.read(path, {}))
    except QuotaExhausted:
        raise
    except Exception as e:  # noqa: BLE001 - a refusal
        print("playlist not set:", e)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    jsonio.write(path, known)
    return True


def _waiting(p) -> str:
    if p.status != "ready" or "upload" not in p.steps:
        raise ValueError(f"{p.id} is not waiting for approval (it is {p.status})")
    return p.steps["upload"]["video_id"]


def approve(store, p) -> None:
    video_id = _waiting(p)
    try:
        finish(store, p)  # never public without its thumbnail
        clip = (p.steps.get("short") or {}).get("video_id")
        if clip:  # the Short first: a failure leaves both private, and the next try does both
            youtube.make_public(store.channel, clip)
        youtube.make_public(store.channel, video_id)
    except Exception as e:
        p.note = f"could not go public: {e}"[:300]
        store.save(p)
        raise
    p.status, p.note, p.fails = "published", "", 0
    store.mark(p, "publish", at=_now())
    notify.send(f"Published on {store.channel.name}: {p.title or p.id}\nhttps://youtu.be/{video_id}")
    _leave_drive(store, p)


def _leave_drive(store, p) -> None:
    """Once YouTube says the film is public, its Drive copy goes (the owner, 14 Nov 2026: "it is on YouTube anyway").
    The record of what was kept and deleted stays. A Drive that cannot delete harms nothing: the oldest-first rolling
    in keep.py deletes it later."""
    keep = p.steps.get("keep") or {}
    if not keep.get("drive"):
        return
    try:
        drive.delete(keep["drive"])
    except Exception:  # noqa: BLE001 - the film is public; a leftover copy is only space
        return
    store.mark(p, "keep", **{**keep, "drive": None, "link": "", "deleted": keep["drive"], "why": "deleted from Drive once public on YouTube"})


def reject(store, p, reason: str = "") -> None:
    """The reason stays with the video: it is what the system learns from. The files stay too."""
    video_id = _waiting(p)
    p.status, p.note = "dropped", f"rejected: {reason}"[:600]
    store.save(p)
    try:
        short = p.steps.get("short") or {}
        for vid in dict.fromkeys(filter(None, [short.get("video_id"), *(v.get("video_id") for v in short.get("videos") or []), video_id])):
            youtube.delete(store.channel, vid)
    except Exception as e:  # noqa: BLE001 - it is private, so a leftover harms nothing; the owner just needs to know
        notify.send(f"Rejected {p.id}, but its private copy {video_id} is still on YouTube: {e}"[:500])
