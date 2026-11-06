"""Elevation mosaics from the AWS Open Data terrain tiles, projected to the film's Albers map. Saves metres as float32 npy."""
import io
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from PIL import Image

OUT = Path("C:/projects/idea/story-factory/data/maps/sandhills/terrain")
OUT.mkdir(parents=True, exist_ok=True)
URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def tile(z, lon, lat):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def one(a):
    z, x, y = a
    p = OUT / f"t{z}_{x}_{y}.png"
    if not p.exists():
        r = requests.get(URL.format(z=z, x=x, y=y), timeout=120)
        r.raise_for_status()
        p.write_bytes(r.content)
    im = np.asarray(Image.open(io.BytesIO(p.read_bytes())).convert("RGB"), np.float32)
    return x, y, im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768


def mosaic(name, z, west, south, east, north):
    x0, y0 = tile(z, west, north)
    x1, y1 = tile(z, east, south)
    xs, ys = range(int(x0), int(x1) + 1), range(int(y0), int(y1) + 1)
    print(name, "tiles", len(xs) * len(ys), flush=True)
    jobs = [(z, x, y) for y in ys for x in xs]
    h = np.zeros((len(ys) * 256, len(xs) * 256), np.float32)
    with ThreadPoolExecutor(8) as ex:
        for x, y, e in ex.map(one, jobs):
            h[(y - ys[0]) * 256:(y - ys[0] + 1) * 256, (x - xs[0]) * 256:(x - xs[0] + 1) * 256] = e
    np.save(OUT / f"{name}.npy", h)
    np.save(OUT / f"{name}_meta.npy", np.array([z, xs[0], ys[0]]))
    print(name, h.shape, "elev", h.min(), h.max(), flush=True)


mosaic("plains", 8, -109.5, 37.0, -89.5, 46.5)  # Nebraska and its neighbours, about 300 m a pixel
for f in OUT.glob("t*.png"):
    f.unlink()
