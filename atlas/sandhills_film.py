"""The Sandhills film. Every shot is timed to a phrase of the narration.
python atlas/sandhills_film.py frames 12 60 200   stills at those seconds
python atlas/sandhills_film.py render             the whole film, four parallel segments"""
import json
import pickle
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("C:/projects/idea/story-factory/data/maps")
SH = ROOT / "sandhills"
C, M, A, OUT = SH / "cache", SH / "media", SH / "audio", SH / "out"
OUT.mkdir(exist_ok=True)
W, H, FPS, LEAD, TAIL, XF = 1920, 1080, 30, 0.7, 20.0, 0.7
BW, BH = 3840, 2160
BOLD, MED = str(ROOT / "raw" / "barlow.ttf"), str(ROOT / "raw" / "barlow-r.ttf")
AMBER = (64, 183, 244)
INK = (38, 24, 16)
SNOW = (240, 243, 247)
WATER = (214, 150, 74)
FF = imageio_ffmpeg.get_ffmpeg_exe()
cv2.setNumThreads(2)

# ------------------------------------------------------------ the narrator drives every cue
_w = json.loads((A / "words.json").read_text())
TOK = [re.sub(r"[^a-z0-9]", "", w["word"].lower()) for w in _w["words"]]
START = [w["start"] for w in _w["words"]]
SECONDS = _w["seconds"] + LEAD + TAIL
PHRASES = [
    ("every_person", "this is every person"), ("omaha", "theres omaha"), ("lincoln", "theres lincoln"), ("platte", "a long string of towns"),
    ("look_up", "but look up here"), ("hole", "theres a hole"), ("quarter", "it covers more than"), ("vermont", "its bigger than vermont"),
    ("two_million", "those two states"), ("twenty_six", "this place has"), ("alaska", "thats fewer people"), ("wrong", "so whats wrong"),
    ("valentine", "valentine right in"), ("mountains", "there arent any"), ("aquifer", "and it sits on top"), ("barons", "for more than a hundred"),
    ("same", "they all ran"), ("under", "and its right under"),
    ("road", "from the road"), ("space", "but from space"), ("dunes", "these are sand dunes"), ("largest", "the nebraska sandhills are"),
    ("fifteen", "most of these dunes"), ("still", "and they havent"), ("drought", "about a thousand years ago"), ("swirling", "university of nebraska scientists"),
    ("rain_back", "then the rain"), ("secret", "thats the secret"),
    ("strange", "and heres the strange"), ("soaks", "rain doesnt run"), ("high_plains", "a vast underground"), ("average", "across the whole aquifer"),
    ("southern", "under southern cherry"), ("low_spots", "in the low spots"), ("orbit", "so from orbit"), ("free_land", "free land endless"),
    ("first", "the first ones"), ("richards", "bartlett richards ran"), ("fence", "in nineteen oh one"), ("public", "much of it"), ("widows", "to hold on"),
    ("indicted", "in nineteen oh five"), ("sentence", "their sentence"), ("amused", "the roosevelt administration"), ("second", "a second trial"),
    ("died", "bartlett richards died"), ("won", "the government had won"),
    ("congress", "congress already"), ("normal", "a normal homestead"), ("kinkaid_claim", "a kinkaid claim"), ("line", "four hundred people"),
    ("patents", "between nineteen ten"), ("mcpherson_grew", "mcpherson county grew"), ("built", "they built their"), ("moment", "for a moment"),
    ("not_farm", "but a square mile"), ("crops", "crops failed"), ("cattle", "and a square mile wasnt"), ("stockmen", "by nineteen fourteen"),
    ("left", "and the people left"), ("arthur_fall", "arthur county"), ("cherry_fall", "cherry county nearly"),
    ("strangest", "the strangest attempt"), ("roosevelt", "in nineteen oh two"), ("planted", "then people planted"), ("see_it", "you can still see"),
    ("twenty_k", "nearly twenty thousand"), ("small", "its still there"), ("ranger", "even the ranger"),
    ("work", "so what did work"), ("connecticut", "cherry county is bigger"), ("cows", "it also has"), ("towns", "the towns are tiny"), ("church", "arthur a county seat"),
    ("deal", "and thats the deal"),
    ("saved", "that turned out"), ("half", "across the great plains"), ("never", "here most of"), ("intact", "the university of nebraska calls"),
    ("everyone", "everyone who tried"), ("not_hole", "so that empty spot"), ("let_go", "a thousand years ago"), ("quote", "if these conditions"), ("for_now", "for now it rains"),
]
# Cues are phrases of the script. The script is aligned to what whisper heard, so a year it wrote in digits
# or a word it misheard only blurs the timing locally.
SCRIPT = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in (A / "script.txt").read_text(encoding="utf-8").replace("-", " ").split()]
SCRIPT = [w for w in SCRIPT if w]
HEARD = [re.sub(r"[^a-z0-9]", "", w["word"].replace("-", " ").lower()) for w in _w["words"]]
_a = np.array([(m.a + k, START[m.b + k]) for m in SequenceMatcher(None, SCRIPT, HEARD, autojunk=False).get_matching_blocks() for k in range(m.size)], np.float64)
T = {}
_i = 0
for name, phrase in PHRASES:
    want = re.sub(r"[^a-z0-9 ]", "", phrase).split()
    for i in range(_i, len(SCRIPT) - len(want) + 1):
        if SCRIPT[i:i + len(want)] == want:
            T[name] = float(np.interp(i, _a[:, 0], _a[:, 1])) + LEAD
            _i = i + 1
            break
    else:
        raise SystemExit(f"cue not in script: {name} '{phrase}' after {SCRIPT[_i:_i + 12]}")
T["end_voice"] = _w["seconds"] + LEAD


def ease(x):
    x = np.clip(x, 0, 1)
    return float(x * x * (3 - 2 * x))


def rise(t, at, d=0.4):
    return ease((t - at) / d)


def between(t, a, b, d=0.4):
    return rise(t, a, d) * (1 - rise(t, b - d, d))


# ------------------------------------------------------------ type
_spr = {}


