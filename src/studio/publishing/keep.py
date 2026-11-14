"""The last step: once YouTube has made the film, its copy goes to the owner's Drive and everything leaves the server
(the owner, 11 and 14 November 2026). YouTube holds the film; Drive keeps the newest few, the oldest leaving first to make
room, and the server keeps no film at all, even when Drive fails. Nothing here may stop the film."""
import shutil

from studio.providers import drive

# Everything the film was made from: the film has it now. What stays is small: the script, its sources, the record,
# the thumbnails and captions (the owner, 14 Nov 2026: the server is no place to keep films or their parts).
BULKY = ("render", "audio", "assets", "plans", "reel.html", "shots.json", "short.ass", "short.mp4")


KEEP_FILMS = 10  # in Drive: about 7 GB of 1440p films, room left in a free 15 GB Drive for the owner's own files


def clear(wd) -> None:
    for name in BULKY:
        f = wd / name
        shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)


def run(store, p) -> dict:
    wd = store.workdir(p)
    clear(wd)
    film = wd / "final.mp4"
    if not film.exists():
        return {"drive": None, "why": "no film on the server"}
    try:
        _make_room(store, p)
        saved = drive.save(film, f"{p.title or p.id}.mp4")
    except Exception as e:  # noqa: BLE001 - no sign-in, a network fault, a full Drive: YouTube has the film
        return {"drive": None, "why": str(e)[:300]}
    finally:
        film.unlink(missing_ok=True)
    return {"drive": saved["id"], "link": saved["link"]}


def _make_room(store, p) -> None:
    """The oldest films in Drive leave until this one makes KEEP_FILMS."""
    kept = [q for q in store.all() if q.id != p.id and (q.steps.get("keep") or {}).get("drive")]
    for q in kept[:max(0, len(kept) - (KEEP_FILMS - 1))]:
        drive.delete(q.steps["keep"]["drive"])
        store.mark(q, "keep", **{**q.steps["keep"], "drive": None, "link": "", "why": "left Drive to make room; it is on YouTube"})
