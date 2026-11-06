"""The tools a map film's shots are made of: timing from the narrator's words, type, camera moves, map overlays.
A production's film.py imports these and only says what happens when."""
import json
import os
import pickle
import re
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio.core.settings import ROOT

W, H, FPS, LEAD, TAIL, XF = 1920, 1080, 30, 0.7, 20.0, 0.7
BW, BH = 3840, 2160
BOLD = str(ROOT / "assets" / "fonts" / "BarlowSemiCondensed-SemiBold.ttf")
MED = str(ROOT / "assets" / "fonts" / "BarlowSemiCondensed-Medium.ttf")
AMBER = (64, 183, 244)
INK = (38, 24, 16)
SNOW = (240, 243, 247)
WATER = (214, 150, 74)
cv2.setNumThreads(2)


class Paths:
    """Where one production's made files live. Set once per process by the renderer."""
    work: Path = None

    @classmethod
    def use(cls, work: str | Path) -> None:
        cls.work = Path(work)
        (cls.work / "out").mkdir(parents=True, exist_ok=True)

    @classmethod
    def sub(cls, name: str) -> Path:
        if cls.work is None:
            cls.use(os.environ["STUDIO_WORK"])
        return cls.work / name


def cache() -> Path:
    return Paths.sub("cache")


def media() -> Path:
    return Paths.sub("media")


def audio() -> Path:
    return Paths.sub("audio")


# ------------------------------------------------------------ the narrator drives every cue
def _tokens(s: str) -> list[str]:
    return [w for w in (re.sub(r"[^a-z0-9]", "", x.lower()) for x in s.replace("-", " ").split()) if w]


def align(script: str, words: list[dict]) -> np.ndarray:
    """(script word index, seconds) pairs. A year whisper wrote in digits, or a word it misheard, only blurs the timing locally."""
    a = _tokens(script)
    b = [re.sub(r"[^a-z0-9]", "", w["word"].replace("-", " ").lower()) for w in words]
    return np.array([(m.a + k, words[m.b + k]["start"]) for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
                     for k in range(m.size)], np.float64)


def find_cues(script: str, words: list[dict], phrases: list[tuple[str, str]], lead: float = LEAD) -> dict[str, float]:
    """Each phrase must appear in the script, in order. Returns name -> seconds in the finished film."""
    toks, anchors = _tokens(script), align(script, words)
    out, at = {}, 0
    for name, phrase in phrases:
        want = _tokens(phrase)
        for i in range(at, len(toks) - len(want) + 1):
            if toks[i:i + len(want)] == want:
                out[name] = float(np.interp(i, anchors[:, 0], anchors[:, 1])) + lead
                at = i + 1
                break
        else:
            raise ValueError(f"cue not in script: {name} '{phrase}' after {toks[at:at + 12]}")
    return out


def load_cues(phrases):
    """The film's cue times and its length, from this production's narration."""
    w = json.loads((audio() / "words.json").read_text())
    t = find_cues((audio() / "script.txt").read_text(encoding="utf-8"), w["words"], phrases)
    t["end_voice"] = w["seconds"] + LEAD
    return t, w["seconds"] + LEAD + TAIL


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
    """Every picture and number carries its credit, in the same place."""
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
        p = cache() / name
        a = cv2.imdecode(np.fromfile(str(p), np.uint8), flags)
        if a is None:
            raise FileNotFoundError(p)
        _img[name] = a
    return _img[name]


def memo(key, make):
    """Keeps a picture made once per process, such as noise or a drawn diagram."""
    if key not in _img:
        _img[key] = make()
    return _img[key]


def photo(name, crop=(0, 0, 1, 1)):
    key = ("photo", name, crop)
    if key not in _img:
        a = cv2.imdecode(np.fromfile(str(media() / name), np.uint8), cv2.IMREAD_COLOR)
        if a is None:
            raise FileNotFoundError(media() / name)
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
    """A photograph with a slow, linear move: no settling at the ends."""
    p = photo(name, crop)
    h, w = p.shape[:2]
    base = max(W / w, H / h)
    k = np.clip((t - t0) / max(0.1, t1 - t0), 0, 1)
    z = base * (z0 + (z1 - z0) * k)
    fr, _ = view(p, z, w * (fx0 + (fx1 - fx0) * k), h * (fy0 + (fy1 - fy0) * k), cv2.INTER_CUBIC)
    return fr


_vec = None


def vec():
    global _vec
    if _vec is None:
        with open(cache() / "vectors.pkl", "rb") as f:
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


# ------------------------------------------------------------ the timeline
def compose(shots, seconds, t):
    """shots: (start, fn(t)) in order. Each dissolves into the next; the film fades in and out."""
    fr = None
    for i, (start, fn) in enumerate(shots):
        nxt = shots[i + 1][0] if i + 1 < len(shots) else 1e9
        if start <= t < nxt:
            fr = fn(t)
            if t > nxt - XF:
                g = shots[i + 1][1](t)
                k = ease((t - (nxt - XF)) / XF)
                fr = cv2.addWeighted(g, k, fr, 1 - k, 0)
            break
    if fr is None:
        raise ValueError(f"no shot at {t}")
    fade = min(rise(t, 0, 0.8), 1 - rise(t, seconds - 1.2, 1.1))
    return (fr.astype(np.float32) * fade).astype(np.uint8) if fade < 1 else fr
