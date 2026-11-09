"""Everything a shot shows, fetched before any frame is drawn. A missing picture changes a shot; it never stops a film."""
import io
import math
import subprocess

import numpy as np
import requests
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import commons, geo, imagery, llm, pixabay

MAX_ZOOM = 10
MIN_ZOOM = 2
W, H = 1920, 1080
FIT_W, FIT_H = 1500, 800  # room on screen for places, leaving space for their labels
MIN_BOX = 0.5  # degrees: even a single town is shown with its surroundings
SCALE_LOW = .55  # below this a plate looks fine; above SCALE_HIGH it starts to look soft
PUSH = 1.07  # the slow move inside each map shot
MAX_LOOKS = 5
MAX_BORROW = 3
CLIPS_PER_SEARCH = 30
JUDGE_MODELS = ("gemini-3.5-flash-lite",)
JUDGE = """A documentary needs a picture of: {wanted}
Does this image really show that? Answer false for anything merely related by name, for protests, fighting, injured people or identifiable people in distress, and for images with big text or logos on them.
Return JSON: {{"shows": true}} or {{"shows": false}}"""


def _box(places: list[dict]) -> list[float]:
    west = min(p["lon"] for p in places)
    east = max(p["lon"] for p in places)
    south = min(p["lat"] for p in places)
    north = max(p["lat"] for p in places)
    if len(places) == 1:
        west, south, east, north = places[0]["box"]
    pad = MIN_BOX / 2
    mid_x, mid_y = (west + east) / 2, (south + north) / 2
    if east - west < MIN_BOX:
        west, east = mid_x - pad, mid_x + pad
    if north - south < MIN_BOX:
        south, north = mid_y - pad, mid_y + pad
    return [west, south, east, north]


def view(places: list[dict]) -> dict:
    """The zoom, centre and camera scales that fit these places on screen, and the tiles that cover the screen throughout the move."""
    west, south, east, north = _box(places)
    for z in range(MAX_ZOOM, MIN_ZOOM - 1, -1):
        x0, y1 = imagery.tile_xy(west, south, z)
        x1, y0 = imagery.tile_xy(east, north, z)
        span_x, span_y = (x1 - x0) * 256, (y1 - y0) * 256
        s = min(FIT_W / max(span_x, 1), FIT_H / max(span_y, 1))
        if s >= SCALE_LOW or z == MIN_ZOOM:
            break
    s = min(s, 1.0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    s0, s1 = s, s * PUSH
    half_w, half_h = W / 2 / min(s0, s1) / 256, H / 2 / min(s0, s1) / 256
    n = 2 ** z
    tx0, tx1 = max(0, math.floor(cx - half_w)), min(n - 1, math.ceil(cx + half_w) - 1)
    ty0, ty1 = max(0, math.floor(cy - half_h)), min(n - 1, math.ceil(cy + half_h) - 1)
    return {"z": z, "cx": cx, "cy": cy, "s0": s0, "s1": s1, "x0": tx0, "y0": ty0, "x1": tx1, "y1": ty1}


def screen(v: dict, lon: float, lat: float) -> tuple[float, float]:
    x, y = imagery.tile_xy(lon, lat, v["z"])
    return 960 + (x - v["cx"]) * 256 * v["s1"], 540 + (y - v["cy"]) * 256 * v["s1"]


def _grade(im: Image.Image, z: int) -> Image.Image:
    """Done once, in advance, so nothing changes while the camera moves. Land goes quiet so labels and routes can speak."""
    a = np.asarray(im, dtype=np.float32) / 255
    lum = a.mean(axis=2, keepdims=True)
    navy = np.array([.03, .055, .095], dtype=np.float32)
    if z <= imagery.BLUE_MARBLE_UP_TO:
        a = lum + (a - lum) * .84
        a = np.clip(a, 0, 1) ** 1.3 * .72
        sea = np.clip((a[..., 2:3] - a[..., 0:1]) * 7, 0, 1)
        a = a * (1 - sea * .82) + navy * sea * .82
    else:
        a = lum + (a - lum) * .74
        a = np.clip(a, 0, 1) ** 1.42 * .60
        dark = 1 - np.clip(lum * 3.2, 0, 1)
        a = a * (1 - dark * .5) + navy * dark * .5
        a = a * (1 + (1 - dark) * np.array([.07, -.02, -.02], dtype=np.float32))
    return Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8))


