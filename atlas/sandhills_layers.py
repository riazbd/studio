"""Prepares every picture layer of the Sandhills film once, into data/maps/sandhills/cache. Nothing here is AI-drawn:
terrain from AWS Open Data tiles, people from 2020 Census blocks, boundaries from Census, EPA and USGS, satellite from
Copernicus Sentinel-2."""
import json
import pickle
import zipfile
from pathlib import Path

import cv2
import numpy as np
import shapefile
from pyproj import Transformer
from shapely import transform as shp_transform
from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path("C:/projects/idea/story-factory/data/maps")
RAW, SH = ROOT / "raw", ROOT / "sandhills"
NE = RAW / "ne"
CACHE = SH / "cache"
CACHE.mkdir(exist_ok=True)
MEDIA = SH / "media"
BW, BH = 3840, 2160
PROJ = "+proj=aea +lat_1=40 +lat_2=44 +lat_0=41.5 +lon_0=-99.7 +datum=WGS84"
fwd = Transformer.from_crs(4326, PROJ, always_xy=True)
inv = Transformer.from_crs(PROJ, 4326, always_xy=True)
MPP = 345.0
CX, CY = 40_000.0, 40_000.0  # Nebraska sits a little right of centre, for the labels
X0, Y1 = CX - MPP * BW / 2, CY + MPP * BH / 2


def px(x, y):
    return (np.asarray(x) - X0) / MPP, (Y1 - np.asarray(y)) / MPP


def proj_geom(g):
    def f(a):
        x, y = fwd.transform(a[:, 0], a[:, 1])
        return np.column_stack(px(x, y))
    return shp_transform(g, f)


def read_shp(zip_name, shp_name):
    d = NE / zip_name.replace(".zip", "")
    if not d.exists():
        with zipfile.ZipFile(NE / zip_name) as z:
            z.extractall(d)
    sf = shapefile.Reader(str(d / shp_name))
    names = [f[0] for f in sf.fields[1:]]
    for sr in sf.iterShapeRecords():
        yield dict(zip(names, sr.record)), shape(sr.shape.__geo_interface__)


def rings(g):
    out = []
    for p in (g.geoms if hasattr(g, "geoms") else [g]):
        if p.geom_type == "Polygon":
            out.append(np.array(p.exterior.coords)[:, :2].astype(np.float32))
    return out


def fill(g, w=BW, h=BH):
    m = np.zeros((h, w), np.uint8)
    for p in (g.geoms if hasattr(g, "geoms") else [g]):
        if p.geom_type != "Polygon":
            continue
        cv2.fillPoly(m, [np.round(np.array(r.coords)[:, :2]).astype(np.int32) for r in [p.exterior, *p.interiors]], 255, cv2.LINE_AA)
    return m


def hillshade(z, cell, az=315.0, alt=38.0, exag=1.0):
    gy, gx = np.gradient(z.astype(np.float32) * exag, cell)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    a, b = np.radians(360 - az + 90), np.radians(alt)
    return np.clip(np.sin(b) * np.cos(slope) + np.cos(b) * np.sin(slope) * np.cos(a - aspect), 0, 1)


