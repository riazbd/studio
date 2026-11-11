"""The last gate before a film can go out. Any fault here holds the production until a person looks."""
import re
import subprocess
from difflib import SequenceMatcher

from studio.core.errors import CheckFailed
from studio.providers import speech

MAX_DIFF_WORDS = 3  # "nineteen oh one" heard as "nineteen hundred and one" is a transcriber's habit; more is a fault
LOUD_LOW, LOUD_HIGH = -17.0, -13.0


def _ff() -> str:
    import imageio_ffmpeg  # only the machines that render have it
    return imageio_ffmpeg.get_ffmpeg_exe()


def _norm(s: str) -> list[str]:
    return [t for t in (re.sub(r"[^a-z0-9]", "", w.lower()) for w in s.replace("-", " ").split()) if t]


def faults(want: str, said: str) -> list[str]:
    """Differences too big to be a transcriber's habit: added passages, skipped sentences."""
    a, b = _norm(want), _norm(said)
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal" and max(i2 - i1, j2 - j1) > MAX_DIFF_WORDS:
            out.append(f"script: {' '.join(a[i1:i2])[:80]} | heard: {' '.join(b[j1:j2])[:80]}")
    return out


def _transcribe(wav) -> str:
    """The reading as the voice step's own ear hears it, numbers in digits like the script."""
    small = subprocess.run([_ff(), "-loglevel", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "wav", "-"], capture_output=True, check=True).stdout
    return speech.transcribe(small)


def reading(folder) -> int:
    bad = []
    wavs = sorted(folder.glob("*.wav"))
    for wav in wavs:
        wrong = [f"{wav.name}: {f}" for f in faults((folder / (wav.name + ".txt")).read_text(encoding="utf-8"), _transcribe(wav))]
        if wrong:
            wav.unlink()  # the voice step reads again only the pieces that are missing
        bad += wrong
    if bad:
        raise CheckFailed("the narrator misread: " + " | ".join(bad)[:600], redo="voice")
    return len(wavs)


