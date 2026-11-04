"""Sound library from the Sonniss GDC bundles (royalty free, monetized YouTube allowed, no attribution; the license
only bans ML training, which we never do). Only ambience, nature and foley that fit hand-painted stories is kept.

    python -m sf.sfx build [n_parts]    # on the VPS: Modal processes one bundle part at a time; resumable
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
        "airplane", "aircraft", "tank", "military", "war", "punch", "kick", "fight", "impact", "hit", "hits",
        "game", "gaming", "video", "snes", "arcade", "console", "retro", "chiptune", "static", "power", "riser",
        "trailer", "designed", "dsgn", "haunted", "horror", "creepy", "scary", "crsh", "crash", "debris", "scrap",
        "cartoon", "comedy", "toon"}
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
        if set(e["tags"]) & DROP:  # filters files kept before a word joined DROP, without a rebuild
            continue
        hit = len(q & set(e["tags"]))
        if not hit:
            continue
        score = hit + (1.0 if bed and ("ambience" in e["tags"] or e.get("dur", 0) >= 20) else 0.0)
        scored.append((score, e.get("dur", 0) if bed else -e.get("dur", 0), e))
    scored.sort(key=lambda s: (-s[0], -s[1]))
    return [e for _, _, e in scored[:k]]


def load_index() -> list[dict]:
    return jsonio.read(runtime.cfg().data_dir / "sfx" / "index.json", {"files": []})["files"]


# ---------- build: each bundle part is processed in a Modal container (the download host blocks the VPS) ----------

def _convert(src: Path, dst: Path) -> float | None:
    """48 kHz stereo Ogg Vorbis, at most MAX_SECONDS; returns the duration."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", str(MAX_SECONDS), "-ac", "2", "-ar",
                        "48000", "-c:a", "libvorbis", "-q:a", "5", str(dst)], capture_output=True)
    if r.returncode or not dst.exists():
        return None
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst)],
                       capture_output=True, text=True)
    try:
        return round(float(p.stdout.strip()), 2)
    except ValueError:
        return None


def process_zip(zpath: Path, lib: Path, prefix: str, out: list[dict] | None = None, depth: int = 0) -> list[dict]:
    """Keep the story-friendly sounds of one bundle zip (and the zips inside it) as lib/<prefix>_<n>_<name>.ogg;
    returns index entries."""
    lib.mkdir(parents=True, exist_ok=True)
    out = [] if out is None else out
    tmp = lib.parent / f"{prefix}_{depth}_src.tmp"
    with zipfile.ZipFile(zpath) as zf:
        for info in zf.infolist():
            low = info.filename.lower()
            if info.is_dir():
                continue
            if low.endswith(".zip") and depth < 3:  # bundle parts hold one zip per publisher library
                inner = lib.parent / f"{prefix}_{depth}_inner.zip"
                with zf.open(info) as src, open(inner, "wb") as dst:
                    while chunk := src.read(1 << 22):
                        dst.write(chunk)
                try:
                    process_zip(inner, lib, prefix, out, depth + 1)
                except zipfile.BadZipFile:
                    pass
                inner.unlink(missing_ok=True)
                continue
            if not low.endswith(AUDIO):
                continue
            t = tags(info.filename)
            if not keep(t):
                continue
            name = f"{prefix}_{len(out)}_" + re.sub(r"[^A-Za-z0-9]+", "_", Path(info.filename).stem)[:70] + ".ogg"
            tmp.write_bytes(zf.read(info))
            dur = _convert(tmp, lib / name)
            if dur:
                out.append({"file": f"lib/{name}", "tags": t, "dur": dur})
    tmp.unlink(missing_ok=True)
    return out


def download(url: str, dest: Path) -> bool:
    r = subprocess.run(["curl", "-sSfL", "--retry", "5", "--retry-delay", "30", "-A", UA, "-e", REFERER, "-o",
                        str(dest), url])
    return r.returncode == 0


EST_PART_S = 1500  # one part: ~3 GB download, unzip and convert the kept files on 2 CPU cores


def build(parts: list[str] | None = None) -> None:
    """Drive the Modal build part by part (resumable) and keep the merged index on this machine."""
    from sf import render_local
    idx_path = runtime.cfg().data_dir / "sfx" / "index.json"
    idx = jsonio.read(idx_path, {"parts_done": [], "files": []})
    for n, url in enumerate(parts or PARTS):
        if url in idx["parts_done"]:
            continue
        entries = render_local.call("sfx_part", EST_PART_S * render_local.CPU_PER_S, render_local.CPU_PER_S,
                                    url, f"p{n:02d}")
        idx["files"] += entries
        idx["parts_done"].append(url)
        jsonio.write(idx_path, idx)
        print(f"kept {len(entries)} from {url}; library has {len(idx['files'])} files", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build(PARTS[:int(sys.argv[2])] if len(sys.argv) > 2 else None)
    elif sys.argv[1:2] == ["search"]:
        for e in search(load_index(), " ".join(sys.argv[2:])):
            print(e["dur"], e["file"], " ".join(e["tags"][:10]))