def sprite(text, size, font=BOLD, color=SNOW, halo=None):
    key = (text, size, font, color)
    if key not in _spr:
        f = ImageFont.truetype(font, size)
        halo = max(2, min(5, size // 18)) if halo is None else halo
        l, t0, r0, b = f.getbbox(text, stroke_width=halo)
        im = Image.new("RGBA", (r0 - l + 8, b - t0 + 8), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((4 - l, 4 - t0), text, font=f, fill=color[::-1] + (255,), stroke_width=halo, stroke_fill=(16, 22, 34, 225))
        a = np.asarray(im).astype(np.float32)
        _spr[key] = (a[..., 2::-1], a[..., 3:] / 255)
    return _spr[key]


def put(fr, spr, x, y, alpha=1.0, anchor="center"):
    if alpha <= 0.004:
        return fr
    rgb, a = spr
    h, w = a.shape[:2]
    x = int(x - (w / 2 if anchor == "center" else 0 if anchor == "left" else w))
    y = int(y - h / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return fr
    ra, rg = a[y0 - y:y1 - y, x0 - x:x1 - x] * alpha, rgb[y0 - y:y1 - y, x0 - x:x1 - x]
    roi = fr[y0:y1, x0:x1].astype(np.float32)
    fr[y0:y1, x0:x1] = (roi * (1 - ra) + rg * ra).astype(np.uint8)
    return fr


def text(fr, s, x, y, a=1.0, size=64, font=BOLD, color=SNOW, anchor="center"):
    return put(fr, sprite(s, size, font, color), x, y, a, anchor)


def source(fr, s, a=1.0):
    if a <= 0.004:
        return fr
    spr = sprite(s, 25, MED, (226, 230, 240), 0)
    w = spr[1].shape[1]
    ov = fr.copy()
    cv2.rectangle(ov, (32, H - 58), (56 + w, H - 18), INK, -1, cv2.LINE_AA)
    fr = cv2.addWeighted(ov, 0.72 * a, fr, 1 - 0.72 * a, 0)
    return put(fr, spr, 44, H - 38, a, "left")


GRAD_B = (np.clip((np.linspace(0, 1, H, dtype=np.float32) - 0.52) / 0.48, 0, 1) ** 1.3)[:, None, None]
GRAD_T = (np.clip(1 - np.linspace(0, 1, H, dtype=np.float32) / 0.42, 0, 1) ** 1.3)[:, None, None]


def shade(fr, grad, a):
    if a <= 0:
        return fr
    k = grad * a
    return (fr * (1 - k) + np.array(INK, np.float32) * k).astype(np.uint8)


def dim(fr, a):
    return (fr.astype(np.float32) * (1 - a) + np.array(INK, np.float32) * a).astype(np.uint8)


# ------------------------------------------------------------ pictures
_img = {}


def img(name, flags=cv2.IMREAD_COLOR):
    if name not in _img:
        p = C / name
        a = cv2.imdecode(np.fromfile(str(p), np.uint8), flags)
        if a is None:
            raise SystemExit(f"cannot read {p}")
        _img[name] = a
    return _img[name]


def photo(name, crop=(0, 0, 1, 1)):
    key = ("photo", name, crop)
    if key not in _img:
        a = cv2.imdecode(np.fromfile(str(M / name), np.uint8), cv2.IMREAD_COLOR)
        h, w = a.shape[:2]
        a = a[int(h * crop[1]):int(h * crop[3]), int(w * crop[0]):int(w * crop[2])]
        h, w = a.shape[:2]
        s = max(2400 / w, 1350 / h)
        _img[key] = cv2.resize(a, (round(w * s), round(h * s)), interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    return _img[key]


def view(src, z, cx, cy, flags=cv2.INTER_LINEAR):
    """z = output pixels per source pixel. Never leaves the picture."""
    h, w = src.shape[:2]
    z = max(z, W / w, H / h)
    hw, hh = W / 2 / z, H / 2 / z
    cx, cy = min(max(cx, hw), w - hw), min(max(cy, hh), h - hh)
    m = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])
    return cv2.warpAffine(src, m, (W, H), flags=flags), m


def path(t, keys):
    """keys: (time, a, b, c...). Eased between neighbours."""
    if t <= keys[0][0]:
        return keys[0][1:]
    for k0, k1 in zip(keys, keys[1:]):
        if t <= k1[0]:
            e = ease((t - k0[0]) / max(1e-3, k1[0] - k0[0]))
            return tuple(a + (b - a) * e for a, b in zip(k0[1:], k1[1:]))
    return keys[-1][1:]


def burns(name, t, t0, t1, z0=1.0, z1=1.1, fx0=0.5, fy0=0.5, fx1=0.5, fy1=0.5, crop=(0, 0, 1, 1)):
    p = photo(name, crop)
    h, w = p.shape[:2]
    base = max(W / w, H / h)
    k = np.clip((t - t0) / max(0.1, t1 - t0), 0, 1)  # linear: no settling at the ends of a photo
    z = base * (z0 + (z1 - z0) * k)
    fr, _ = view(p, z, w * (fx0 + (fx1 - fx0) * k), h * (fy0 + (fy1 - fy0) * k), cv2.INTER_CUBIC)
    return fr


_vec = None


def vec():
    global _vec
    if _vec is None:
        with open(C / "vectors.pkl", "rb") as f:
            _vec = pickle.load(f)
    return _vec


def to_screen(m, pts):
    return np.column_stack([pts[:, 0] * m[0, 0] + m[0, 2], pts[:, 1] * m[1, 1] + m[1, 2]])


def lines(fr, m, rings, color, thick=2, a=1.0, closed=True):
    if a <= 0.004:
        return fr
    ov = fr.copy()
    p = [np.round(to_screen(m, r) * 16).astype(np.int32) for r in rings]
    cv2.polylines(ov, p, closed, color, thick, cv2.LINE_AA, 4)
    return cv2.addWeighted(ov, a, fr, 1 - a, 0)


def poly(fr, m, rings, color, a=0.4):
    ov = fr.copy()
    cv2.fillPoly(ov, [np.round(to_screen(m, r) * 16).astype(np.int32) for r in rings], color, cv2.LINE_AA, 4)
    return cv2.addWeighted(ov, a, fr, 1 - a, 0)


def dot(fr, x, y, r=9, a=1.0, color=(245, 248, 250)):
    if a <= 0.004:
        return fr
    ov = fr.copy()
    cv2.circle(ov, (round(x * 16), round(y * 16)), round((r + 3) * 16), INK, -1, cv2.LINE_AA, 4)
    cv2.circle(ov, (round(x * 16), round(y * 16)), round(r * 16), color, -1, cv2.LINE_AA, 4)
    return cv2.addWeighted(ov, a, fr, 1 - a, 0)


def warp1(name, m):
    return cv2.warpAffine(img(name, cv2.IMREAD_GRAYSCALE), m, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255


def chapter(fr, t, at, title):
    a = between(t, at + 0.2, at + 3.2, 0.5)
    if a > 0:
        fr = shade(fr, GRAD_B, 0.65 * a)
        fr = text(fr, title, 60, H - 92, a, 58, anchor="left")
    return fr


# ------------------------------------------------------------ the map of people
HOLE_CX, HOLE_CY = 1720, 860  # base pixels: the middle of the region
NEB_CX, NEB_CY = 1830, 1185


def noise():
    if "noise" not in _img:
        r = np.random.default_rng(4)
        n = cv2.resize(r.random((BH // 8, BW // 8), dtype=np.float32), (BW, BH), interpolation=cv2.INTER_NEAREST)
        _img["noise"] = n
    return _img["noise"]


def people_map(t, keys, terrain_a=0.0, hole_fill=0.0):
    z, cx, cy = path(t, keys)
    fr, m = view(img("dark.jpg"), z, cx, cy)
    if terrain_a > 0:
        ter, _ = view(img("terrain.jpg"), z, cx, cy)
        fr = cv2.addWeighted(ter, terrain_a, fr, 1 - terrain_a, 0)
    if hole_fill > 0:
        ter, _ = view(img("terrain.jpg"), z, cx, cy)
        k = (warp1("hole.png", m) * hole_fill)[..., None]
        fr = (fr * (1 - k) + (np.clip(ter.astype(np.float32) * 1.22, 0, 255)) * k).astype(np.uint8)
    d = warp1("dots.png", m)
    grow = rise(t, T["every_person"] - 0.2, 3.0)
    if grow < 1:
        n = cv2.warpAffine(noise(), m, (W, H), flags=cv2.INTER_NEAREST)
        d = d * (n < grow)
    k = (d * 0.96)[..., None]
    fr = (fr * (1 - k) + np.array((120, 205, 250), np.float32) * k).astype(np.uint8)
    return fr, m


def s_people(t):
    keys = [(T["every_person"], 0.84, NEB_CX, NEB_CY), (T["omaha"] - 0.5, 0.88, NEB_CX, NEB_CY), (T["omaha"] + 0.6, 1.28, 2520, 1440),
            (T["platte"], 1.3, 2300, 1490), (T["platte"] + 3.2, 1.1, 1340, 1320), (T["hole"], 0.98, NEB_CX, 1130),
            (T["wrong"], 1.02, NEB_CX, 1110), (T["same"], 1.1, HOLE_CX, 950), (T["road"] + 0.7, 2.6, HOLE_CX, 880)]
    v = vec()
    terrain = between(t, T["mountains"], T["aquifer"] + 0.5, 0.5)
    fr, m = people_map(t, keys, terrain)
    fr = lines(fr, m, v["nebraska"], (205, 215, 225), 1, 0.55)
    outline = rise(t, T["look_up"] + 0.5, 0.7)
    if outline > 0:
        k = (warp1("hole.png", m) * 0.17 * rise(t, T["quarter"] - 0.2, 0.6))[..., None]
        fr = (fr * (1 - k) + np.array(AMBER, np.float32) * k).astype(np.uint8)
        fr = lines(fr, m, v["hills"], AMBER, 3, outline)
    pl = v["places"]
    for nm, key, cue_, dx, dy, end in (("Omaha", "omaha", "omaha", 22, 0, "look_up"), ("Lincoln", "lincoln", "lincoln", -22, 0, "look_up")):
        a = between(t, T[cue_], T[end], 0.3)
        X, Y = pl[key][0] * m[0, 0] + m[0, 2], pl[key][1] * m[1, 1] + m[1, 2]
        fr = dot(fr, X, Y, 8, a)
        fr = text(fr, nm, X + dx, Y + dy, a, 50, anchor="left" if dx > 0 else "right")
    fr = shade(fr, GRAD_T, 0.72 * between(t, T["quarter"] - 0.2, T["barons"], 0.4))
    a = between(t, T["quarter"], T["vermont"], 0.3)
    fr = text(fr, "29% of Nebraska's land", W / 2, 118, a, 84)
    fr = source(fr, "Boundary: EPA Level III Ecoregion 44", a)

    va = between(t, T["vermont"], T["alaska"], 0.5)
    if va > 0:
        c0 = (HOLE_CX, 1010)
        # the pair is taller than Nebraska, so it lies on its side, at the same scale
        rings = [np.column_stack([r[:, 1], -r[:, 0]]) + np.array(c0, np.float32) for r in v["vt_nh"]]
        fr = poly(fr, m, rings, (235, 215, 120), 0.42 * va)
        fr = lines(fr, m, rings, (250, 240, 190), 2, va)
        fr = text(fr, "Vermont + New Hampshire, to scale", W / 2, 118, between(t, T["vermont"], T["two_million"], 0.3), 76)
        fr = source(fr, "Same scale, turned on its side. State shapes: U.S. Census", between(t, T["vermont"], T["two_million"], 0.3))
    fr = text(fr, "2 million people", W / 2, 118, between(t, T["two_million"], T["twenty_six"], 0.25), 92)
    fr = source(fr, "2020 Census: Vermont 643,077, New Hampshire 1,377,529", between(t, T["two_million"], T["twenty_six"], 0.25))
    fr = text(fr, "About 26,000 people", W / 2, 118, between(t, T["twenty_six"], T["alaska"], 0.25), 92, color=AMBER)
    fr = source(fr, "2020 Census blocks inside the region, Nebraska side", between(t, T["twenty_six"], T["alaska"], 0.25))
    a = between(t, T["alaska"], T["wrong"], 0.3)
    fr = text(fr, "1.15 people per square mile", W / 2, 96, a, 76, color=AMBER)
    fr = text(fr, "Alaska: 1.3", W / 2, 180, a, 58)
    fr = source(fr, "2020 Census", a)
    fr = text(fr, "So what's wrong with it?", W / 2, 118, between(t, T["wrong"] + 0.05, T["valentine"] - 0.05, 0.25), 84)
    a = between(t, T["valentine"], T["mountains"], 0.3)
    X, Y = pl["valentine"][0] * m[0, 0] + m[0, 2], pl["valentine"][1] * m[1, 1] + m[1, 2]
    fr = dot(fr, X, Y, 9, a)
    fr = text(fr, "Valentine", X + 22, Y, a, 46, anchor="left")
    fr = text(fr, "21 inches of rain a year", W / 2, 118, a, 84)
    fr = source(fr, "NOAA 1991-2020 normals", a)
    fr = text(fr, "No mountains", W / 2, 118, between(t, T["mountains"] + 0.1, T["aquifer"] - 0.05, 0.25), 84)
    a = between(t, T["aquifer"], T["barons"], 0.3)
    if a > 0:
        k = (warp1("hole.png", m) * 0.42 * a)[..., None]
        fr = (fr * (1 - k) + np.array(WATER, np.float32) * k).astype(np.uint8)
    fr = text(fr, "The deepest part of the Ogallala Aquifer", W / 2, 118, a, 76)
    fr = source(fr, "University of Nebraska-Lincoln", a)
    return fr


# ------------------------------------------------------------ satellite, and the drought
def sand_grade(fr, k):
    if k <= 0:
        return fr
    g = fr.astype(np.float32)
    gray = g.mean(2, keepdims=True)
    sand = np.clip(gray * 1.65 + 28, 0, 255) * np.array([0.62, 0.82, 1.0], np.float32)
    return (g * (1 - k) + sand * k).astype(np.uint8)


def streaks(t, a):
    if "streak" not in _img:
        r = np.random.default_rng(9)
        n = r.random((H, W * 2), dtype=np.float32)
        n = cv2.GaussianBlur(n, (0, 0), sigmaX=46, sigmaY=1.3)
        n = (n - n.min()) / (n.max() - n.min())
        _img["streak"] = np.clip((n - 0.55) * 4.2, 0, 1)
    off = int(t * 520) % W
    return _img["streak"][:, off:off + W][..., None] * a


def s_ridges(t):
    src = img("sat_ridges.jpg")
    keys = [(T["space"], 1.15, 2500, 1100), (T["dunes"] + 1.0, 0.62, 2300, 1300), (T["largest"], 0.5, 2300, 1300)]
    z, cx, cy = path(t, keys)
    fr, _ = view(src, z, cx, cy)
    fr = shade(fr, GRAD_T, 0.7 * between(t, T["dunes"], T["largest"], 0.3))
    fr = text(fr, "These are sand dunes", W / 2, 110, between(t, T["dunes"], T["largest"], 0.3), 92)
    fr = source(fr, "Contains modified Copernicus Sentinel data, June 2024", 0.95)
    return fr


def s_extent(t):
    v = vec()
    keys = [(T["largest"], 1.0, NEB_CX, 1000), (T["fifteen"], 1.14, HOLE_CX, 900)]
    z, cx, cy = path(t, keys)
    fr, m = view(img("terrain.jpg"), z, cx, cy)
    k = (warp1("hole.png", m) * 0.25)[..., None]
    fr = (fr * (1 - k) + np.array((90, 200, 240), np.float32) * k).astype(np.uint8)
    fr = lines(fr, m, v["nebraska"], (235, 240, 245), 2, 0.7)
    fr = lines(fr, m, v["hills"], AMBER, 3)
    fr = shade(fr, GRAD_T, 0.72)
    fr = text(fr, "The largest dune field in the Western Hemisphere", W / 2, 100, rise(t, T["largest"] + 0.1, 0.4), 66)
    k2 = rise(t, T["largest"] + 3.2, 1.6)
    if k2 > 0:
        L = 265 * 1609.34 / 345.0
        x0, y0 = v["places"]["mid"][0] + L / 2, 960
        x1 = x0 - L * k2
        a0, b0 = to_screen(m, np.array([[x0, y0], [x1, y0]], np.float32))
        cv2.line(fr, tuple(np.round(a0).astype(int)), tuple(np.round(b0).astype(int)), (245, 248, 250), 5, cv2.LINE_AA)
        fr = text(fr, "265 miles", (a0[0] + b0[0]) / 2, a0[1] - 46, k2, 56)
    fr = source(fr, "University of Nebraska Conservation and Survey Division", 0.95)
    return fr


def s_drought(t):
    src = img("sat_lakes.jpg")
    # a dune crop, drifting; the colours below are an illustration of bare sand, not a picture of the past
    z = 0.82 + 0.1 * np.clip((t - T["fifteen"]) / 40, 0, 1)
    fr, _ = view(src, z, 2500 + (t - T["fifteen"]) * 3, 1200)
    k = rise(t, T["drought"] + 0.6, 3.5) * (1 - rise(t, T["rain_back"] + 0.2, 3.2))
    fr = sand_grade(fr, k)
    s = streaks(t, 0.5 * k)
    fr = (fr * (1 - s) + np.array((150, 200, 240), np.float32) * s).astype(np.uint8)
    fr = shade(fr, GRAD_T, 0.7 * max(between(t, T["fifteen"], T["still"], 0.3), between(t, T["drought"], T["rain_back"], 0.4)))
    fr = text(fr, "Most formed in the last 15,000 years", W / 2, 110, between(t, T["fifteen"], T["still"], 0.3), 76)
    fr = source(fr, "University of Nebraska-Lincoln", between(t, T["fifteen"], T["still"], 0.3))
    fr = text(fr, "About 1,000 years ago", W / 2, 106, between(t, T["drought"], T["swirling"], 0.3), 92, color=AMBER)
    a = between(t, T["swirling"], T["rain_back"], 0.3)
    fr = text(fr, "\"a swirling desert,", W / 2, 90, a, 72)
    fr = text(fr, "far worse than the Dust Bowl\"", W / 2, 172, a, 72)
    fr = source(fr, "University of Nebraska-Lincoln, 2006. Colour change is an illustration.", a)
    fr = source(fr, "Bare sand here is an illustration, not a photograph.", between(t, T["drought"] + 1, T["swirling"], 0.3))
    fr = source(fr, "Contains modified Copernicus Sentinel data, June 2024", between(t, T["rain_back"] + 2, T["secret"] + 1, 0.5))
    return fr


# ------------------------------------------------------------ the water
def section_bg():
    if "section" in _img:
        return _img["section"]
    xs = np.arange(W, dtype=np.float32)
    top = 470 + 88 * np.sin(xs / 190 + 0.4) + 44 * np.sin(xs / 83 + 1.1) + 16 * np.sin(xs / 37)
    wt = 548.0  # the water table
    yy = np.arange(H, dtype=np.float32)[:, None]
    k = np.clip(yy / 520, 0, 1)[..., None]
    fr = np.array([186, 142, 96], np.float32) * (1 - k) + np.array([236, 218, 196], np.float32) * k
    fr = np.tile(fr, (1, W, 1))
    r = np.random.default_rng(3)
    grain = cv2.GaussianBlur(r.normal(0, 16, (H, W)).astype(np.float32), (0, 0), 0.7)[..., None]
    sand = np.array([120, 182, 220], np.float32) + grain
    wet = np.array([134, 132, 112], np.float32) + grain  # the same sand, its pores full of water
    rock = np.array([72, 78, 88], np.float32) + grain * 0.5
    Y = np.tile(yy, (1, W))
    ground = Y >= top
    fr = np.where(ground[..., None], sand, fr)
    fr = np.where(((Y >= wt) & ground)[..., None], wet, fr)
    fr = np.where(((Y >= wt) & ~ground)[..., None], np.array([196, 130, 58], np.float32), fr)  # lakes in the low spots
    fr = np.where((Y >= 930)[..., None], rock, fr)
    for x in range(W):
        y = int(top[x])
        if y < wt:
            fr[max(0, y - 6):y + 6, x] = np.array([66, 132, 86], np.float32)
    _img["section"] = np.clip(fr, 0, 255).astype(np.uint8)
    _img["section_top"] = top
    return _img["section"]


def s_section(t):
    fr = section_bg().copy()
    top = _img["section_top"]
    rain = rise(t, T["soaks"] - 0.2, 0.6) * (1 - rise(t, T["southern"], 0.6))
    if rain > 0:
        r = np.random.default_rng(12)
        xs, phase, speed = r.integers(0, W, 190), r.random(190), r.uniform(150, 240, 190)
        ov = fr.copy()
        for x, p, s_ in zip(xs, phase, speed):
            y = (t * s_ + p * 980) % 980 - 40
            if y < top[x]:
                cv2.line(ov, (int(x), int(y)), (int(x) + 1, int(y) + 16), (245, 232, 210), 2, cv2.LINE_AA)
            elif y < 548:
                cv2.circle(ov, (int(x), int(y)), 4, (215, 145, 50), -1, cv2.LINE_AA)
        fr = cv2.addWeighted(ov, rain, fr, 1 - rain, 0)
    a = rise(t, T["strange"] + 0.3, 0.4)
    fr = text(fr, "Dry sand", 830, 500, a, 50)
    fr = text(fr, "Grass", 830, 300, a, 50)
    fr = text(fr, "Water table", 1730, 520, rise(t, T["soaks"] + 3, 0.4), 44)
    fr = text(fr, "Sand full of water", 700, 760, rise(t, T["soaks"] + 3, 0.4), 62)
    fr = text(fr, "Rock", 200, 1000, rise(t, T["soaks"] + 3, 0.4) * (1 - rise(t, T["orbit"], 0.3)), 44)
    a = between(t, T["southern"], T["orbit"], 0.3)
    if a > 0:
        ov = fr.copy()
        cv2.arrowedLine(ov, (1640, 575), (1640, 910), (245, 248, 250), 5, cv2.LINE_AA, tipLength=0.04)
        cv2.arrowedLine(ov, (1640, 910), (1640, 575), (245, 248, 250), 5, cv2.LINE_AA, tipLength=0.04)
        fr = cv2.addWeighted(ov, a, fr, 1 - a, 0)
        fr = text(fr, "300 to 500 feet", 1600, 745, a, 62, anchor="right")
    fr = shade(fr, GRAD_T, 0.6 * between(t, T["low_spots"], T["orbit"], 0.3))
    fr = text(fr, "Lakes, where the water table meets the surface", W / 2, 96, between(t, T["low_spots"], T["orbit"], 0.3), 62)
    fr = source(fr, "Illustration, not to scale. Thickness: Cherry County Comprehensive Plan.", 0.95)
    return fr


def s_aquifer(t):
    v = vec()
    base = img("aq_base.jpg")
    z, cx, cy = path(t, [(T["high_plains"], 0.76, 1010, 720), (T["southern"], 0.8, 1010, 720)])
    fr, m = view(base, z, cx, cy)
    k = (cv2.warpAffine(img("aq_fill.png", cv2.IMREAD_GRAYSCALE), m, (W, H)).astype(np.float32) / 255 * 0.8 * rise(t, T["high_plains"] + 0.6, 1.3))[..., None]
    fr = (fr * (1 - k) + np.array(WATER, np.float32) * k).astype(np.uint8)
    fr = lines(fr, m, v["aq_states"], (205, 212, 222), 1, 0.7)
    fr = lines(fr, m, v["aq_hills"], AMBER, 3, rise(t, T["average"] + 1.5, 0.6))
    for s, (x, y) in v["aq_labels"].items():
        X, Y = x * m[0, 0] + m[0, 2], y * m[1, 1] + m[1, 2]
        fr = text(fr, s, X, Y, rise(t, T["high_plains"] + 1.2, 0.4), 40)
    a = between(t, T["high_plains"], T["average"], 0.3)
    fr = text(fr, "The High Plains", 70, 90, a, 84, anchor="left")
    fr = text(fr, "Aquifer", 70, 176, a, 84, anchor="left")
    a = rise(t, T["average"] + 0.1, 0.3)
    fr = text(fr, "About 200 feet", 70, 90, a, 84, anchor="left", color=AMBER)
    fr = text(fr, "thick, on average", 70, 176, a, 72, anchor="left")
    fr = source(fr, "Aquifer boundary and thickness: USGS", 0.95)
    return fr


def s_lakes(t):
    src = img("sat_lakes.jpg")
    z = 1.0 - 0.14 * np.clip((t - T["orbit"]) / 7, 0, 1)
    fr, _ = view(src, z, 2200 + (t - T["orbit"]) * 18, 1300)
    return source(fr, "Cherry County. Contains modified Copernicus Sentinel data, June 2024", 0.95)


# ------------------------------------------------------------ the fence
def s_fence(t):
    v = vec()
    el = v["places"]["ellsworth"]
    side = 20 * 1609.34 / 345.0
    cx0, cy0 = el[0] + 10, el[1] - side / 2 - 14
    keys = [(T["richards"], 1.0, NEB_CX, 1050), (T["fence"] - 0.4, 3.0, cx0, cy0), (T["public"] + 2, 3.5, cx0, cy0), (T["widows"], 3.5, cx0, cy0)]
    z, cx, cy = path(t, keys)
    fr, m = view(img("terrain.jpg"), z, cx, cy)
    fr = lines(fr, m, v["nebraska"], (240, 243, 247), 2, 0.7)
    a = rise(t, T["richards"] + 0.2, 0.4)
    X, Y = el[0] * m[0, 0] + m[0, 2], el[1] * m[1, 1] + m[1, 2]
    fr = dot(fr, X, Y, 8, a)
    fr = text(fr, "Ellsworth", X + 20, Y + 8, a, 40, anchor="left")
    k = rise(t, T["fence"] + 1.5, 3.5)
    if k > 0:
        corners = np.array([(-side / 2, -side / 2), (side / 2, -side / 2), (side / 2, side / 2), (-side / 2, side / 2), (-side / 2, -side / 2)], np.float32) + np.array((cx0, cy0), np.float32)
        total = 4 * side * k
        pts = [corners[0]]
        for a0, b0 in zip(corners, corners[1:]):
            step = min(total, side)
            if step <= 0:
                break
            pts.append(a0 + (b0 - a0) * step / side)
            total -= step
        fr = lines(fr, m, [np.array(pts, np.float32)], (250, 250, 250), 4, 1.0, closed=False)
        fr = lines(fr, m, [np.array(pts, np.float32)], AMBER, 2, 1.0, closed=False)
    fr = shade(fr, GRAD_T, 0.7 * between(t, T["richards"], T["widows"], 0.3))
    fr = text(fr, "The Spade Ranch", W / 2, 96, between(t, T["richards"], T["fence"] + 1.5, 0.3), 84)
    fr = text(fr, "400 square miles fenced in 1901", W / 2, 96, between(t, T["fence"] + 2, T["public"], 0.3), 76)
    fr = text(fr, "250,000 acres", W / 2, 96, between(t, T["public"], T["widows"], 0.25), 84, color=AMBER)
    fr = source(fr, "Square drawn to scale; ranch location approximate.", rise(t, T["fence"] + 1, 0.4))
    return fr


def s_cards(t):
    fr, _ = view(img("terrain.jpg"), 2.2, 1500 + (t - T["widows"]) * 0.7, 780)
    fr = dim(fr, 0.74)
    fr = text(fr, "Civil War veterans and widows", W / 2, 470, between(t, T["widows"], T["indicted"], 0.3), 78)
    fr = text(fr, "paid to file homestead claims", W / 2, 570, between(t, T["widows"] + 0.5, T["indicted"], 0.3), 78)
    fr = text(fr, "1905", W / 2, 370, between(t, T["indicted"], T["sentence"], 0.3), 150, color=AMBER)
    fr = text(fr, "Indicted for fencing 212,000 acres", W / 2, 540, between(t, T["indicted"] + 0.5, T["sentence"], 0.3), 76)
    fr = text(fr, "of government land", W / 2, 630, between(t, T["indicted"] + 0.5, T["sentence"], 0.3), 76)
    a = between(t, T["sentence"], T["amused"], 0.25)
    fr = text(fr, "The sentence", W / 2, 320, a, 68)
    fr = text(fr, "6 hours in custody", W / 2, 490, rise(t, T["sentence"] + 0.7, 0.25) * a, 124, color=AMBER)
    fr = text(fr, "$300 fine", W / 2, 640, rise(t, T["sentence"] + 2.4, 0.25) * a, 124, color=AMBER)
    a = between(t, T["amused"], T["second"], 0.25)
    fr = text(fr, "Prosecutor: fired", W / 2, 460, a, 104)
    fr = text(fr, "Marshal: fired", W / 2, 600, rise(t, T["amused"] + 1.2, 0.25) * a, 104)
    a = between(t, T["second"], T["died"], 0.25)
    fr = text(fr, "Second trial", W / 2, 360, a, 68)
    fr = text(fr, "Guilty on 35 of 38 counts", W / 2, 520, a, 110, color=AMBER)
    a = between(t, T["died"], T["won"], 0.25)
    fr = text(fr, "Bartlett Richards", W / 2, 420, a, 96)
    fr = text(fr, "Died in custody, Hastings, Nebraska, September 1911", W / 2, 560, a, 60)
    fr = source(fr, "Nebraska Studies; Wikipedia: Spade Ranch, Bartlett Richards", 0.9)
    return fr


# ------------------------------------------------------------ a square mile
def s_square(t):
    src = img("sat_grid.jpg")
    a0 = T["normal"]
    z = 1.34 - 0.04 * np.clip((t - a0) / 30, 0, 1)
    fr, m = view(src, z, 2300, 1300)
    mile = 1609.34 / 10.0  # satellite pixels
    half = mile / 2
    cx, cy = 2300.0, 1300.0
    k = rise(t, a0 + 0.1, 0.4)
    s_ = z
    x0, y0 = W / 2 - 420, H / 2 + 40
    if k > 0:
        ov = fr.copy()
        q = int(half * s_)
        cv2.rectangle(ov, (int(x0 - q / 2), int(y0 - q / 2)), (int(x0 + q / 2), int(y0 + q / 2)), (250, 250, 250), 4, cv2.LINE_AA)
        fr = cv2.addWeighted(ov, k, fr, 1 - k, 0)
        fr = text(fr, "160 acres", x0, y0 + q / 2 + 42, k, 52)
    k = rise(t, T["kinkaid_claim"], 0.5)
    x1, y1 = W / 2 + 320, H / 2 + 20
    if k > 0:
        ov = fr.copy()
        q = int(mile * s_)
        cv2.rectangle(ov, (int(x1 - q / 2), int(y1 - q / 2)), (int(x1 + q / 2), int(y1 + q / 2)), AMBER, 5, cv2.LINE_AA)
        fr = cv2.addWeighted(ov, k, fr, 1 - k, 0)
        fr = text(fr, "640 acres: one square mile", x1, y1 + q / 2 + 42, k, 52, color=AMBER)
    fr = source(fr, "Squares to scale. Contains modified Copernicus Sentinel data, June 2024", 0.95)
    return fr


def s_kinkaid_intro(t):
    v = vec()
    fr, m = view(img("terrain.jpg"), 0.84, NEB_CX, 1130)
    fr = dim(fr, 0.25)
    fr = lines(fr, m, v["nebraska"], (240, 243, 247), 2, 0.9)
    fr = shade(fr, GRAD_T, 0.7)
    fr = text(fr, "1904: The Kinkaid Act", W / 2, 100, rise(t, T["congress"] + 0.5, 0.4), 92)
    return fr


def s_line(t):
    v = vec()
    al = v["places"]["alliance"]
    z, cx, cy = path(t, [(T["line"], 1.2, NEB_CX - 200, 1050), (T["patents"], 1.8, al[0] + 200, al[1] + 40)])
    fr, m = view(img("terrain.jpg"), z, cx, cy)
    fr = lines(fr, m, v["nebraska"], (240, 243, 247), 2, 0.8)
    X, Y = al[0] * m[0, 0] + m[0, 2], al[1] * m[1, 1] + m[1, 2]
    fr = dot(fr, X, Y, 9)
    fr = text(fr, "Alliance", X + 22, Y, 1, 48, anchor="left")
    fr = shade(fr, GRAD_T, 0.7)
    fr = text(fr, "400 people in line on opening day", W / 2, 100, rise(t, T["line"] + 0.2, 0.3), 76)
    return fr


def s_rush(t):
    fr = burns("Sand Hills Grassland Near Seneca, Nebraska 04.jpg", t, T["patents"], T["built"] + 1, 1.04, 1.16, 0.45, 0.55, 0.55, 0.5)
    fr = shade(fr, GRAD_T, 0.72)
    fr = text(fr, "1910 to 1917", W / 2, 76, between(t, T["patents"], T["mcpherson_grew"], 0.3), 62)
    fr = text(fr, "18,919 patents, 8.9 million acres", W / 2, 158, between(t, T["patents"] + 1.8, T["mcpherson_grew"], 0.3), 84, color=AMBER)
    a = between(t, T["mcpherson_grew"], T["built"], 0.3)
    fr = text(fr, "McPherson County", W / 2, 76, a, 62)
    fr = text(fr, "517 people in 1900, 2,470 in 1910", W / 2, 158, a, 84, color=AMBER)
    fr = source(fr, "Wikipedia: Kinkaid Act; U.S. Census", between(t, T["patents"], T["built"], 0.3))
    return fr


SOD = [("J.C. Cram sod house, Loup County, Nebraska LCCN2005693389.jpg", (0.04, 0.04, 0.96, 0.9)),
       ("Sylvester Rawding family in front of sod house, north of Sargent, Nebr.jpg", (0.06, 0.1, 0.94, 0.9)),
       ("Mitchell sod house by Solomon Butcher.jpg", (0.04, 0.03, 0.96, 0.84))]


def _sod_files():
    out = []
    for n, c in SOD:
        hit = [p.name for p in M.glob(n[:22] + "*.jpg")]
        out.append((hit[0], c))
    return out


def s_sod(t):
    a, b = T["built"], T["not_farm"]
    files = _sod_files()
    u = (t - a) / max(0.5, b - a) * len(files)
    i = min(len(files) - 1, int(max(0, u)))
    f, c = files[i]
    seg0, seg1 = a + (b - a) * i / len(files), a + (b - a) * (i + 1) / len(files)
    fr = burns(f, t, seg0, seg1, 1.02, 1.14, 0.5, 0.55, 0.5, 0.45, c)
    # the next picture comes in under a short dissolve
    if i + 1 < len(files) and t > seg1 - 0.5:
        f2, c2 = files[i + 1]
        g = burns(f2, t, seg1, seg1 + (b - a) / len(files), 1.02, 1.14, 0.5, 0.55, 0.5, 0.45, c2)
        k = (t - (seg1 - 0.5)) / 0.5
        fr = cv2.addWeighted(g, k, fr, 1 - k, 0)
    return source(shade(fr, GRAD_B, 0.5), "Nebraska sod houses, 1880s, before Kinkaid. Photos: Solomon D. Butcher (public domain)", 1)


def s_crops(t):
    fr = burns("Alkaline Lakes Area, Nebraska Sandhills 01.jpg", t, T["not_farm"], T["cattle"] + 1, 1.05, 1.2, 0.5, 0.65, 0.5, 0.58)
    return source(fr, "Photo: CC0, Wikimedia Commons", 0.9)


def s_grid_cattle(t):
    src = img("sat_grid.jpg")
    fr, m = view(src, 1.28, 2300 - (t - T["cattle"]) * 2, 1300)
    q = int(161 * 1.28)
    x, y = W // 2, H // 2 + 60
    ov = fr.copy()
    cv2.rectangle(ov, (x - q // 2, y - q // 2), (x + q // 2, y + q // 2), AMBER, 5, cv2.LINE_AA)
    fr = cv2.addWeighted(ov, 1, fr, 0, 0)
    fr = shade(fr, GRAD_T, 0.72)
    fr = text(fr, "15 to 40 head of cattle", W / 2, 90, between(t, T["cattle"] + 0.7, T["stockmen"], 0.3), 84, color=AMBER)
    fr = text(fr, "Kinkaid's own estimate, 1914", W / 2, 172, between(t, T["cattle"] + 0.7, T["stockmen"], 0.3), 52)
    a = rise(t, T["stockmen"], 0.3)
    fr = text(fr, "90% of patents reported passed to big ranchers", W / 2, 96, a, 66, color=AMBER)
    fr = source(fr, "Reports by 1914. Wikipedia: Kinkaid Act", a)
    return fr


POP = {"McPherson County": [(1890, 401), (1900, 517), (1910, 2470), (1920, 1692), (1930, 1358), (1940, 1175), (1950, 825), (1960, 735), (1970, 623), (1980, 593), (1990, 546), (2000, 533), (2010, 539), (2020, 399)],
       "Arthur County": [(1920, 1412), (1930, 1344), (1940, 1045), (1950, 803), (1960, 680), (1970, 606), (1980, 513), (1990, 462), (2000, 444), (2010, 460), (2020, 434)],
       "Cherry County": [(1890, 6428), (1900, 6541), (1910, 10414), (1920, 11753), (1930, 10898), (1940, 9637), (1950, 8397), (1960, 8218), (1970, 6846), (1980, 6758), (1990, 6307), (2000, 6148), (2010, 5713), (2020, 5455)]}


def s_chart(t):
    fr = np.full((H, W, 3), (46, 30, 20), np.uint8)
    cols = [("McPherson County", "left", 120), ("Arthur County", "arthur_fall", 720), ("Cherry County", "cherry_fall", 1320)]
    for name, cue_, x0 in cols:
        at = T[cue_]
        a = rise(t, at, 0.3)
        if a <= 0:
            continue
        data = POP[name]
        w, h, y0 = 480, 440, 900
        top = max(v for _, v in data)
        pts = [(x0 + (yr - 1890) / 130 * w, y0 - v / top * h) for yr, v in data]
        k = rise(t, at + 0.15, 1.5)
        cv2.line(fr, (x0, y0), (x0 + w, y0), (120, 110, 100), 2, cv2.LINE_AA)
        fr = text(fr, "1890", x0, y0 + 34, a, 32, MED)
        fr = text(fr, "2020", x0 + w, y0 + 34, a, 32, MED)
        end = max(1, int(k * (len(pts) - 1)))
        shown = pts[:end + 1]
        p = np.round(np.array(shown) * 16).astype(np.int32)
        cv2.polylines(fr, [p], False, AMBER, 5, cv2.LINE_AA, 4)
        px, py = shown[-1]
        fr = dot(fr, px, py, 7, 1.0, AMBER)
        peak = max(data, key=lambda d: d[1])
        fr = text(fr, name, x0 + w / 2, 200, a, 54)
        fr = text(fr, f"{peak[1]:,} in {peak[0]}", x0 + w / 2, 268, a, 42, MED)
        fr = text(fr, f"{data[-1][1]:,} in 2020", x0 + w / 2, 322, rise(t, at + 1.4, 0.3), 58, color=AMBER)
    return source(fr, "U.S. Census, decennial counts", 0.95)


# ------------------------------------------------------------ the forest
FOREST = (4500.0, 3220.0)  # in sat_tile.jpg pixels (20 m each)


def s_forest_photo(t):
    fr = burns("Nebraska National Forest, Bessey Ranger District, no. 1.jpg", t, T["strangest"], T["planted"] + 4, 1.04, 1.18, 0.5, 0.45, 0.5, 0.6)
    fr = shade(fr, GRAD_T, 0.65 * between(t, T["strangest"] + 0.5, T["see_it"], 0.3))
    fr = text(fr, "Botanist Charles Bessey", W / 2, 100, between(t, T["strangest"] + 0.5, T["roosevelt"], 0.3), 78)
    fr = text(fr, "1902: 200,000 treeless acres set aside", W / 2, 100, between(t, T["roosevelt"], T["planted"], 0.3), 72)
    fr = text(fr, "Planted by hand", W / 2, 100, between(t, T["planted"], T["see_it"], 0.3), 92, color=AMBER)
    return source(fr, "Nebraska National Forest. Photo: public domain, Wikimedia Commons", 0.9)


def s_forest_sat(t):
    src = img("sat_tile.jpg")
    k = [(T["see_it"], 2.2, *FOREST), (T["small"] - 0.2, 2.2, *FOREST), (T["small"] + 2.5, 0.21, 2745.0, 2745.0)]
    z, cx, cy = path(t, k)
    fr, m = view(src, z, cx, cy)
    a = between(t, T["see_it"] + 1.2, T["ranger"] + 0.5, 0.5)
    X, Y = to_screen(m, np.array([FOREST], np.float32))[0]
    if a > 0:
        ov = fr.copy()
        r = max(int(300 * z), 38)
        cv2.circle(ov, (int(X), int(Y)), r, AMBER, 4, cv2.LINE_AA)
        fr = cv2.addWeighted(ov, a, fr, 1 - a, 0)
    fr = shade(fr, GRAD_T, 0.65 * between(t, T["twenty_k"], T["small"] + 1, 0.3))
    fr = text(fr, "Nearly 20,000 acres", W / 2, 80, between(t, T["twenty_k"], T["small"], 0.3), 80, color=AMBER)
    fr = text(fr, "Once the largest hand-planted forest in the world", W / 2, 158, between(t, T["twenty_k"] + 1, T["small"], 0.3), 54)
    fr = source(fr, "University of Nebraska-Lincoln. Contains modified Copernicus Sentinel data, June 2024", 0.95)
    return fr


def s_ranger(t):
    fr = burns("Nebraska National Forest, Bessey Ranger District, no. 5.jpg", t, T["ranger"], T["work"] + 1, 1.05, 1.16, 0.5, 0.55, 0.5, 0.65)
    fr = shade(fr, GRAD_T, 0.7)
    fr = text(fr, "\"shaggy and small\"", W / 2, 106, rise(t, T["ranger"] + 0.8, 0.3), 104)
    return source(fr, "Ranger Julie Bain, via University of Nebraska-Lincoln", 0.9)


# ------------------------------------------------------------ what worked
def s_compare(t):
    v = vec()
    fr = np.full((H, W, 3), (46, 30, 20), np.uint8)
    scale = 1.45
    m = np.float32([[scale, 0, 0], [0, scale, 0]])
    a = rise(t, T["connecticut"], 0.4)
    for tag, cxx, cyy, col, name, pop in (("cherry", 560, 480, AMBER, "Cherry County, Nebraska", "5,455 people"),
                                          ("ct", 1350, 480, (235, 215, 120), "Connecticut", "3.6 million people")):
        rings = [r * scale + np.array((cxx, cyy), np.float32) for r in v[tag]]
        ov = fr.copy()
        cv2.fillPoly(ov, [np.round(r * 16).astype(np.int32) for r in rings], col, cv2.LINE_AA, 4)
        fr = cv2.addWeighted(ov, 0.72 * a, fr, 1 - 0.72 * a, 0)
        fr = text(fr, name, cxx, 110, a, 58)
        fr = text(fr, pop, cxx, 850, rise(t, T["connecticut"] + 2.3, 0.3), 70, color=col)
    b = rise(t, T["cows"], 0.3)
    fr = text(fr, "184,716 beef cows, most of any U.S. county", W / 2, 965, b, 62, color=SNOW)
    fr = source(fr, "To scale. Census 2020; beef cows from 2017 Census of Agriculture via Drovers.", 0.95) if b == 0 else source(fr, "Census 2020; beef cows from 2017 Census of Agriculture via Drovers.", 0.95)
    return fr


def s_grass(t):
    fr = burns("Sand Hills Grassland Near Seneca, Nebraska 02.jpg", t, T["work"], T["connecticut"] + 1, 1.02, 1.12, 0.5, 0.55, 0.5, 0.45)
    return source(fr, "Near Seneca, Nebraska. Photo: CC0, Wikimedia Commons", 0.9)


def s_town(t):
    fr = burns("Hyannis, Nebraska downtown 3.jpg", t, T["towns"], T["church"] + 1, 1.04, 1.14, 0.55, 0.5, 0.45, 0.5)
    return source(fr, "Hyannis, Grant County. Photo: public domain, Wikimedia Commons", 0.9)


def s_church(t):
    fr = burns("Arthur Pilgrim Holiness Church from SW 1.jpg", t, T["church"], T["deal"] + 1, 1.06, 1.18, 0.5, 0.55, 0.45, 0.5)
    fr = shade(fr, GRAD_T, 0.65 * rise(t, T["church"] + 0.4, 0.3))
    fr = text(fr, "Arthur, Nebraska: 128 people", W / 2, 80, rise(t, T["church"] + 0.4, 0.3), 74)
    fr = text(fr, "Church of straw bales, 1928", W / 2, 160, rise(t, T["church"] + 2.4, 0.3), 60, color=AMBER)
    return source(fr, "Pilgrim Holiness Church. Census 2020. Photo: public domain, Wikimedia Commons", 0.9)


def s_deal(t):
    fr = burns("Nebraska Sandhills NE97 Hooker County 1.jpg", t, T["deal"], T["saved"] + 1, 1.06, 1.16, 0.5, 0.45, 0.5, 0.55)
    return source(fr, "Hooker County. Photo: public domain, Wikimedia Commons", 0.9)


def s_saved(t):
    fr = burns("Nebraska Sandhills NE97 Hooker County 3.jpg", t, T["saved"], T["everyone"] + 1, 1.05, 1.22, 0.45, 0.55, 0.55, 0.55)
    fr = shade(fr, GRAD_T, 0.72)
    fr = text(fr, "Great Plains: roughly half converted", W / 2, 96, between(t, T["half"], T["never"], 0.3), 74)
    fr = text(fr, "Here: most never plowed", W / 2, 96, between(t, T["never"], T["intact"], 0.3), 84, color=AMBER)
    fr = text(fr, "The largest intact mixed-grass prairie", W / 2, 80, rise(t, T["intact"], 0.3), 72, color=AMBER)
    fr = text(fr, "left on the continent", W / 2, 160, rise(t, T["intact"], 0.3), 72, color=AMBER)
    return source(fr, "University of Nebraska-Lincoln, World Wildlife Fund", rise(t, T["half"], 0.3))


def s_everyone(t):
    fr = burns("Sand Hills Grassland Near Seneca, Nebraska 06.jpg", t, T["everyone"], T["not_hole"] + 1, 1.02, 1.12, 0.5, 0.6, 0.5, 0.5)
    return source(fr, "Near Seneca, Nebraska. Photo: CC0, Wikimedia Commons", 0.9)


def s_not_hole(t):
    v = vec()
    keys = [(T["not_hole"], 1.0, NEB_CX, 1130), (T["let_go"], 1.08, HOLE_CX, 1000)]
    fr, m = people_map(t, keys, 0.0, rise(t, T["not_hole"] + 1.5, 2.8))
    fr = lines(fr, m, v["nebraska"], (205, 215, 225), 1, 0.55)
    fr = lines(fr, m, v["hills"], (140, 230, 190), 2, rise(t, T["not_hole"] + 1.5, 2.8))
    return fr


def s_quote(t):
    src = img("sat_ridges.jpg")
    fr, _ = view(src, 0.72, 2600 + (t - T["let_go"]) * 3, 1300)
    k = rise(t, T["let_go"], 1.6) * (1 - rise(t, T["for_now"] - 2.4, 2.2))
    fr = sand_grade(fr, k)
    fr = dim(fr, 0.55 * between(t, T["quote"], T["for_now"], 0.5))
    a = between(t, T["quote"], T["for_now"], 0.4)
    fr = text(fr, "\"If these conditions return,", W / 2, 420, a, 76)
    fr = text(fr, "it will be really bad and there's", W / 2, 510, a, 76)
    fr = text(fr, "nothing we can do about it.\"", W / 2, 600, a, 76)
    fr = source(fr, "David Loope, University of Nebraska-Lincoln, 2006. Colour change is an illustration.", a)
    return fr


def s_ending(t):
    fr = burns("Sand Hills Grassland Near Seneca, Nebraska 04.jpg", t, T["for_now"], T["end_voice"] + 8, 1.0, 1.12, 0.5, 0.5, 0.5, 0.42)
    return fr


def s_end(t):
    fr, m = view(img("dark.jpg"), 0.9, NEB_CX, 1130)
    k = (warp1("dots.png", m) * 0.6)[..., None]
    fr = (fr * (1 - k) + np.array((120, 205, 250), np.float32) * k).astype(np.uint8)
    a = rise(t, T["end_voice"] + 3.6, 0.6)
    fr = text(fr, "Sources are in the description", W / 2, H - 120, a, 44, MED)
    return fr


# ------------------------------------------------------------ the timeline
def wrap(name, title=None):
    return (name, title)


SHOTS = [
    (0.0, s_people), (T["road"], lambda t: chapter(source(burns("Sand Hills Grassland Near Seneca, Nebraska 06.jpg", t, T["road"], T["space"] + 1, 1.0, 1.1, 0.5, 0.55, 0.5, 0.45), "Near Seneca, Nebraska. Photo: CC0, Wikimedia Commons", 0.9), t, T["road"], "A Sea of Sand")),
    (T["space"], s_ridges), (T["largest"], s_extent), (T["fifteen"], s_drought),
    (T["secret"], lambda t: source(burns("Sand Hills Grassland Near Seneca, Nebraska 02.jpg", t, T["secret"], T["strange"] + 1, 1.02, 1.14, 0.5, 0.7, 0.5, 0.45), "Photo: CC0, Wikimedia Commons", 0.9)),
    (T["strange"], lambda t: chapter(s_section(t), t, T["strange"], "All That Water")),
    (T["high_plains"], s_aquifer), (T["southern"], s_section), (T["orbit"], s_lakes),
    (T["free_land"], lambda t: source(burns("Alkaline Lakes Area, Nebraska Sandhills 06.jpg", t, T["free_land"], T["first"] + 1, 1.03, 1.13, 0.5, 0.5, 0.45, 0.5), "Photo: CC0, Wikimedia Commons", 0.9)),
    (T["first"], lambda t: chapter(source(burns("Alkaline Lakes Area, Nebraska Sandhills 10.jpg", t, T["first"], T["richards"] + 1, 1.05, 1.15, 0.35, 0.65, 0.4, 0.6), "Photo: CC0, Wikimedia Commons", 0.9), t, T["first"], "The Fence")),
    (T["richards"], s_fence), (T["widows"], s_cards),
    (T["won"], lambda t: source(burns("Nebraska Sandhills NE97 Hooker County 3.jpg", t, T["won"], T["congress"] + 1, 1.06, 1.14, 0.55, 0.55, 0.45, 0.5), "Hooker County. Photo: public domain", 0.9)),
    (T["congress"], lambda t: chapter(s_kinkaid_intro(t), t, T["congress"], "A Free Square Mile")),
    (T["normal"], s_square), (T["line"], s_line), (T["patents"], s_rush), (T["built"], s_sod), (T["not_farm"], s_crops), (T["cattle"], s_grid_cattle), (T["left"], s_chart),
    (T["strangest"], lambda t: chapter(s_forest_photo(t), t, T["strangest"], "The Forest")),
    (T["see_it"], s_forest_sat), (T["ranger"], s_ranger),
    (T["work"], lambda t: chapter(s_grass(t), t, T["work"], "What Worked")),
    (T["connecticut"], s_compare), (T["towns"], s_town), (T["church"], s_church), (T["deal"], s_deal),
    (T["saved"], lambda t: chapter(s_saved(t), t, T["saved"], "The Grass Holds")),
    (T["everyone"], s_everyone), (T["not_hole"], s_not_hole), (T["let_go"], s_quote), (T["for_now"], s_ending), (T["end_voice"] + 3.2, s_end),
]


def frame(t):
    for i, (start, fn) in enumerate(SHOTS):
        nxt = SHOTS[i + 1][0] if i + 1 < len(SHOTS) else 1e9
        if start <= t < nxt:
            fr = fn(t)
            if t > nxt - XF:
                g = SHOTS[i + 1][1](t)
                k = ease((t - (nxt - XF)) / XF)
                fr = cv2.addWeighted(g, k, fr, 1 - k, 0)
            break
    fade = min(rise(t, 0, 0.8), 1 - rise(t, SECONDS - 1.2, 1.1))
    return (fr.astype(np.float32) * fade).astype(np.uint8) if fade < 1 else fr


def render(a, b, dest):
    p = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(dest)], stdin=subprocess.PIPE)
    n0, n1 = int(a * FPS), int(b * FPS)
    for k in range(n0, n1):
        p.stdin.write(frame(k / FPS).tobytes())
        if (k - n0) % 300 == 0:
            print(dest.name, k - n0, "/", n1 - n0, flush=True)
    p.stdin.close()
    p.wait()


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "frames":
        for s in sys.argv[2:]:
            cv2.imwrite(str(OUT / f"f_{s}.jpg"), frame(float(s)), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif cmd == "cues":
        for k, v in T.items():
            print(round(v, 1), k)
        print("total", round(SECONDS, 1))
    elif cmd == "segment":
        render(float(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
    elif cmd == "render":
        N = 4
        cuts = np.linspace(0, SECONDS, N + 1)
        segs = [OUT / f"seg{i}.mp4" for i in range(N)]
        procs = [subprocess.Popen([sys.executable, __file__, "segment", str(cuts[i]), str(cuts[i + 1]), str(segs[i])]) for i in range(N)]
        codes = [p.wait() for p in procs]
        if any(codes):
            raise SystemExit(f"segment failed {codes}")
        lst = OUT / "list.txt"
        lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(OUT / "video.mp4")], check=True)
        # score: three cues crossfading at chapter turns, under the voice, rising on the end screen
        t1, t2, tend = T["first"] - 1, T["strangest"] - 1, T["end_voice"]
        mix = (f"[1]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)}[v];"
               f"[2]atrim=0:{t1 + 3:.2f},afade=t=in:d=2,afade=t=out:st={t1:.2f}:d=3,volume=0.075[a];"
               f"[3]atrim=0:{t2 - t1 + 3:.2f},afade=t=in:d=3,afade=t=out:st={t2 - t1:.2f}:d=3,volume=0.07,adelay={int(t1 * 1000)}|{int(t1 * 1000)}[b];"
               f"[4]atrim=0:{SECONDS - t2:.2f},afade=t=in:d=3,afade=t=out:st={SECONDS - t2 - 3:.2f}:d=3,"
               f"volume='if(lt(t,{tend - t2:.2f}),0.07,0.07+0.13*min(1,(t-{tend - t2:.2f})/2))':eval=frame,adelay={int(t2 * 1000)}|{int(t2 * 1000)}[c];"
               "[v][a][b][c]amix=inputs=4:normalize=0:duration=longest,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[out]")
        final = OUT / "why_almost_nobody_lives_in_the_middle_of_nebraska.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(OUT / "video.mp4"), "-i", str(A / "voice.wav"), "-i", str(A / "music_a.flac"),
                        "-i", str(A / "music_b.flac"), "-i", str(A / "music_c.flac"), "-filter_complex", mix, "-map", "0:v", "-map", "[out]",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{SECONDS:.2f}", str(final)], check=True)
        print("done", final)