FOOTAGE_JUDGE = """A documentary about {place} needs a video shot of: {wanted}
Does this frame show that, in a place that could be {place}? Answer false if it shows another country's or city's
landmarks or skyline, if it is a generic object or office scene that says nothing about the subject, if it shows protests,
fighting, injured people or identifiable people in distress, or if it has big text or logos on it.
Return JSON: {{"shows": true}} or {{"shows": false}}"""
PORTRAIT_JUDGE = """A documentary needs a photograph of the person {wanted}. Is this a clear photograph of one person who
could be them (not a crowd, a building, a document or someone else's portrait)?
Return JSON: {{"shows": true}} or {{"shows": false}}"""


def _map(shot: dict, i: int, folder) -> bool:
    found = {n: geo.locate(n) for n in shot["places"]}
    places = [{"name": n, **f} for n, f in found.items() if f]
    if not places:
        return False
    route = shot.get("route") or []
    line = None
    if len(route) == 2:
        a, b = geo.locate(route[0]), geo.locate(route[1])
        if a and b:
            line = geo.sea_route(a, b)
    v = view(places + ([{"lon": x, "lat": y} for x, y in line] if line else []))
    im, credit = imagery.stitch(v["z"], v["x0"], v["y0"], v["x1"], v["y1"])
    name = f"plate_{i:03d}.jpg"
    _grade(im, v["z"]).save(folder / name, quality=92)
    shot.update({"plate": f"assets/{name}", "view": v, "credit": credit, "labels": [{"name": p["name"], "lon": p["lon"], "lat": p["lat"]} for p in places]})
    if line:
        shot["route_line"] = line
    return True


def _shows(path, wanted: str, prompt: str = None) -> bool:
    """A name match brought back a tram for "Yellow Fleet", so a model looks at every picture before the film uses it."""
    res = llm.complete((prompt or JUDGE).format(wanted=wanted), json_schema={}, image_paths=[path], temperature=0.0, models=JUDGE_MODELS)
    return isinstance(res, dict) and res.get("shows") is True


def _photo(shot: dict, i: int, folder) -> bool:
    name = f"photo_{i:03d}.jpg"
    for hit in commons.find_all(shot["search"])[:MAX_LOOKS]:
        if commons.download(hit["title"], folder / name) and _shows(folder / name, f'{shot["search"]}. {shot.get("caption", "")}'):
            shot.update({"image": f"assets/{name}", "credit": hit["credit"]})
            return True
    (folder / name).unlink(missing_ok=True)
    return False


def _archive(shot: dict, i: int, folder, portrait: bool = False) -> bool:
    """A real photograph of this person, building or place, freely licensed, that a model has looked at."""
    name = f"{'portrait' if portrait else 'archive'}_{i:03d}.jpg"
    wanted = shot.get("entity") or shot.get("search", "")
    for hit in commons.find_all(shot.get("search") or wanted, portrait=portrait)[:MAX_LOOKS]:
        if commons.download(hit["title"], folder / name) and _shows(folder / name, wanted, PORTRAIT_JUDGE if portrait else None):
            shot.update({"image": f"assets/{name}", "credit": hit["credit"], "name": shot.get("entity", "")})
            return True
    (folder / name).unlink(missing_ok=True)
    return False


def instead(shot: dict) -> dict:
    """What a shot with no picture of its subject becomes: a map of its place, or a named card. Never someone else's stock."""
    keep = {k: shot[k] for k in ("start", "end", "overlays", "words", "dissolve") if k in shot}
    if shot.get("place"):
        return {**keep, "kind": "map", "places": [shot["place"]]}
    label = {"type": "label", "text": shot.get("entity") or shot.get("search", ""), "at": shot.get("start", 0) + 0.2, "style": "name", "place": "tl"}
    return {**keep, "kind": "paper", "overlays": [label, *keep.get("overlays", [])]}


def _fetch_image(url: str, path) -> bool:
    try:
        r = requests.get(url, headers=pixabay.HEADERS, timeout=45)
        if r.status_code != 200:
            return False
        Image.open(io.BytesIO(r.content)).convert("RGB").save(path, quality=85)
        return True
    except (requests.RequestException, OSError):
        return False


