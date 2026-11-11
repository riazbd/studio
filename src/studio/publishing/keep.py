"""The last step: once YouTube has made the film, its copy goes to the owner's Drive and the bulky files leave the
server (the owner, 11 November 2026). Nothing here may stop the film: without Drive the server keeps the one copy."""
import shutil

from studio.providers import drive

BULKY = ("render",)  # the drawn parts; the film has them now


def run(store, p) -> dict:
    wd = store.workdir(p)
    for name in BULKY:
        shutil.rmtree(wd / name, ignore_errors=True)
    for clip in (wd / "assets").glob("clip*"):
        shutil.rmtree(clip, ignore_errors=True)
    film = wd / "final.mp4"
    if not film.exists():
        return {"drive": None, "why": "no film on the server"}
    try:
        saved = drive.save(film, f"{p.title or p.id}.mp4")
    except Exception as e:  # noqa: BLE001 - no sign-in, a network fault, a full Drive: the film still goes on
        return {"drive": None, "why": str(e)[:300]}
    film.unlink(missing_ok=True)
    return {"drive": saved["id"], "link": saved["link"]}
