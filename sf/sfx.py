"""Sound library from the Sonniss GDC bundles (royalty free, monetized YouTube allowed, no attribution; the license
only bans ML training, which we never do). Only ambience, nature and foley that fit hand-painted stories is kept.

    python -m sf.sfx build              # on the VPS, one bundle part at a time, rate-limited; resumable
    python -m sf.sfx search "night forest crickets"
"""
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from sf import jsonio, runtime

PARTS = ([f"https://downloads.sonniss.com/Sonniss.com-GDC2024-GameAudioBundle{i}of9.zip" for i in range(1, 10)]
         + [f"https://downloads.sonniss.com/Sonniss.com-GDC2023-GameAudioBundle{i}of14.zip" for i in range(1, 15)])
MAX_SECONDS = 90
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"  # the download host refuses requests without a browser UA + referer
REFERER = "https://sonniss.com/gameaudiogdc/"
AUDIO = (".wav", ".flac", ".aif", ".aiff", ".ogg")
# UCS category / sub-category codes and common abbreviations in sound-library file names
CODES = {"amb": "ambience", "ambience": "ambience", "atmos": "ambience", "atmo": "ambience", "rt": "ambience",
         "roomtone": "ambience", "wtr": "water", "watr": "water", "wthr": "weather", "anml": "animal",
         "foly": "foley", "foot": "footsteps", "fstp": "footsteps", "forst": "forest", "frst": "forest",
         "rurl": "rural", "urb": "city", "vill": "village", "mrkt": "market", "mtn": "mountain", "rivr": "river",
         "strm": "stream", "swmp": "swamp", "dsrt": "desert", "insct": "insect", "inst": "insect", "trn": "train",
         "trns": "train", "brd": "bird", "crwd": "crowd", "dsgn": "designed", "wnd": "wind", "thndr": "thunder",
         "fire": "fire", "bell": "bell", "door": "door", "wood": "wood", "clth": "cloth", "snw": "snow"}
KEEP = {"ambience", "nature", "forest", "jungle", "rain", "wind", "water", "river", "stream", "creek", "lake", "ocean",
        "sea", "wave", "waves", "shore", "beach", "harbor", "harbour", "thunder", "storm", "snow", "blizzard", "ice",
        "fire", "fireplace", "campfire", "crackle", "bird", "birds", "crickets", "cricket", "insect", "frog", "frogs",
        "owl", "wolf", "dog", "dogs", "horse", "hooves", "cat", "sheep", "cow", "chicken", "rooster", "village",
        "town", "city", "market", "crowd", "station", "train", "steam", "whistle", "bell", "bells", "temple",
        "church", "chime", "chimes", "boat", "ship", "sail", "oar", "rowing", "footsteps", "door", "creak",
        "cloth", "paper", "book", "pages", "kitchen", "tea", "cart", "carriage", "wagon", "cave", "mountain",
        "field", "meadow", "farm", "night", "morning", "dawn", "dusk", "summer", "winter", "autumn", "spring",
        "garden", "leaves", "grass", "rural", "swamp", "desert", "lantern", "candle", "clock", "magic", "shimmer",
        "heartbeat", "breath", "wooden", "rope", "well", "mill", "waterfall", "drip", "puddle", "splash"}
DROP = {"gun", "guns", "rifle", "pistol", "shotgun", "weapon", "weapons", "bullet", "explosion", "explosions",
        "laser", "scifi", "sci", "robot", "robotic", "ui", "interface", "menu", "glitch", "cyber", "spaceship",
        "alien", "zombie", "gore", "blood", "scream", "screams", "car", "cars", "engine", "motorcycle", "jet",
        "helicopter", "siren", "police", "electronic", "synth", "beep", "phone", "computer", "modern", "traffic",
        "airplane", "aircraft", "tank", "military", "war", "punch", "kick", "fight", "impact", "hit", "hits"}
STOP = {"a", "an", "the", "of", "and", "or", "in", "on", "at", "with", "by", "to", "from", "very", "some", "busy",
        "gentle", "soft", "loud", "distant", "small", "big", "old", "light", "heavy", "one", "two", "once"}
TOKEN = re.compile(r"[A-Z]{2,}(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+")