def _fetch_clip(clip: dict, folder, seconds: float) -> int:
    """The clip as still frames, because a browser can't be trusted to land on an exact video frame. Returns how many."""
    import imageio_ffmpeg  # only the machines that render have it

    source = folder.parent / "clip.mp4"
    with requests.get(clip["url"], headers=pixabay.HEADERS, timeout=180, stream=True) as r:
        r.raise_for_status()
        with open(source, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    folder.mkdir(exist_ok=True)
    limit = min(clip["seconds"], seconds + 1)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-t", str(limit), "-i", str(source), "-an",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30", "-q:v", "4", str(folder / "%05d.jpg")], check=True)
    source.unlink()
    return len(list(folder.glob("*.jpg")))


def _clips(search: str) -> list[dict]:
    try:
        return pixabay.search(search, per_page=CLIPS_PER_SEARCH)
    except pixabay.PixabayError:
        return []


def _footage(shot: dict, i: int, folder, used: set, others: list[str] = ()) -> bool:
    """This shot's own search only. Borrowing the film's other searches put a coffee mug on screen for a minute in a
    story about the pound (9 Nov 2026); a shot with nothing on its subject becomes a map or a named card instead."""
    look = folder / f"look_{i:03d}.jpg"
    if _try_clips(shot, i, folder, used, look, shot["search"]):
        return True
    look.unlink(missing_ok=True)
    return False


def _try_clips(shot: dict, i: int, folder, used: set, look, search: str) -> bool:
    need = shot["end"] - shot["start"]  # a shorter clip would freeze on its last frame
    for clip in [c for c in _clips(search) if c["width"] > c.get("height", 0) and c["id"] not in used and c.get("seconds", 0) >= need][:MAX_LOOKS]:
        if not _fetch_image(clip["thumb"], look) or not _shows(look, search, FOOTAGE_JUDGE.replace("{place}", shot.get("place") or "the story's country")):
            continue
        where = folder / f"clip_{i:03d}"
        try:
            count = _fetch_clip(clip, where, shot["end"] - shot["start"])
        except (requests.RequestException, subprocess.CalledProcessError, OSError):
            continue
        used.add(clip["id"])
        shot.update({"clip": f"assets/clip_{i:03d}", "clip_frames": count, "clip_id": clip["id"], "clip_author": clip["author"]})
        look.unlink(missing_ok=True)
        return True
    return False


def close_gaps(shots: list[dict]) -> list[dict]:
    """A shot that found no picture gives its time to the shot before it, or to the next when it was first. Search words never reach the screen."""
    kept = []
    pending = None
    for s in shots:
        if s.get("gone"):
            if kept:
                kept[-1]["end"] = s["end"]
            elif pending is None:
                pending = s["start"]
            continue
        if pending is not None:
            s["start"], pending = pending, None
        kept.append(s)
    return kept


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    if not plan:
        raise CheckFailed("the shot plan is missing")
    folder = wd / "assets"
    folder.mkdir(exist_ok=True)
    done = {"maps": 0, "photos": 0, "footage": 0, "replaced": 0}
    used = {s["clip_id"] for s in plan["shots"] if s.get("clip_id")}
    others = list(dict.fromkeys(s["search"] for s in plan["shots"] if s["kind"] == "footage"))
    for i, shot in enumerate(plan["shots"]):
        if shot.get("gone"):
            continue
        kind = shot["kind"]
        if kind == "map":
            ok = bool(shot.get("plate")) or _map(shot, i, folder)
            done["maps"] += ok
        elif kind == "photo":
            ok = bool(shot.get("image")) or _photo(shot, i, folder)
            done["photos"] += ok
        elif kind == "footage":
            ok = bool(shot.get("clip")) or _footage(shot, i, folder, used, others)
            done["footage"] += ok
        elif kind in ("archive", "portrait"):
            ok = bool(shot.get("image")) or _archive(shot, i, folder, portrait=kind == "portrait")
            done["photos"] += ok
        else:
            ok = True
        if not ok and kind in ("archive", "portrait", "footage"):
            plan["shots"][i] = shot = instead(shot)
            ok = shot["kind"] == "paper" or _map(shot, i, folder)
            if not ok:
                plan["shots"][i] = shot = instead({k: v for k, v in shot.items() if k != "place"})
                ok = True
            done["replaced"] += 1
        if not ok:
            shot["gone"] = True
            done["replaced"] += 1
        jsonio.write(wd / "shots.json", plan)  # a crash resumes here, downloading nothing twice
    plan["shots"] = close_gaps(plan["shots"])
    if not plan["shots"]:
        raise CheckFailed("no shot found a picture")
    jsonio.write(wd / "shots.json", plan)
    return done
