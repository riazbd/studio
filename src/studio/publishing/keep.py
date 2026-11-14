"""The last step: once YouTube has made the film, its copy goes to the owner's Drive and the bulky files leave the
server (the owner, 11 November 2026). Nothing here may stop the film: without Drive the server keeps the one copy."""
import shutil

from studio.providers import drive

# Everything the film was made from: the film has it now. What stays is small: the script, its sources, the record,
# the thumbnails and captions (the owner, 14 Nov 2026: the server is no place to keep films or their parts).
BULKY = ("render", "audio", "assets", "plans", "reel.html", "shots.json", "short.ass", "short.mp4")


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
        saved = drive.save(film, f"{p.title or p.id}.mp4")
    except Exception as e:  # noqa: BLE001 - no sign-in, a network fault, a full Drive: the film still goes on
        return {"drive": None, "why": str(e)[:300]}
    film.unlink(missing_ok=True)
    return {"drive": saved["id"], "link": saved["link"]}
