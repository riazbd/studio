"""Everything a shot shows, fetched before any frame is drawn. A missing picture changes a shot; it never stops a film."""
import math

import numpy as np
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import commons, geo, imagery

MAX_ZOOM = 10
MIN_ZOOM = 2
W, H = 1920, 1080
FIT_W, FIT_H = 1500, 800  # room on screen for places, leaving space for their labels
MIN_BOX = 0.5  # degrees: even a single town is shown with its surroundings
SCALE_LOW = .55  # below this a plate looks fine; above SCALE_HIGH it starts to look soft
PUSH = 1.07  # the slow move inside each map shot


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


def _card(shot: dict, text: str) -> None:
    """A shot that lost its picture says its point in words instead."""
    keep = {k: shot[k] for k in ("start", "end", "words") if k in shot}
    shot.clear()
    shot.update({"kind": "question", "text": text, **keep})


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


def _photo(shot: dict, i: int, folder) -> bool:
    hit = commons.find(shot["search"])
    if not hit:
        return False
    name = f"photo_{i:03d}.jpg"
    if not commons.download(hit["title"], folder / name):
        return False
    shot.update({"image": f"assets/{name}", "credit": hit["credit"]})
    return True


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    if not plan:
        raise CheckFailed("the shot plan is missing")
    folder = wd / "assets"
    folder.mkdir(exist_ok=True)
    done = {"maps": 0, "photos": 0, "replaced": 0}
    for i, shot in enumerate(plan["shots"]):
        kind = shot["kind"]
        if kind == "map":
            if shot.get("plate") or _map(shot, i, folder):
                done["maps"] += 1
            else:
                _card(shot, shot.get("chip") or shot["places"][0])
                done["replaced"] += 1
        elif kind == "photo":
            if shot.get("image") or _photo(shot, i, folder):
                done["photos"] += 1
            else:
                _card(shot, shot.get("caption") or shot["search"])
                done["replaced"] += 1
        jsonio.write(wd / "shots.json", plan)  # a crash resumes here, downloading nothing twice
    return done