# ---------------------------------------------------------------- the plains map
meta = np.load(SH / "terrain" / "plains_meta.npy")
Z, TX, TY = [int(v) for v in meta]
elev = np.load(SH / "terrain" / "plains.npy")
gx, gy = np.meshgrid(X0 + MPP * (np.arange(BW) + .5), Y1 - MPP * (np.arange(BH) + .5))
lon, lat = inv.transform(gx.ravel(), gy.ravel())
lon, lat = np.array(lon).reshape(BH, BW), np.array(lat).reshape(BH, BW)
n = 2 ** Z
mx = ((lon + 180) / 360 * n - TX) * 256
my = ((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n - TY) * 256
E = cv2.remap(elev, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
E = cv2.GaussianBlur(E, (0, 0), 0.8)
hs = hillshade(E, MPP, exag=6.0)
# a quiet hypsometric ramp: low green plains to high tan
t = np.clip((E - 300) / 1500, 0, 1)[..., None]
low, high = np.array([96, 128, 92], np.float32), np.array([140, 176, 196], np.float32)  # BGR
ramp = low * (1 - t) + high * t
shade = (0.45 + 0.75 * hs)[..., None]
TERRAIN = np.clip(ramp * shade, 0, 255).astype(np.uint8)
DARK = np.clip(np.array([62, 40, 28], np.float32) * (0.55 + 0.75 * hs)[..., None], 0, 255).astype(np.uint8)
del E, hs, ramp, shade, t, mx, my, lon, lat, gx, gy
cv2.imwrite(str(CACHE / "terrain.jpg"), TERRAIN, [cv2.IMWRITE_JPEG_QUALITY, 96])
cv2.imwrite(str(CACHE / "dark.jpg"), DARK, [cv2.IMWRITE_JPEG_QUALITY, 96])

states = {r["STUSPS"]: g for r, g in read_shp("cb_state.zip", "cb_2020_us_state_500k.shp")}
counties = {r["NAME"]: g for r, g in read_shp("cb_county.zip", "cb_2020_us_county_500k.shp") if r["STUSPS"] == "NE"}
hills = shape(json.loads((SH / "hills.geojson").read_text()))
vectors = {}
vectors["states"] = [r for k in ("NE", "SD", "WY", "CO", "KS", "IA", "MO", "ND", "MN", "MT", "OK") for r in rings(proj_geom(states[k]))]
vectors["nebraska"] = rings(proj_geom(states["NE"]))
hills_px = proj_geom(hills)
vectors["hills"] = rings(hills_px)
HOLE = fill(hills_px)
NEB = fill(proj_geom(states["NE"]))
cv2.imwrite(str(CACHE / "hole.png"), cv2.GaussianBlur(HOLE, (0, 0), 1.0))
cv2.imwrite(str(CACHE / "nebraska.png"), cv2.GaussianBlur(NEB, (0, 0), 1.0))

# ---------------------------------------------------------------- every person in Nebraska
b = np.load(SH / "blocks.npz")
x, y = fwd.transform(b["lon"], b["lat"])
bx, by = px(x, y)
dots = np.zeros((BH, BW), np.float32)
order = np.argsort(b["n"])
for i in order:
    r = 1.0 + 0.62 * np.sqrt(b["n"][i]) ** 0.72
    cv2.circle(dots, (int(bx[i] * 8), int(by[i] * 8)), int(min(r, 7.0) * 8), 1.0, -1, cv2.LINE_AA, 3)
dots = cv2.GaussianBlur(dots, (0, 0), 0.7)
cv2.imwrite(str(CACHE / "dots.png"), (np.clip(dots, 0, 1) * 255).astype(np.uint8))
print("dots", len(bx), "people", int(b["n"].sum()))

# ---------------------------------------------------------------- Vermont, New Hampshire, Connecticut, Cherry County, to scale


def shape_at_scale(g, tag):
    c = g.centroid
    local = Transformer.from_crs(4326, f"+proj=aea +lat_1={c.y - 2} +lat_2={c.y + 2} +lat_0={c.y} +lon_0={c.x} +datum=WGS84", always_xy=True)

    def f(a):
        xx, yy = local.transform(a[:, 0], a[:, 1])
        return np.column_stack([xx / MPP, -np.asarray(yy) / MPP])  # base pixels, centred on the shape
    vectors[tag] = [r for r in rings(shp_transform(g, f))]


pair = unary_union([states["VT"], states["NH"]])
shape_at_scale(pair, "vt_nh")
shape_at_scale(states["CT"], "ct")
shape_at_scale(counties["Cherry"], "cherry")
vectors["cherry_map"] = rings(proj_geom(counties["Cherry"]))
vectors["county_lines"] = [r for g in counties.values() for r in rings(proj_geom(g))]

# place marks, base pixels


def mark(lon_, lat_):
    xx, yy = fwd.transform(lon_, lat_)
    a, c = px(xx, yy)
    return float(a), float(c)


vectors["places"] = dict(omaha=mark(-95.94, 41.26), lincoln=mark(-96.70, 40.81), kearney=mark(-99.08, 40.70), platte=mark(-100.76, 41.13),
                         valentine=mark(-100.55, 42.87), alliance=mark(-102.87, 42.10), ellsworth=mark(-102.28, 42.06), hastings=mark(-98.39, 40.59),
                         halsey=mark(-100.27, 41.90), arthur=mark(-101.69, 41.57), mid=mark(-100.8, 42.2), cherry=mark(-101.1, 42.55), mcpherson=mark(-101.06, 41.56))
sq = np.array([(-20, 20), (20, 20), (20, -20), (-20, -20), (-20, 20)], np.float32) * 1609.34 / MPP  # 40 miles a side, then scaled below
vectors["mile"] = 1609.34 / MPP

# ---------------------------------------------------------------- the High Plains aquifer, on its own wider map
A_W, A_H = 2560, 1440
A_PROJ = "+proj=aea +lat_1=33 +lat_2=44 +lat_0=38.5 +lon_0=-101 +datum=WGS84"
afwd = Transformer.from_crs(4326, A_PROJ, always_xy=True)
ainv = Transformer.from_crs(A_PROJ, 4326, always_xy=True)
A_MPP = 1250.0
ax, ay = np.meshgrid(A_MPP * (np.arange(A_W) - A_W / 2 + .5), -A_MPP * (np.arange(A_H) - A_H / 2 + .5))
alon, alat = ainv.transform(ax.ravel(), ay.ravel())
ne2 = cv2.imread(str(RAW / "NE2_50M_SR" / "NE2_50M_SR.tif"))
sx, sy = ne2.shape[1] / 360, ne2.shape[0] / 180
rel = cv2.remap(ne2, ((np.array(alon) + 180) * sx).reshape(A_H, A_W).astype(np.float32),
                ((90 - np.array(alat)) * sy).reshape(A_H, A_W).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
del ne2
rel = (rel.mean(2, keepdims=True) * 0.42 + rel * 0.18) * np.array([0.72, 0.62, 0.56], np.float32)
cv2.imwrite(str(CACHE / "aq_base.jpg"), np.clip(rel, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])


def aproj(g):
    def f(a):
        xx, yy = afwd.transform(a[:, 0], a[:, 1])
        return np.column_stack([np.asarray(xx) / A_MPP + A_W / 2, -np.asarray(yy) / A_MPP + A_H / 2])
    return shp_transform(g, f)


aq_dir = NE / "aquifer"
if not aq_dir.exists():
    zipfile.ZipFile(NE / "aquifer.zip").extractall(aq_dir)
aq_to = Transformer.from_crs((aq_dir / "hp_bound2010.prj").read_text(), 4326, always_xy=True)
aq = []
for rec, g in read_shp("aquifer.zip", "hp_bound2010.shp"):
    aq.append(g)


def aq_ll(a):
    xx, yy = aq_to.transform(a[:, 0], a[:, 1])
    return np.column_stack([xx, yy])


aq_g = shp_transform(unary_union(aq).buffer(0), aq_ll)
A_FILL = fill(aproj(aq_g), A_W, A_H)
cv2.imwrite(str(CACHE / "aq_fill.png"), cv2.GaussianBlur(A_FILL, (0, 0), 1.0))
vectors["aq_states"] = [r for k in ("SD", "WY", "NE", "CO", "KS", "OK", "NM", "TX") for r in rings(aproj(states[k]))]
vectors["aq_hills"] = rings(aproj(hills))
amark = lambda lo, la: (float(afwd.transform(lo, la)[0] / A_MPP + A_W / 2), float(-afwd.transform(lo, la)[1] / A_MPP + A_H / 2))  # noqa: E731
vectors["aq_labels"] = dict(SD=amark(-100.3, 44.4), WY=amark(-107.5, 43), NE=amark(-99.6, 41.05), CO=amark(-105.5, 39), KS=amark(-98.5, 38.5),
                            OK=amark(-97.5, 35.5), NM=amark(-106, 34.5), TX=amark(-101.5, 33.2))

# ---------------------------------------------------------------- satellite crops (10 m a pixel, UTM 14N)
hal = cv2.imread(str(MEDIA / "halsey.tif"))
che = cv2.imread(str(MEDIA / "cherry.tif"))
cv2.imwrite(str(CACHE / "sat_ridges.jpg"), hal[0:2600, 900:5500], [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(str(CACHE / "sat_lakes.jpg"), che[6200:8800, 300:4900], [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(str(CACHE / "sat_tile.jpg"), cv2.resize(hal, (5490, 5490), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(str(CACHE / "sat_grid.jpg"), hal[3000:5600, 2400:7000], [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(str(SH / "cache" / "sat_che_prev.jpg"), cv2.resize(che, (1280, 1280), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 80])
del hal, che
with open(CACHE / "vectors.pkl", "wb") as f:
    pickle.dump(vectors, f)
print("layers ready")
