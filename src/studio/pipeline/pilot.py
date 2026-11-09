"""A short trial of a film under the current rules, made beside the real production and never inside it: the script
(whole, so the story stays whole), then voice, pictures and render for its first minute or so. The owner watches it
before the rules are applied to whole films (the owner, 9 Nov 2026: nothing more in the old style until a pilot passes)."""
import copy
import json
import shutil
import subprocess
from pathlib import Path

from studio.core import jsonio

WPM = 175  # words a minute the narration runs at, to find where the first minute ends


class _Beside:
    """The production store as the steps see it, but every file goes to the pilot's own folder and no state is saved."""

    def __init__(self, store, out: Path):
        self._store, self.out, self.channel = store, out, store.channel

    def workdir(self, p) -> Path:
        return self.out

    def mark(self, p, step: str, **result) -> None:
        p.steps[step] = result

    def save(self, p) -> None:
        pass

    def all(self):
        return self._store.all()

    def get(self, pid):
        return self._store.get(pid)


def prefix(script: dict, seconds: float) -> dict:
    """The chapters and sentences that fill about this many seconds, ending on a whole sentence."""
    budget, out = seconds * WPM / 60, {**script, "chapters": []}
    n = 0
    for c in script["chapters"]:
        kept = []
        for s in c["sentences"]:
            if n >= budget:
                break
            kept.append(s)
            n += len(s["text"].split())
        if kept:
            out["chapters"].append({**c, "sentences": kept, "text": " ".join(s["text"] for s in kept)})
        if n >= budget:
            break
    return out


def run(store, p, seconds: float, out: Path, steps=None) -> Path:
    """Returns the pilot film. steps maps a name to its function, for tests; the real ones are used otherwise."""
    from studio.production import assets, check, render, scenes, voice
    from studio.writing import script as writer
    steps = steps or {"script": writer.run, "voice": voice.run, "shots": scenes.run, "assets": assets.run, "render": render.run}
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(store.workdir(p) / "evidence.json", out / "evidence.json")
    trial, beside = copy.deepcopy(p), _Beside(store, out)
    trial.steps = {}
    log = {}
    if not (out / "script_full.json").exists():
        log["script"] = steps["script"](beside, trial)
        shutil.copy(out / "script.json", out / "script_full.json")
    jsonio.write(out / "script.json", prefix(jsonio.read(out / "script_full.json", {}), seconds))
    for name in ("voice", "shots", "assets", "render"):
        log[name] = steps[name](beside, trial)
    film = out / "final.mp4"
    if film.exists() and steps.get("render") is render.run:
        log["pace"] = check.pace(film)
        _sheet(film, out / "sheet.jpg")
    (out / "pilot.json").write_text(json.dumps(log, indent=1, default=str), encoding="utf-8")
    return film


def _sheet(film: Path, path: Path) -> None:
    """One frame a second, ten across: every second of the pilot on one page to look at."""
    from studio.production.render import _ff
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-i", str(film), "-vf", "fps=1,scale=384:216,tile=10x7", "-frames:v", "1", str(path)], check=True)
