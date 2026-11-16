"""The last step: once YouTube has made the film, everything leaves the server, the film too. YouTube is the film's only
home (the owner, 15 and 16 Nov 2026: no copy in Drive; before that, 11 and 14 Nov, a copy went to Drive until the film was
public). The server keeps no film or its parts. Nothing here may stop the film."""
import shutil

# Everything the film was made from: the film has it now. What stays is small: the script, its sources, the record,
# the thumbnails and captions (the owner, 14 Nov 2026: the server is no place to keep films or their parts).
BULKY = ("render", "audio", "assets", "plans", "reel.html", "shots.json", "short.ass", "short.mp4")
HOME = "YouTube is the film's only home (the owner, 16 Nov 2026)"


def clear(wd) -> None:
    for name in BULKY:
        f = wd / name
        shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)


def run(store, p) -> dict:
    wd = store.workdir(p)
    clear(wd)
    (wd / "final.mp4").unlink(missing_ok=True)
    return {"drive": None, "why": HOME}