def picture_and_sound(film) -> dict:
    err = subprocess.run([_ff(), "-hide_banner", "-i", str(film), "-af", "loudnorm=print_format=summary", "-vf", "blackdetect=d=1.0:pix_th=0.06",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"Input Integrated:\s+(-?[\d.]+) LUFS", err)
    if not m:
        raise CheckFailed("could not measure the film's loudness")
    lufs = float(m.group(1))
    if not LOUD_LOW <= lufs <= LOUD_HIGH:
        raise CheckFailed(f"loudness {lufs} LUFS is outside {LOUD_LOW} to {LOUD_HIGH}")
    starts = [float(x) for x in re.findall(r"black_start:([\d.]+)", err)]
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    length = int(duration.group(1)) * 3600 + int(duration.group(2)) * 60 + float(duration.group(3))
    black = [s for s in starts if 1.0 < s < length - 3]  # the fades at the very start and end are meant
    if black:
        raise CheckFailed(f"black screen at {black[:5]} seconds")
    return {"lufs": lufs, "seconds": round(length, 2)}


PACE = (2.5, 6.0)  # median seconds between picture changes; the fast documentary channels measure 4.1-5.0
PACE_FROM = 60  # seconds: a shorter film is too short to judge its pace


def pace(film) -> dict:
    """A film whose picture sits still for 20 s, or that changes far slower than the measured channels, goes back."""
    from studio.production import render
    got = render.measure(film)
    if got["frozen"]:
        raise CheckFailed(f"the picture holds still for 20 s or more at {got['frozen'][:3]} seconds")
    if got["median_shot"] and _length(film) >= PACE_FROM and not PACE[0] <= got["median_shot"] <= PACE[1]:
        raise CheckFailed(f"the picture changes every {got['median_shot']} s at the median; the measured channels change every 4-5 s")
    return got


def _length(film) -> float:
    import re
    err = subprocess.run([_ff(), "-hide_banner", "-i", str(film)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


FRAMES_EVERY = 2.0  # seconds between the frames a fingerprint hashes
NEAR_BITS = 6  # of 64: two frames this close are the same picture
SAME_FRAMES = 0.15  # a film whose frames match one other film's this often, near the same places, is that film again
WINDOW = 3  # frames either side of the same place in the other film (about 6 s); measured 10 Nov 2026: compared
# anywhere, two different stories matched on 24% of frames (shared grounds, maps); near the same place, 2-3%,
# while re-renders of one story matched 19-39%
SAME_ORDER = 0.80  # the same scenes in the same order, with new pictures, is a template
FLAT = 4.0  # grey levels: a frame this even (a fade, a bare page) says nothing about its film


def _dhash(px: bytes) -> int | None:
    """64 bits, one per neighbouring pair in a 9x8 grey frame: is the left one brighter. None for an even frame."""
    vals = list(px)
    mean = sum(vals) / len(vals)
    if (sum((v - mean) ** 2 for v in vals) / len(vals)) ** .5 < FLAT:
        return None
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (vals[y * 9 + x] > vals[y * 9 + x + 1])
    return bits


def fingerprint(film, plan: dict) -> dict:
    """The film as a frame every FRAMES_EVERY seconds, hashed, and its scenes' kinds in order."""
    raw = subprocess.run([_ff(), "-loglevel", "error", "-i", str(film), "-vf", f"fps=1/{FRAMES_EVERY},scale=9:8:flags=area,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    hashes = [h for h in (_dhash(raw[i:i + 72]) for i in range(0, len(raw) - 71, 72)) if h is not None]
    return {"hashes": hashes, "kinds": ",".join(str(s.get("kind", "")) for s in plan.get("shots", []))}


def _around(hashes: list[int], where: float) -> list[int]:
    """The other film's frames near the same place, by share of the film, so films of different lengths line up."""
    c = int(where * len(hashes))
    return hashes[max(0, c - WINDOW):c + WINDOW + 1]


def similar(mine: dict, others: list[tuple[str, dict]]) -> str | None:
    """Why this film is too like another, or None."""
    for name, other in others:
        theirs = other.get("hashes") or []
        if mine["hashes"] and theirs:
            near = sum(1 for i, h in enumerate(mine["hashes"]) if any(bin(h ^ x).count("1") <= NEAR_BITS for x in _around(theirs, i / len(mine["hashes"]))))
            if near / len(mine["hashes"]) > SAME_FRAMES:
                return f"too like {name}: {round(near / len(mine['hashes']) * 100)}% of its frames match"
        a, b = mine["kinds"].split(","), str(other.get("kinds", "")).split(",")
        if len(a) >= 8 and SequenceMatcher(None, a, b, autojunk=False).ratio() > SAME_ORDER:
            return f"too like {name}: the same order of scenes"
    return None


def alike(store, p, film, plan: dict) -> dict:
    """Fingerprints the film and holds it when it is too like an earlier one; a film that passes is kept for later films."""
    from studio.core import jsonio
    mine = fingerprint(film, plan)
    others = [(q.id, jsonio.read(store.workdir(q) / "fingerprint.json", {})) for q in store.all() if q.id != p.id and (store.workdir(q) / "fingerprint.json").exists()]
    why = similar(mine, others)
    if why:
        raise CheckFailed(why)
    jsonio.write(store.workdir(p) / "fingerprint.json", mine)  # kept only once passed: a held film is no film for others to be like
    return {"frames_hashed": len(mine["hashes"]), "compared_with": len(others)}


def run(store, p) -> dict:
    wd = store.workdir(p)
    film = wd / "final.mp4"
    if not film.exists():
        raise CheckFailed("the finished film is missing")
    from studio.core import jsonio
    plan = jsonio.read(wd / "shots.json", {}) or {}
    out, faults_, back = {}, [], []
    # every fault is named and the film goes back to the earliest step that made one: a misread to the voice, the sound
    # to the render, the picture to the shot plan
    for redo, measure in (("voice", lambda: {"chunks_checked": reading(wd / "audio" / "vo")}), ("render", lambda: picture_and_sound(film)),
                          ("shots", lambda: pace(film)), ("shots", lambda: alike(store, p, film, plan))):
        try:
            out.update(measure())
        except CheckFailed as e:
            why = str(e)
            faults_.append(why)
            back.append("shots" if "black" in why else e.redo or redo)
    if faults_:
        raise CheckFailed("; ".join(faults_)[:900], redo=min(back, key=("voice", "shots", "render").index))
    return out
