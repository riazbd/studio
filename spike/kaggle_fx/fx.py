# Spike (throwaway): still image -> parallax + cinemagraph + depth-aware weather/light effects, on a Kaggle T4.
import glob, json, math, os, subprocess, sys, time, urllib.request

def sh(c):
    print("$", c, flush=True)
    return subprocess.run(c, shell=True).returncode

sh(f"{sys.executable} -m pip install -q spandrel imageio-ffmpeg")

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

T0 = time.time()
dev = "cuda"
OUT = "/kaggle/working"
RW, RH = 2880, 1620          # render resolution (supersampled)
OW, OH = 1920, 1080          # output
S = RW / OW                  # render px per output px
FPS = 30
CONFIG = json.loads(globals().get("FX_CONFIG_JSON", "{}"))  # prepended at push time

def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)

def fetch(url, path):
    if not os.path.exists(path):
        urllib.request.urlretrieve(url, path)
    return path

# ---------------------------------------------------------------- models (loaded once)
import spandrel
esr = spandrel.ModelLoader().load_from_file(fetch(
    "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
    f"{OUT}/esr.pth")).to(dev).eval().half()
lama = torch.jit.load(fetch("https://github.com/enesmsahin/simple-lama-inpainting/releases/download/v0.1.0/big-lama.pt",
                            f"{OUT}/big-lama.pt"), map_location=dev).eval()
from transformers import pipeline, AutoImageProcessor, Mask2FormerForUniversalSegmentation
depth_pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
SEG = "facebook/mask2former-swin-large-ade-semantic"
seg_proc = AutoImageProcessor.from_pretrained(SEG)
seg_model = Mask2FormerForUniversalSegmentation.from_pretrained(SEG).to(dev).eval()
LABELS = {i: l.split(";")[0].strip().lower() for i, l in seg_model.config.id2label.items()}
log("models ready")

def upscale(im):
    x = torch.from_numpy(np.asarray(im)).permute(2, 0, 1)[None].float().div(255).to(dev).half()
    tile, pad, s = 384, 16, 4
    _, _, h, w = x.shape
    out = torch.zeros(1, 3, h * s, w * s, device=dev, dtype=torch.half)
    with torch.no_grad():
        for y in range(0, h, tile):
            for xx in range(0, w, tile):
                y0, x0 = max(y - pad, 0), max(xx - pad, 0)
                y1, x1 = min(y + tile + pad, h), min(xx + tile + pad, w)
                o = esr(x[:, :, y0:y1, x0:x1])
                ty, tx = (y - y0) * s, (xx - x0) * s
                th, tw = min(tile, h - y) * s, min(tile, w - xx) * s
                out[:, :, y * s:y * s + th, xx * s:xx * s + tw] = o[:, :, ty:ty + th, tx:tx + tw]
    arr = out[0].float().clamp(0, 1).permute(1, 2, 0).cpu().numpy()
    return Image.fromarray((arr * 255).round().astype(np.uint8))