def _words(text: str) -> list[str]:
    return [w.lower() for w in TOKEN.findall(text)]


def tags(path: str) -> list[str]:
    """Words of a library file's name and folder, with UCS codes expanded and plurals also as singulars."""
    parts = Path(path.replace("\\", "/"))
    out = []
    for w in _words(parts.stem) + _words(parts.parent.name):
        for t in (w, CODES.get(w, "")):
            if t and t not in out:
                out.append(t)
            if t.endswith("s") and len(t) > 3 and t[:-1] not in out:
                out.append(t[:-1])
    return out


def keep(t: list[str]) -> bool:
    s = set(t)
    return bool(s & KEEP) and not s & DROP


def _query(text: str) -> set[str]:
    q = set()
    for w in _words(text):
        if w in STOP or len(w) < 2:
            continue
        q.add(CODES.get(w, w))
        if w.endswith("s") and len(w) > 3:
            q.add(w[:-1])
    return q


def search(index: list[dict], query: str, k: int = 12, bed: bool = False) -> list[dict]:
    """Library files ranked by word overlap with the cue; beds prefer long ambience recordings."""
    q = _query(query)
    scored = []
    for e in index:
        hit = len(q & set(e["tags"]))
        if not hit:
            continue
        score = hit + (1.0 if bed and ("ambience" in e["tags"] or e.get("dur", 0) >= 20) else 0.0)
        scored.append((score, e.get("dur", 0) if bed else -e.get("dur", 0), e))
    scored.sort(key=lambda s: (-s[0], -s[1]))
    return [e for _, _, e in scored[:k]]


def load_index() -> list[dict]:
    return jsonio.read(runtime.cfg().data_dir / "sfx" / "index.json", {"files": []})["files"]


# ---------- build (VPS) ----------

def _convert(src: Path, dst: Path) -> float | None:
    """48 kHz stereo Ogg Vorbis, at most MAX_SECONDS; returns the duration."""
    r = subprocess.run(["nice", "-n", "19", "ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", str(MAX_SECONDS),
                        "-ac", "2", "-ar", "48000", "-c:a", "libvorbis", "-q:a", "5", str(dst)], capture_output=True)
    if r.returncode or not dst.exists():
        return None
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst)],
                       capture_output=True, text=True)
    try:
        return round(float(p.stdout.strip()), 2)
    except ValueError:
        return None


def build(rate: str = "10M", parts: list[str] | None = None) -> None:
    root = runtime.cfg().data_dir / "sfx"
    (root / "lib").mkdir(parents=True, exist_ok=True)
    idx_path = root / "index.json"
    idx = jsonio.read(idx_path, {"parts_done": [], "files": []})
    for url in parts or PARTS:
        if url in idx["parts_done"]:
            continue
        z = root / "part.zip"
        print("downloading", url, flush=True)
        r = subprocess.run(["curl", "-sSfL", "--retry", "5", "--retry-delay", "30", "--limit-rate", rate, "-C", "-",
                            "-A", UA, "-e", REFERER, "-o", str(z), url])
        if r.returncode:
            print("download failed", url, r.returncode, flush=True)
            continue
        kept = 0
        tmp = root / "tmp_src"
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                if info.is_dir() or not info.filename.lower().endswith(AUDIO):
                    continue
                t = tags(info.filename)
                if not keep(t):
                    continue
                name = re.sub(r"[^A-Za-z0-9]+", "_", Path(info.filename).stem)[:80] + f"_{len(idx['files'])}.ogg"
                tmp.write_bytes(zf.read(info))
                dur = _convert(tmp, root / "lib" / name)
                if dur:
                    idx["files"].append({"file": f"lib/{name}", "tags": t, "dur": dur})
                    kept += 1
        tmp.unlink(missing_ok=True)
        z.unlink(missing_ok=True)
        idx["parts_done"].append(url)
        jsonio.write(idx_path, idx)
        print(f"kept {kept} from {url}; library has {len(idx['files'])} files", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build(*(sys.argv[2:3] or []))
    elif sys.argv[1:2] == ["search"]:
        for e in search(load_index(), " ".join(sys.argv[2:])):
            print(e["dur"], e["file"], " ".join(e["tags"][:10]))
