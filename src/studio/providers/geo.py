"""Where a place is (OpenStreetMap's search) and how to get there by sea. Answers are kept: the search asks for one request a second and places do not move."""
import time

import requests

from studio.core import jsonio, runtime

SEARCH = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "Studio/2.0 (documentary maps; python-requests)"}
WAIT = 1.1


def _cache():
    return runtime.cfg().data_dir / "cache" / "places.json"


def locate(place: str) -> dict | None:
    """{"lon", "lat", "box": [west, south, east, north]} or None when nothing is found. A network failure also means None: a shot falls back, a film doesn't stop."""
    cached = jsonio.read(_cache(), {})
    if place in cached:
        return cached[place]
    time.sleep(WAIT)
    try:
        r = requests.get(SEARCH, params={"q": place, "format": "jsonv2", "limit": 1, "accept-language": "en"}, headers=HEADERS, timeout=30)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    hits = r.json()
    out = None
    if hits:
        h = hits[0]
        south, north, west, east = (float(x) for x in h["boundingbox"])
        out = {"lon": float(h["lon"]), "lat": float(h["lat"]), "box": [west, south, east, north]}
    _cache().parent.mkdir(parents=True, exist_ok=True)
    jsonio.write(_cache(), {**cached, place: out})
    return out


def sea_route(start: dict, end: dict) -> list[list[float]]:
    """The shipping lanes between two places, or a straight line when they can't be joined by sea."""
    line = [[start["lon"], start["lat"]], [end["lon"], end["lat"]]]
    try:
        import searoute

        return searoute.searoute(line[0], line[1]).geometry.coordinates or line
    except Exception:  # noqa: BLE001  # the library raises many kinds when two places have no lane between them
        return line
