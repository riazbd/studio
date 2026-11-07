"""Pictures of the Earth, whole tiles at a time, kept on disk so no film downloads the same ground twice.
NASA's Blue Marble is seamless at continental scale; Sentinel-2 cloudless (EOX 2016) is sharper close up but shows blocks when far out, as the first sample proved."""
import io
import math
import time

import requests
from PIL import Image

from studio.core import runtime

BLUE_MARBLE = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/2004-08-01/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg"
SENTINEL = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"
BLUE_MARBLE_UP_TO = 7  # zoom; beyond this the seamless source runs out of detail
HEADERS = {"User-Agent": "Studio/2.0 (documentary maps; python-requests)"}
TRIES = 6
TILE = 256


def source(z: int) -> dict:
    if z <= BLUE_MARBLE_UP_TO:
        return {"name": "blue", "url": BLUE_MARBLE, "credit": "NASA Blue Marble"}
    return {"name": "sentinel", "url": SENTINEL, "credit": "Sentinel-2 cloudless by EOX"}


def tile_xy(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    lat = max(-85.0, min(85.0, lat))
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def _tile(src: dict, z: int, x: int, y: int) -> Image.Image:
    path = runtime.cfg().data_dir / "cache" / "tiles" / src["name"] / str(z) / str(x) / f"{y}.jpg"
    if path.exists():
        return Image.open(path).convert("RGB")
    last = None
    for attempt in range(TRIES):
        try:
            r = requests.get(src["url"].format(z=z, x=x, y=y), headers=HEADERS, timeout=60)
            r.raise_for_status()
            im = Image.open(io.BytesIO(r.content)).convert("RGB")
            path.parent.mkdir(parents=True, exist_ok=True)
            im.save(path, quality=92)
            return im
        except (requests.RequestException, OSError) as e:
            last = e
            time.sleep(2 + attempt * 3)
    raise OSError(f"tile {z}/{x}/{y} from {src['name']}: {last}")


def stitch(z: int, x0: int, y0: int, x1: int, y1: int) -> tuple[Image.Image, str]:
    """The rectangle of tiles as one picture, and who to credit."""
    src = source(z)
    out = Image.new("RGB", ((x1 - x0 + 1) * TILE, (y1 - y0 + 1) * TILE))
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            out.paste(_tile(src, z, x, y), ((x - x0) * TILE, (y - y0) * TILE))
    return out, src["credit"]