def lama_fill(img_u8, hole_u8, work_w=1440):
    """LaMa inpaint at reduced size; returns full-size RGB uint8 with the hole filled."""
    h, w = img_u8.shape[:2]
    ww, hh = work_w, int(round(work_w * h / w / 8) * 8)
    im = cv2.resize(img_u8, (ww, hh), interpolation=cv2.INTER_AREA)
    m = cv2.resize(hole_u8, (ww, hh), interpolation=cv2.INTER_NEAREST)
    ti = torch.from_numpy(im).permute(2, 0, 1)[None].float().div(255).to(dev)
    tm = torch.from_numpy((m > 127).astype(np.float32))[None, None].to(dev)
    with torch.no_grad():
        res = lama(ti, tm)[0].permute(1, 2, 0).clamp(0, 1).cpu().numpy()
    res = cv2.resize((res * 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
    return np.where((hole_u8 > 127)[..., None], res, img_u8)

def periodic_noise(h, w, scale, seed):
    """Smooth, seamlessly tiling noise in [0,1] (low-pass random spectrum)."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    spec = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) * np.exp(-(f * scale) ** 2)
    n = np.fft.irfft2(spec, s=(h, w)).astype(np.float32)
    return (n - n.min()) / (n.max() - n.min() + 1e-6)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- painted-weather removal
def _line_kernel(length, angle_deg):
    k = np.zeros((length, length), np.uint8)
    c = length // 2
    dx, dy = np.sin(np.radians(angle_deg)) * c, np.cos(np.radians(angle_deg)) * c
    cv2.line(k, (int(round(c - dx)), int(round(c - dy))), (int(round(c + dx)), int(round(c + dy))), 1, 1)
    return k


def rain_mask(rgb_u8, max_tilt=35, min_len=17, thresh=10, protect=None):
    """Bright, thin, long, unsaturated lines that all share the image's dominant rain angle -> painted rain.
    protect: optional uint8 mask (houses, windows) never to be touched."""
    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    thin = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    sat = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2HSV)[..., 1]
    angles = list(range(-max_tilt, max_tilt + 1, 5))
    resp = np.stack([cv2.morphologyEx(thin, cv2.MORPH_OPEN, _line_kernel(min_len, a)) for a in angles])
    upper = slice(0, gray.shape[0] // 2)                       # rain is clearest against the sky
    votes = [((r[upper] > thresh) & (sat[upper] < 80)).sum() for r in resp]
    k = int(np.argmax(votes))
    keep = [i for i, a in enumerate(angles) if abs(a - angles[k]) <= 10]
    m = ((resp[keep].max(0) > thresh) & (sat < 80)).astype(np.uint8)
    # drop long continuous lines (roof edges, poles, planks): painted rain strokes are short
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    ok = np.zeros(n, bool)
    w_, h_ = st[1:, cv2.CC_STAT_WIDTH].astype(np.float32), st[1:, cv2.CC_STAT_HEIGHT].astype(np.float32)
    short = np.maximum(w_, h_) < 0.12 * gray.shape[0]
    # long strokes are rain only if their slant matches the rain angle (planks and poles are vertical, roofs diagonal)
    slant_ok = np.abs(w_ / np.maximum(h_, 1) - abs(np.tan(np.radians(angles[k])))) < 0.18
    thin = st[1:, cv2.CC_STAT_AREA] / np.maximum(np.hypot(w_, h_), 1) < 4.5
    ok[1:] = short | (slant_ok & thin & (np.maximum(w_, h_) < 0.45 * gray.shape[0]))
    m = ok[lab].astype(np.uint8)
    if protect is not None:
        m[protect > 0] = 0
    return cv2.dilate(m, np.ones((3, 3), np.uint8)) * 255, angles[k]


def snow_mask(rgb_u8, max_r=4, thresh=14):
    """Small bright round dots on darker surroundings -> painted snowflakes (not used on night skies: stars)."""
    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    dots = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * max_r + 3,) * 2))
    m = (dots > thresh).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros(n, bool)
    for i in range(1, n):
        w, h, area = st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT], st[i, cv2.CC_STAT_AREA]
        keep[i] = w <= 2 * max_r + 2 and h <= 2 * max_r + 2 and 0.5 < w / max(h, 1) < 2.0 and area >= 2
    return cv2.dilate(keep[lab].astype(np.uint8), np.ones((3, 3), np.uint8)) * 255


# ---------------------------------------------------------------- per-scene analysis
SOLID = {"wall", "building", "ceiling", "bed", "windowpane", "cabinet", "door", "table", "chair", "car", "painting", "sofa",
         "shelf", "house", "mirror", "armchair", "seat", "fence", "desk", "rock", "wardrobe", "lamp", "bathtub", "railing",
         "base", "box", "column", "signboard", "chest of drawers", "counter", "sink", "skyscraper", "fireplace",
         "refrigerator", "grandstand", "stairs", "case", "pool table", "screen door", "stairway", "bridge", "bookcase",
         "blind", "coffee table", "toilet", "book", "bench", "countertop", "stove", "kitchen island", "computer",
         "swivel chair", "boat", "bar", "arcade machine", "hovel", "bus", "truck", "tower", "chandelier", "awning",
         "streetlight", "booth", "television receiver", "airplane", "pole", "bannister", "escalator", "ottoman", "bottle",
         "buffet", "poster", "stage", "van", "ship", "conveyer belt", "washer", "stool", "barrel", "minibike", "cradle",
         "oven", "step", "tank", "microwave", "pot", "bicycle", "dishwasher", "screen", "sculpture", "hood", "sconce",
         "vase", "traffic light", "tray", "ashcan", "pier", "crt screen", "plate", "monitor", "bulletin board", "shower",
         "radiator", "glass", "clock"}


def analyse(path, clean=()):
    img0 = Image.open(path).convert("RGB")
    w0, h0 = img0.size     # trim the painted paper border some watercolor images get, keep 16:9
    mx, my = int(w0 * 0.03), int(h0 * 0.03)
    img0 = img0.crop((mx, my, w0 - mx, h0 - my))
    removed = 0.0
    if clean:
        with torch.no_grad():
            inp0 = seg_proc(images=img0, return_tensors="pt").to(dev)
            seg0 = seg_proc.post_process_semantic_segmentation(seg_model(**inp0), target_sizes=[(img0.height, img0.width)])[0].cpu().numpy()
        guard = [i for i, l in LABELS.items() if l in ("house", "building", "windowpane", "person", "animal", "lamp", "door", "sconce")]
        protect = cv2.dilate(np.isin(seg0, guard).astype(np.uint8), np.ones((5, 5), np.uint8))
        arr = np.asarray(img0).copy()
        hole = np.zeros(arr.shape[:2], np.uint8)
        if "rain" in clean:
            hole |= rain_mask(arr, thresh=6, protect=protect)[0]
        if "snow" in clean:
            sm = snow_mask(arr); sm[protect > 0] = 0; hole |= sm
        removed = float((hole > 0).mean())
        if removed > 0:
            arr = lama_fill(arr, hole, work_w=min(1440, arr.shape[1] // 8 * 8))
            img0 = Image.fromarray(arr)
        img0.save(f"{OUT}/{os.path.basename(path).rsplit('.', 1)[0]}_cleaned.png")
    master = upscale(img0).resize((RW, RH), Image.LANCZOS)
    M = np.asarray(master)
    # depth: 1 = near; close thin gaps so clumps move as one, then smooth hard
    d = depth_pipe(img0.resize((1288, 728)))["predicted_depth"].squeeze().float().cpu().numpy()
    d = cv2.resize(d, (RW, RH), interpolation=cv2.INTER_CUBIC)
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)
    d = cv2.morphologyEx(d, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    d = cv2.GaussianBlur(d, (0, 0), 14)
    with torch.no_grad():
        inp = seg_proc(images=img0, return_tensors="pt").to(dev)
        seg = seg_proc.post_process_semantic_segmentation(seg_model(**inp), target_sizes=[(RH, RW)])[0].cpu().numpy()
    present = sorted({LABELS[i] for i in np.unique(seg)})

    def mask_of(words, blur=6, erode=0):
        ids = [i for i, l in LABELS.items() if l in words]
        m = np.isin(seg, ids).astype(np.uint8)
        if erode:
            m = cv2.erode(m, np.ones((erode, erode), np.uint8))
        m = m.astype(np.float32)
        return cv2.GaussianBlur(m, (0, 0), blur) if blur else m

    def drop_small(m, frac=0.01):
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))
        keep = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > frac * m.size]
        return np.isin(lab, keep).astype(np.float32)

    A = {}
    outdoor = any(l in present for l in ("tree", "mountain", "sky", "hill", "field", "grass", "sea", "river"))
    hsv = cv2.cvtColor(M, cv2.COLOR_RGB2HSV)
    vegetal = ((hsv[..., 0] >= 15) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 60)).astype(np.uint8)   # yellow..green, saturated
    ground_ids = [i for i, l in LABELS.items() if l in ("floor", "earth", "ground", "land")]
    grass_extra = (np.isin(seg, ground_ids) & (vegetal > 0)).astype(np.uint8) if outdoor else np.zeros_like(vegetal)
    grass_extra = cv2.morphologyEx(grass_extra, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    if grass_extra.sum():
        grass_extra = cv2.erode(grass_extra, np.ones((31, 31), np.uint8)).astype(np.float32)
        grass_extra = cv2.GaussianBlur(grass_extra, (0, 0), 10)
    A["grass"] = np.clip(mask_of({"grass", "field", "plant", "flower"}, blur=10, erode=31) + grass_extra, 0, 1)
    A["tree"] = mask_of({"tree", "palm"}, blur=8, erode=21)
    sky_hard = drop_small(mask_of({"sky", "cloud"}, blur=0, erode=13))
    # never treat green things as sky (thin pine tips get labelled sky and would drift away with the clouds)
    greenish = ((hsv[..., 0] >= 33) & (hsv[..., 0] <= 90) & (hsv[..., 1] > 45)).astype(np.uint8)
    greenish = cv2.dilate(greenish, np.ones((15, 15), np.uint8))
    sky_hard = drop_small(cv2.erode((sky_hard * (1 - greenish)).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32))
    if outdoor and sky_hard.sum() < 0.02 * sky_hard.size:
        # segmenter missed the sky: take wall/ceiling-labelled regions touching the top edge, upper half only
        cand = np.isin(seg, [i for i, l in LABELS.items() if l in ("wall", "ceiling", "building")]).astype(np.uint8)
        cand[int(RH * 0.6):] = 0
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(cand)
        top_ids = [i for i in range(1, n_) if st_[i, cv2.CC_STAT_TOP] == 0]
        sky_hard = drop_small(cv2.erode(np.isin(lab_, top_ids).astype(np.uint8), np.ones((13, 13), np.uint8)).astype(np.float32))
        if sky_hard.sum():
            present = present + ["sky(fallback)"]
    A["sky"] = cv2.GaussianBlur(sky_hard, (0, 0), 1.5)
    A["water"] = mask_of({"water", "river", "sea", "lake", "pool"}, blur=4, erode=9)
    person = mask_of({"person"}, blur=0) + mask_of({"animal"}, blur=0)
    A["figures"] = np.clip(person, 0, 1)                 # people and animals: each its own card in the multiplane split
    A["keep"] = 1 - np.clip(cv2.GaussianBlur(cv2.dilate(person, np.ones((25, 25), np.uint8)), (0, 0), 8), 0, 1)
    A["window"] = np.clip(mask_of({"windowpane"}, blur=6) + A["sky"], 0, 1)
    # everything solid the segmenter sees (built, carved, furniture, vehicles, frames): it never bends, whatever an
    # effect or the vision step says. Not ground, plants, water, sky, people, animals, cloth (curtain, flag, rug...)
    A["solid"] = mask_of(SOLID, blur=0)
    # warm light sources: lamps/windows/lanterns, or bright warm blobs in a darkish picture
    f = M.astype(np.float32) / 255
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    warm = (lum > 0.62) & (f[..., 0] > f[..., 2] * 1.25)
    dark_scene = lum.mean() < 0.42
    lights = (warm & dark_scene).astype(np.uint8) | (mask_of({"lamp", "light", "candle", "chandelier", "sconce"}, blur=0) > 0.5)
    lights = cv2.morphologyEx(lights.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(np.float32)
    A["light"] = np.clip(cv2.GaussianBlur(lights, (0, 0), 6) * 1.0 + cv2.GaussianBlur(lights, (0, 0), 45) * 6.0, 0, 1.5)
    # sky layer with everything that is not open sky inpainted by LaMa, so clouds can drift behind trees and roofs
    if sky_hard.sum() > 0.02 * sky_hard.size:
        hole = cv2.dilate((sky_hard < 0.5).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))
        sky_layer = lama_fill(M, hole)
    else:
        sky_layer = M
    A["depth"] = d
    info = {"present": present, "dark": bool(dark_scene), "light_px": int(lights.sum()), "painted_weather_removed": round(removed, 4)}
    # debug overlay
    ov = f * 0.55
    for k, c in [("grass", (0, 1, 0)), ("tree", (1, 1, 0)), ("sky", (0, .6, 1)), ("water", (0, 0, 1)), ("light", (1, .4, 0))]:
        ov += np.clip(A[k], 0, 1)[..., None] * np.array(c, np.float32) * 0.45
    ov += (1 - A["keep"])[..., None] * np.array((1, 0, 0), np.float32) * 0.45
    return master, sky_layer, A, info, np.clip(ov, 0, 1)

# ---------------------------------------------------------------- effects (output space, numpy float32)
class FX:
    def __init__(self, cfg, A, seed):
        self.cfg, self.rng = cfg, np.random.default_rng(seed)
        r = self.rng
        self.noise1 = periodic_noise(OH // 2, OW // 2, 60, seed)       # cloud shadows
        self.noise2 = periodic_noise(OH // 2, OW // 2, 25, seed + 1)   # fog
        if "rain" in cfg:
            n = cfg["rain"].get("n", 1200)
            self.rain = np.stack([r.uniform(0, OW, n), r.uniform(-OH, OH, n), r.uniform(0.05, 1, n) ** 0.8], 1)
            self.ripples = []
        if "snow" in cfg:
            n = cfg["snow"].get("n", 900)
            self.snow = np.stack([r.uniform(0, OW, n), r.uniform(-OH, OH, n), r.uniform(0.05, 1, n) ** 0.9, r.uniform(0, 6.28, n)], 1)
        if "leaves" in cfg:
            n = cfg["leaves"].get("n", 50)
            self.leaves = np.stack([r.uniform(0, OW, n), r.uniform(-OH, OH, n), r.uniform(0.3, 1, n), r.uniform(0, 6.28, n),
                                    r.uniform(1.5, 4, n), r.integers(0, 100, n)], 1)
        if "fireflies" in cfg:
            n = cfg["fireflies"].get("n", 80)
            ys_, xs_ = np.nonzero((A["sky"] < 0.3) & (np.arange(RH)[:, None] > RH * 0.35))
            pick = r.integers(0, len(xs_), n)
            px, py = xs_[pick].astype(np.float32), ys_[pick].astype(np.float32)
            self.ff = np.stack([px, py, A["depth"][py.astype(int), px.astype(int)], r.uniform(0, 6.28, n), r.uniform(0, 6.28, n),
                                r.uniform(0.15, 0.45, n), r.uniform(0.3, 1.0, n)], 1)
        if "stars" in cfg:
            n = cfg["stars"].get("n", 150)
            ys_, xs_ = np.nonzero(A["sky"] > 0.9)
            pick = r.integers(0, len(xs_), n) if len(xs_) else np.zeros(0, int)
            self.stars = np.stack([xs_[pick], ys_[pick], r.uniform(0.3, 1, len(pick)), r.uniform(0, 6.28, len(pick)), r.uniform(1, 4, len(pick))], 1)
        if "ripples" in cfg or "rain" in cfg:
            ys_, xs_ = np.nonzero(A["water"] > 0.6)
            self.water_pts = np.stack([xs_, ys_], 1)[::7] if len(xs_) else np.zeros((0, 2))
            self.ripples = []
        if "godrays" in cfg:
            g = cfg["godrays"]
            yy, xx = np.mgrid[0:OH:4, 0:OW:4].astype(np.float32)   # rays are soft: compute at 1/4 size
            ox, oy = g.get("origin", (-0.1, -0.2))
            ang = np.arctan2(yy - oy * OH, xx - ox * OW)
            dist = np.hypot(yy - oy * OH, xx - ox * OW) / OW
            self.ray_ang, self.ray_fall = ang, np.exp(-dist * 1.1)
            self.ray_centres = r.uniform(ang.min(), ang.max(), 7)
            self.ray_widths = r.uniform(0.015, 0.05, 7)
            self.dust = np.stack([r.uniform(0, OW, 140), r.uniform(0, OH, 140), r.uniform(0, 6.28, 140), r.uniform(0.6, 2.2, 140)], 1)
        if "lightning" in cfg:
            lc = cfg["lightning"]
            secs = lc.get("seconds", 10)
            times = lc.get("times") or sorted(r.uniform(0.8, secs - 1.2, lc.get("count", 3)).tolist())
            self.bolts = []
            for k, t0 in enumerate(times):
                kind = "bolt" if (k == 0 or r.random() < 0.45) else "sheet"
                ev = {"t0": t0, "kind": kind, "x": r.uniform(0.12, 0.88) * OW, "y": r.uniform(0.08, 0.3) * OH,
                      "rad": r.uniform(250, 480), "amp": r.uniform(0.7, 1.0)}
                if kind == "bolt":
                    def branch(x, y, y_end, step, spread):
                        pts = [(x, y)]
                        while y < y_end:
                            x += r.normal(0, spread); y += r.uniform(step * 0.5, step * 1.3); pts.append((x, y))
                        return np.array(pts, np.int32)
                    main = branch(ev["x"], 0.0, r.uniform(0.38, 0.62) * OH, 34, 26)
                    kids = []
                    for idx in r.choice(len(main), size=min(4, len(main) - 1), replace=False):
                        bx, by = main[idx]
                        kid = branch(float(bx), float(by), by + r.uniform(70, 200), 22, 20)
                        kid[:, 0] += (np.arange(len(kid)) * r.choice([-1, 1]) * r.uniform(6, 14)).astype(np.int32)
                        kids.append(kid)
                    ev["main"], ev["kids"] = main, kids
                self.bolts.append(ev)
        self.last_t = 0.0

    def apply(self, fr, aux, t, cam_fwd):
        cfg, dt = self.cfg, 1.0 / FPS
        depth, sky, water, light, window = aux
        H, W = OH, OW
        warm = np.array([1.0, 0.85, 0.55], np.float32)

        if "cloud_shadows" in cfg:
            c = cfg["cloud_shadows"]
            n = np.roll(self.noise1, (int(t * 6), int(t * 22)), (0, 1))
            n = cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR)
            shade = 1 - c.get("strength", 0.18) * smoothstep(0.45, 0.75, n) * (1 - sky)
            fr *= shade[..., None]

        if "godrays" in cfg:
            g = cfg["godrays"]
            rays = np.zeros(self.ray_ang.shape, np.float32)
            for c0, w0 in zip(self.ray_centres, self.ray_widths):
                c1 = c0 + 0.01 * math.sin(t * 0.3 + c0 * 10)
                rays += np.exp(-((self.ray_ang - c1) / w0) ** 2)
            rays = cv2.resize(rays * self.ray_fall, (W, H), interpolation=cv2.INTER_LINEAR)
            rays *= (0.8 + 0.2 * math.sin(t * 0.7)) * (1 - 0.6 * depth)
            fr += (rays * g.get("strength", 0.12))[..., None] * warm
            # dust motes floating in the beams
            dl = np.zeros((H, W), np.float32)
            for d_ in self.dust:
                x = (d_[0] + 6 * math.sin(t * 0.4 + d_[2]) + t * 4) % W
                y = (d_[1] + 4 * math.sin(t * 0.3 + d_[2] * 2) - t * 2) % H
                a = rays[int(y), int(x)] * (0.5 + 0.5 * math.sin(t * 2 + d_[2]))
                cv2.circle(dl, (int(x), int(y)), int(d_[3]), float(a), -1, cv2.LINE_AA)
            fr += cv2.GaussianBlur(dl, (0, 0), 0.8)[..., None] * warm * 0.9

        if "fog" in cfg:
            fg = cfg["fog"]
            n = np.roll(self.noise2, int(t * 10), 1)
            n = cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR)
            a = fg.get("strength", 0.15) * (0.5 + n) * (0.35 + 0.65 * (1 - depth))
            col = np.array(fg.get("color", (0.85, 0.88, 0.92)), np.float32)
            fr = fr * (1 - a[..., None]) + col * a[..., None]

        if "light_flicker" in cfg and light.max() > 0.01:
            k = cfg["light_flicker"].get("amount", 0.07)
            f = (math.sin(t * 2 * math.pi * 1.7) + 0.5 * math.sin(t * 2 * math.pi * 4.3 + 1) + 0.3 * math.sin(t * 2 * math.pi * 9.1 + 2)) / 1.8
            fr *= (1 + k * f * np.clip(light, 0, 1.5))[..., None]

        if "stars" in cfg and len(self.stars):
            sl = np.zeros((H, W), np.float32)
            for s_ in self.stars:
                x, y = cam_fwd(s_[0], s_[1], 0.0)
                if 0 <= x < W and 0 <= y < H:
                    b = s_[2] * (0.55 + 0.45 * math.sin(t * s_[4] + s_[3]))
                    cv2.circle(sl, (int(x), int(y)), 1, float(b), -1, cv2.LINE_AA)
            # one shooting star
            ts = cfg["stars"].get("shooting_at", 4.0)
            if ts <= t <= ts + 0.7:
                u = (t - ts) / 0.7
                x0, y0 = W * 0.25 + u * W * 0.35, H * 0.08 + u * H * 0.12
                for j in range(12):
                    cv2.line(sl, (int(x0 - j * 9), int(y0 - j * 3)), (int(x0 - (j + 1) * 9), int(y0 - (j + 1) * 3)),
                             float((1 - j / 12) * (1 - abs(2 * u - 1))), 2, cv2.LINE_AA)
            sl = (sl + cv2.GaussianBlur(sl, (0, 0), 2) * 1.5) * sky
            fr += sl[..., None] * np.array([0.9, 0.95, 1.0], np.float32)

        if "fireflies" in cfg:
            fl = np.zeros((H, W), np.float32)
            for f_ in self.ff:
                wx = f_[0] + 40 * S * math.sin(t * f_[5] + f_[3]) + 20 * S * math.sin(t * f_[5] * 2.3 + f_[4])
                wy = f_[1] + 18 * S * math.sin(t * f_[5] * 1.3 + f_[4]) - 6 * S * t * f_[6]
                x, y = cam_fwd(wx, wy, f_[2])
                if not (0 <= x < W and 0 <= y < H):
                    continue
                if f_[2] < depth[int(y), int(x)] - 0.06:
                    continue  # behind nearer grass
                b = max(0.0, math.sin(t * (0.8 + f_[6]) + f_[3]) * 1.6 - 0.4) ** 1.5
                cv2.circle(fl, (int(x), int(y)), 2 + int(2.5 * f_[6]), float(b), -1, cv2.LINE_AA)
            glow = cv2.GaussianBlur(fl, (0, 0), 11) * 9 + cv2.GaussianBlur(fl, (0, 0), 3) * 2.0
            fr += (fl + glow)[..., None] * np.array([1.0, 0.95, 0.45], np.float32) * cfg["fireflies"].get("strength", 0.9)

        if "rain" in cfg:
            rc = cfg["rain"]
            speed, ang = rc.get("speed", 1400), math.radians(rc.get("angle", 10))
            P = self.rain
            P[:, 1] += speed * (0.35 + 0.65 * P[:, 2]) * dt
            P[:, 0] += math.tan(ang) * speed * (0.35 + 0.65 * P[:, 2]) * dt
            wrap = P[:, 1] > H
            P[wrap, 1] -= H + 200; P[:, 0] %= W
            gate = window if rc.get("only_window") else np.ones_like(depth)
            layers = []
            for lo, hi, thick, a in [(0, 0.4, 1, 0.35), (0.4, 0.75, 1, 0.6), (0.75, 1.01, 2, 0.85)]:
                L = np.zeros((H, W), np.float32)
                sel = P[(P[:, 2] >= lo) & (P[:, 2] < hi)]
                segs = []
                for x, y, p in sel:
                    if not (0 <= y < H):
                        continue
                    if p < depth[int(y), int(x)] - 0.05:
                        continue
                    ln = rc.get("length", 28) * (0.3 + 0.7 * p)
                    segs.append(np.array([[x, y], [x - math.sin(ang) * ln, y - math.cos(ang) * ln]], np.int32))
                if segs:
                    cv2.polylines(L, segs, False, a, thick, cv2.LINE_AA)
                layers.append(cv2.GaussianBlur(L, (0, 0), 1.2) if lo == 0 else L)
            R = sum(layers) * gate * rc.get("alpha", 0.4)
            col = np.array(rc.get("color", (0.82, 0.87, 0.95)), np.float32)
            fr = fr * (1 - R[..., None] * 0.5) + col * R[..., None]
            if rc.get("haze", 0):
                fr = fr * (1 - rc["haze"]) + fr.mean(2, keepdims=True) * rc["haze"] * 0.6 + rc["haze"] * 0.4 * col
            # ripples where drops hit water
            if len(self.water_pts):
                for _ in range(rc.get("ripple_rate", 6)):
                    self.ripples.append((self.water_pts[self.rng.integers(len(self.water_pts))], t))
        if hasattr(self, "ripples") and self.ripples:
            rl = np.zeros((H, W), np.float32)
            keep = []
            for (pt, t0) in self.ripples:
                age = t - t0
                if age > 0.6:
                    continue
                keep.append((pt, t0))
                x, y = cam_fwd(pt[0], pt[1], 0.3)
                rad = 2 + age * 22
                cv2.ellipse(rl, (int(x), int(y)), (int(rad), max(1, int(rad * 0.35))), 0, 0, 360, float(1 - age / 0.6), 1, cv2.LINE_AA)
            self.ripples = keep
            fr += (rl * water * 0.18)[..., None]

        if "lightning" in cfg:
            cool = np.array([0.78, 0.84, 1.0], np.float32)
            for ev in self.bolts:
                d = t - ev["t0"]
                if d < 0 or d > 0.7:
                    continue
                # a real strike flickers: main pulse plus two re-strikes
                e = ev["amp"] * (math.exp(-d / 0.07) + (0.65 * math.exp(-(d - 0.13) / 0.06) if d >= 0.13 else 0)
                                 + (0.4 * math.exp(-(d - 0.29) / 0.06) if d >= 0.29 else 0))
                if ev["kind"] == "bolt":
                    if d < 0.36:
                        bl = np.zeros((H, W), np.float32)
                        cv2.polylines(bl, [ev["main"]], False, 1.0, 2, cv2.LINE_AA)
                        cv2.polylines(bl, ev["kids"], False, 0.8, 1, cv2.LINE_AA)
                        bl = (bl + cv2.GaussianBlur(bl, (0, 0), 3) * 0.9 + cv2.GaussianBlur(bl, (0, 0), 18) * 1.6) * sky * min(1.0, e)
                        fr += bl[..., None] * cool
                    fr += (e * (0.42 * sky + 0.14))[..., None] * cool
                else:  # sheet lightning: clouds light up from inside, no visible bolt
                    yy, xx = np.ogrid[0:H, 0:W]
                    blob = np.exp(-(((xx - ev["x"]) ** 2 + (yy - ev["y"]) ** 2) / (2 * ev["rad"] ** 2))).astype(np.float32)
                    clouds = cv2.resize(self.noise2, (W, H), interpolation=cv2.INTER_LINEAR)
                    fr += (e * (0.55 * blob * (0.4 + clouds) * sky + 0.06))[..., None] * cool

        if "snow" in cfg:
            sc = cfg["snow"]
            P = self.snow
            P[:, 1] += (18 + 55 * P[:, 2]) * dt * sc.get("speed", 1.0)
            P[:, 0] += (sc.get("wind", 10) + 14 * np.sin(t * 0.9 + P[:, 3])) * dt
            P[P[:, 1] > H, 1] -= H + 40; P[:, 0] %= W
            Lf, Ln = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
            for x, y, p, _ in P:
                if not (0 <= y < H) or p < depth[int(y), int(x)] - 0.05:
                    continue
                r_ = 0.8 + 4.0 * p
                cv2.circle(Ln if p > 0.8 else Lf, (int(x), int(y)), max(1, int(r_)), float(0.55 + 0.45 * p), -1, cv2.LINE_AA)
            Ls = cv2.GaussianBlur(Lf, (0, 0), 0.9) + cv2.GaussianBlur(Ln, (0, 0), 2.5)
            fr = fr + (1 - fr) * np.clip(Ls, 0, 1)[..., None] * 0.9

        if "leaves" in cfg:
            lc = cfg["leaves"]
            pal = np.array(lc.get("palette", [(0.85, 0.35, 0.12), (0.92, 0.55, 0.15), (0.75, 0.2, 0.1), (0.95, 0.75, 0.25)]), np.float32)
            P = self.leaves
            P[:, 1] += (35 + 55 * P[:, 2]) * dt
            P[:, 0] += (lc.get("wind", 40) + 35 * np.sin(t * 1.1 + P[:, 3])) * dt
            P[P[:, 1] > H + 30, 1] -= H + 80; P[:, 0] %= W
            col = np.zeros((H, W, 3), np.float32); al = np.zeros((H, W), np.float32)
            for x, y, p, ph, spin, ci in P:
                if not (-20 <= y < H + 20):
                    continue
                sz = lc.get("size", 1.0) * (5 + 9 * p)
                flip = abs(math.cos(t * spin + ph))
                axes = (int(sz), max(1, int(sz * 0.45 * (0.3 + 0.7 * flip))))
                angle = math.degrees(t * spin * 0.7 + ph)
                c = pal[int(ci) % len(pal)] * (0.75 + 0.25 * flip)
                cv2.ellipse(col, (int(x), int(y)), axes, angle, 0, 360, c.tolist(), -1, cv2.LINE_AA)
                cv2.ellipse(al, (int(x), int(y)), axes, angle, 0, 360, 1.0, -1, cv2.LINE_AA)
            fr = fr * (1 - al[..., None]) + col * al[..., None]

        return np.clip(fr, 0, 1)

# ---------------------------------------------------------------- render
ys, xs = torch.meshgrid(torch.arange(RH, device=dev).float(), torch.arange(RW, device=dev).float(), indexing="ij")

def sample(img, sx, sy, mode="bicubic"):
    g = torch.stack([sx / (RW - 1) * 2 - 1, sy / (RH - 1) * 2 - 1], -1)[None]
    return F.grid_sample(img, g, mode=mode, padding_mode="border", align_corners=True)

def ffmpeg_exe():
    import shutil, imageio_ffmpeg
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

def render_scene(name, cfg):
    path = glob.glob(f"/kaggle/input/**/{cfg['image']}", recursive=True)[0]
    t_a = time.time()
    master, sky_layer, A, info, ov = analyse(path, cfg.get("clean", ()))
    log(name, "analysed", info, f"{time.time() - t_a:.0f}s")
    if cfg.get("export"):
        # half-size copies of everything the effects need, for fast local iteration
        hs = lambda a: cv2.resize(a.astype(np.float32), (OW, OH), interpolation=cv2.INTER_AREA)
        np.savez_compressed(f"{OUT}/{name}_analysis.npz", master=cv2.resize(np.asarray(master), (OW, OH), interpolation=cv2.INTER_AREA),
                            sky_layer=cv2.resize(sky_layer, (OW, OH), interpolation=cv2.INTER_AREA),
                            **{k: hs(v) for k, v in A.items()})
        if cfg.get("export_only"):
            return
    Image.fromarray((ov * 255).astype(np.uint8)).resize((960, 540)).save(f"{OUT}/{name}_masks.png")
    T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
    base = T(master).permute(2, 0, 1)[None] / 255
    skyL = T(sky_layer).permute(2, 0, 1)[None] / 255
    depth = T(A["depth"]); Mg, Mt, Ms, Mw, K = T(A["grass"]), T(A["tree"]), T(A["sky"]), T(A["water"]), T(A["keep"])
    aux_src = torch.stack([depth, Ms, Mw, T(A["light"]), T(A["window"])])[None]
    wind = cfg.get("wind", 1.0)
    sky_speed = cfg.get("sky_speed", 1.0)

    def local_disp(t):
        g1 = torch.sin(2 * math.pi * (xs / (1500 * S) + ys / (4000 * S) - 0.22 * t * (0.7 + 0.3 * wind)))
        g2 = torch.sin(2 * math.pi * (xs / (950 * S) - ys / (3000 * S) - 0.31 * t * (0.7 + 0.3 * wind)) + 1.3)
        gust = 0.7 * g1 + 0.3 * g2
        breathe = 0.7 + 0.3 * math.sin(2 * math.pi * 0.09 * t)
        amp = (0.8 + 3.2 * depth) * S * breathe * wind
        dx = Mg * amp * gust
        dy = Mg * amp * 0.18 * gust.abs()
        sway = torch.sin(2 * math.pi * (0.15 * t * (0.6 + 0.4 * wind) + xs / (2400 * S))) * 1.6 * S * wind
        flutter = torch.sin(2 * math.pi * (0.9 * t + xs / (160 * S) + ys / (210 * S))) * 0.25 * S * min(wind, 1.5)
        dx = dx + Mt * (sway + flutter)
        dy = dy + Mt * flutter * 0.6
        dx = dx + Mw * 0.8 * S * torch.sin(2 * math.pi * (xs / (400 * S) + ys / (45 * S) - 0.25 * t))
        dy = dy + Mw * 0.6 * S * torch.sin(2 * math.pi * (ys / (32 * S) - 0.45 * t + xs / (900 * S)))
        return dx * K, dy * K

    secs = cfg.get("seconds", 10)
    pan_dir = cfg.get("pan", 1)
    fx = FX(cfg.get("fx", {}), A, seed=abs(hash(name)) % 10000)
    out_path = f"{OUT}/{name}.mp4"
    p = subprocess.Popen([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", out_path],
                         stdin=subprocess.PIPE)
    n = int(secs * FPS)
    t_r = time.time()
    with torch.no_grad():
        for i in range(n):
            t = i / FPS
            e = 0.5 - 0.5 * math.cos(math.pi * i / max(n - 1, 1))
            zoom, cx, cy, pan_x = 1.0 + 0.05 * e, RW / 2, RH / 2, pan_dir * (e - 0.5) * 50 * S
            zf = 1 + (zoom - 1) * (0.9 + 0.1 * depth)
            sx = cx + (xs - cx) / zf - pan_x * 0.5 * (depth - 0.35)
            sy = cy + (ys - cy) / zf
            drift = 10 * S * t * sky_speed
            frame_base = Ms[None, None] * sample(skyL, xs - drift, ys) + (1 - Ms[None, None]) * base
            ldx, ldy = local_disp(t)
            fx_ = sx - sample(ldx[None, None], sx, sy)[0, 0]
            fy_ = sy - sample(ldy[None, None], sx, sy)[0, 0]
            fr = F.interpolate(sample(frame_base, fx_, fy_), size=(OH, OW), mode="area")
            au = F.interpolate(sample(aux_src, fx_, fy_, mode="bilinear"), size=(OH, OW), mode="area")
            frame = fr[0].clamp(0, 1).permute(1, 2, 0).cpu().numpy().astype(np.float32)
            aux = au[0].cpu().numpy()

            def cam_fwd(xr, yr, pdepth, zoom=zoom, cx=cx, cy=cy, pan_x=pan_x):
                zz = 1 + (zoom - 1) * (0.9 + 0.1 * pdepth)
                return (cx + (xr - cx + pan_x * 0.5 * (pdepth - 0.35)) * zz) / S, (cy + (yr - cy) * zz) / S

            frame = fx.apply(frame, aux, t, cam_fwd)
            p.stdin.write((frame * 255).round().astype(np.uint8).tobytes())
            if i in (int(n * 0.2), int(n * 0.55), n - 1):
                Image.fromarray((frame * 255).round().astype(np.uint8)).save(f"{OUT}/{name}_f{i:03d}.png")
    p.stdin.close(); p.wait()
    log(name, "rendered", f"{secs}s clip in {time.time() - t_r:.0f}s")

for name, cfg in CONFIG.items():
    try:
        render_scene(name, cfg)
    except Exception as ex:
        import traceback; traceback.print_exc()
        log(name, "FAILED", repr(ex))
    torch.cuda.empty_cache()
log("all done")
