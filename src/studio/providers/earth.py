"""The countries of the world from Natural Earth (public domain), for flat infographic maps. The first maps used
satellite tiles: dark, with a dot and a name on a city; the owner could not tell what they were for (9 Nov 2026).
A drawn map shows the country itself, lit in the channel's colour, sharp at any zoom."""
import functools
import math

import numpy as np
import requests

from studio.core import runtime

URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson"
HEADERS = {"User-Agent": "Studio/2.0 (documentary maps; python-requests)"}
WORLD = 65536.0  # the world's width in map units (Web Mercator pixels at zoom 8)


def _file():
    return runtime.cfg().data_dir / "cache" / "earth" / "countries_10m.geojson"


def _load() -> dict:
    import json
    path = _file()
    if not path.exists():
        r = requests.get(URL, headers=HEADERS, timeout=300)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    return json.loads(path.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def countries() -> tuple[dict, ...]:
    """Every country with its outline. "sovereign": its own sovereign, so it is named on a map; Natural Earth types the
    Isle of Man "Country", like Denmark, and the tenth pilot named it over Northern Ireland."""
    out = []
    for f in _load()["features"]:
        g, p = f.get("geometry") or {}, f["properties"]
        polys = g.get("coordinates") or []
        polys = [polys] if g.get("type") == "Polygon" else polys
        rings = [np.asarray(r, dtype=np.float64)[:, :2] for poly in polys for r in poly if len(r) >= 3]
        if not rings:
            continue
        allp = np.concatenate(rings)
        out.append({"name": p.get("NAME") or p.get("ADMIN"), "code": p.get("ADM0_A3"), "label": (p.get("LABEL_X"), p.get("LABEL_Y")),
                    "rank": p.get("LABELRANK") or 9, "sovereign": (p.get("ADMIN") or "") == (p.get("SOVEREIGNT") or "-"), "rings": rings, "outer": [np.asarray(poly[0], dtype=np.float64)[:, :2] for poly in polys if len(poly[0]) >= 3],
                    "box": [allp[:, 0].min(), allp[:, 1].min(), allp[:, 0].max(), allp[:, 1].max()]})
    return tuple(out)


def project(lon, lat):
    """Longitude and latitude to map units; works on numbers or arrays."""
    lat = np.clip(lat, -85.0, 85.0)
    return (np.asarray(lon) + 180) / 360 * WORLD, (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * WORLD


def _inside(ring: np.ndarray, x: float, y: float) -> bool:
    xs, ys = ring[:, 0], ring[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    cross = ((ys > y) != (yj > y)) & (x < (xj - xs) * (y - ys) / np.where(yj == ys, 1e-12, yj - ys) + xs)
    return bool(np.count_nonzero(cross) % 2)


def country_at(lon: float, lat: float) -> dict | None:
    """The country a point lies in; the smallest when boxes overlap, so Lesotho is not South Africa."""
    hits = [c for c in countries() if c["box"][0] <= lon <= c["box"][2] and c["box"][1] <= lat <= c["box"][3]]
    hits.sort(key=lambda c: (c["box"][2] - c["box"][0]) * (c["box"][3] - c["box"][1]))
    for c in hits:
        if any(_inside(r, lon, lat) for r in c["outer"]):
            return c
    return None


def _thin(pts: np.ndarray, tol: float) -> np.ndarray:
    """Drops points closer than tol to the last one kept: a coastline at the detail the screen can show."""
    keep, last = [0], pts[0]
    for i in range(1, len(pts)):
        if abs(pts[i, 0] - last[0]) + abs(pts[i, 1] - last[1]) >= tol:
            keep.append(i)
            last = pts[i]
    return pts[keep]


def shapes(box: list[float], tol: float) -> list[dict]:
    """Every country reaching into box (map units: x0, y0, x1, y1) as an SVG path, cut to the box so what lies far
    off screen costs nothing to draw."""
    x0, y0, x1, y1 = box
    out = []
    for c in countries():
        w, s, e, n = c["box"]
        (cx0, cx1), (cy1, cy0) = project(np.array([w, e]), np.array([s, n]))
        if cx1 < x0 or cx0 > x1 or cy1 < y0 or cy0 > y1:
            continue
        parts = []
        for r in c["rings"]:
            x, y = project(r[:, 0], r[:, 1])
            if x.max() < x0 or x.min() > x1 or y.max() < y0 or y.min() > y1:
                continue
            pts = _thin(np.stack([np.clip(x, x0, x1), np.clip(y, y0, y1)], axis=1), tol)
            if len(pts) < 3:
                continue
            parts.append("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in pts) + "Z")
        if parts:
            out.append({"code": c["code"], "name": c["name"], "rank": c["rank"], "label": c["label"], "sovereign": c["sovereign"], "d": "".join(parts)})
    return out
