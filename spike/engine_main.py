"""Render a shot from (story intent + Gemini's physical reading of the image). Everything else is derived.
Runs inside the assembled Kaggle kernel (see build_engine.py), after analyse()/upscale()/lama_fill() are defined."""
import math, os, re, subprocess, time

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from derive import derive                                            # local-import
from seasonmodel import CLIMATES                                     # local-import
from fire import FlameLight, make_flipbook                            # local-import
from engine_fx import Birds, Butterflies, Motes, BranchSnow, Leaves, Plume, Rain, Particles, Sky, gblur, scene_light, splat  # local-import
from glass import glass_mask                                         # local-import
from beams import beam_mask                                          # local-import
from rain2 import WindowDrops                                        # local-import
from world import Vegetation, Water, Wind, periodic_noise, sample_wrap            # local-import
import multiplane as _mp

OH, OW, FPS = 1080, 1920, 30


def _to1080(a):
    return cv2.resize(a.astype(np.float32), (OW, OH), interpolation=cv2.INTER_AREA)


def refine_water(master_u8, water, sky):
    """Segmenters call wet mud or a sandy path 'water'. Real water shows a reflection: of the sky (so it shares
    the sky's colours) or, if not, it is at least cool/neutral. Warm earth that matches no sky colour is ground."""
    if water.max() < 0.3:
        return water
    rgb = master_u8.astype(np.float32) / 255
    cand = water > 0.3
    skyp = rgb[sky > 0.8]
    if len(skyp) > 200:
        skyp = skyp[np.random.default_rng(0).choice(len(skyp), min(4000, len(skyp)), replace=False)]
        pal = cv2.kmeans(skyp, 12, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1e-3), 2, cv2.KMEANS_PP_CENTERS)[2]
    else:
        pal = np.zeros((0, 3), np.float32)
    px = rgb[cand]
    near_sky = np.zeros(len(px), bool)
    for c in pal:
        near_sky |= np.linalg.norm(px - c, axis=1) < 0.13
    # rocks, hulls and posts standing in the water are not water: grey-warm and darker than the water around them
    lum = px @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = px.max(1) - px.min(1)
    cool = (px[:, 2] - px[:, 0]) > 0.02
    foam = (lum > 0.72) & (sat < 0.2)
    dark_warm = (lum < np.median(lum) * 0.75) & ~cool
    ok = np.zeros(water.shape, np.float32)
    ok[cand] = ((near_sky | cool | foam) & ~dark_warm).astype(np.float32)
    ok = cv2.morphologyEx(ok, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    ok = cv2.morphologyEx(ok, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats((ok > 0.5).astype(np.uint8))
    keep = np.zeros_like(ok)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 400:
            keep[lab == i] = 1
    keep = cv2.erode(keep, np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(keep, (0, 0), 2) * water


def water_weight(water, master_u8, rigid_small):
    """How much each water pixel may ripple. Inside a small solid thing's box (a tower, a boat) only clearly blue
    water moves; and the ripple fades to nothing over the last 14 px before any edge, so a ripple can never pull
    the pixels of a rock, hull or tower across its own outline (that is what made them wobble)."""
    f = master_u8.astype(np.float32) / 255
    blue = np.clip(((f[..., 2] - f[..., 0]) - 0.02) / 0.06, 0, 1)
    w = water * (1 - rigid_small * (1 - blue))
    hard = (w > 0.5).astype(np.uint8)
    if hard.sum() < 100:
        return np.zeros_like(water)
    dist = cv2.distanceTransform(hard, cv2.DIST_L2, 5)
    return cv2.GaussianBlur(np.clip(dist / 14.0, 0, 1).astype(np.float32), (0, 0), 1.0) * np.clip(w, 0, 1)


def motion_qa(disp, masks, outdoor=True):
    """How far each kind of thing actually swings, measured exactly from the displacement the engine applied
    (camera move excluded). Too little = the scene looks frozen; anything on rigid things = warping."""
    if len(disp) < 4:
        return {}
    D = np.stack(disp)                                               # [T, 2, h, w] in px
    rng_px = np.linalg.norm(D.max(0) - D.min(0), axis=0)
    h, w = rng_px.shape
    res = {}
    for k, v in masks.items():
        mk = cv2.resize(v.cpu().numpy(), (w, h), interpolation=cv2.INTER_AREA) > 0.5
        if mk.sum() > 50:
            res[k] = round(float(np.percentile(rng_px[mk], 90 if k != "rigid" else 99)), 2)
    verdict = []
    if outdoor and res.get("grass", 9) < 2.0:
        verdict.append("grass too still")
    if outdoor and res.get("leaves", 9) < 1.2:
        verdict.append("leaves too still")
    if outdoor and res.get("cloth_hair", 9) < 1.0:
        verdict.append("cloth/hair too still")
    if res.get("rigid", 0) > 0.6:
        verdict.append("rigid things move (warping?)")
    res["verdict"] = verdict or ["ok"]
    return res


def painted_star_mask(master_u8, sky):
    """Small bright points already painted in the sky: they twinkle where they are (no new stars invented)."""
    g = cv2.cvtColor(master_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    dots = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    m = ((dots > 18) & (sky > 0.8)).astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), 1.0)


SOFT_MATERIALS = ("fabric", "hair", "leaves", "grass", "water", "water_still", "water_flowing", "sea", "steam_source",
                  "smoke_source", "smoke", "steam", "fire", "flame", "fur", "animal", "light_shaft", "sky", "cloud")
RIGID_WORDS = (r"wood|stone|brick|metal|iron|steel|brass|copper|glass|concrete|plaster|tile|roof|house|cabin|hut|shed|"
               r"building|tower|lighthouse|castle|church|wall|dock|pier|jetty|quay|fence|bridge|boat|ship|vessel|hull|"
               r"mast|post|pole|pillar|column|statue|crane|gear|machine|engine|door|window|shutter|chair|table|bench|"
               r"desk|stool|cabinet|shelf|furniture|lamp|lantern|box|book|rock|cliff|boulder|car|cart|wagon|stair|rail")
FIRE_WORDS = r"fire|flame|candle|fireplace|hearth|torch|flare|burner|campfire|bonfire|blaze|brazier|stove"
INDOOR_WORDS = (r"\b(interior|inside|indoors?|room|kitchen|bedroom|hallway|corridor|attic|cellar|basement|study|office|"
                r"jail cell|prison cell|staircase|spiral stair|stairwell|entryway|entrance hall|boardroom|chapel|library|"
                r"tavern|cafe|shop|storeroom|parlou?r|classroom|ward|asylum room)\b")


def is_rigid(r):
    """A region that must never bend: anything solid the vision step named (by material or by what it is)."""
    mat = str(r.get("material", "")).lower()
    if len(r.get("box", []) or []) != 4 or mat in SOFT_MATERIALS:
        return False
    lab = (str(r.get("label", "")) + " " + mat).lower()
    if re.search(FIRE_WORDS + r"|smoke|steam|cloud|sky|water|wave|sea", lab):
        return False
    return mat == "rigid" or bool(re.search(RIGID_WORDS, lab))


DEAD_WORDS = (r"\b(taxiderm\w*|stuffed|mount|mounted|specimens?|skeletons?|bones?|fossils?|statues?|sculpt\w*|carv\w*|"
              r"figurines?|toys?|models?|exhibits?|diorama|paintings?|portraits?|pictures?|posters?|photo\w*|trophy|"
              r"carcass\w*|dead|corpse|plush\w*|ornaments?|effigy|totem|relief|mosaic|tapestry)\b")
# never locked by their box: water, sky, cloud, fire and light have their own effects (they paint, not push pixels).
# A smoke or steam SOURCE that cannot move is locked: it is a chimney, a cup, a radiator; its plume is painted on top.
NOT_SOLID = {"water_still", "water_flowing", "sea", "sky", "cloud", "fire", "light_shaft"}


def is_alive(r):
    """A creature that breathes: an animal the vision step says can move and is alive, whose name is not a stuffed,
    mounted, carved or painted one (a museum's thylacine in its case never breathes)."""
    lab = str(r.get("label", "")).lower()
    return r.get("can_move") is True and r.get("alive", True) is not False and not re.search(DEAD_WORDS, lab)


def box_mask(box, dev, feather=8):
    x0, y0, x1, y1 = box
    X0, X1, Y0, Y1 = x0 * OW, x1 * OW, y0 * OH, y1 * OH
    yy = torch.arange(OH, device=dev).float()[:, None]; xx = torch.arange(OW, device=dev).float()[None]
    return (((xx - X0) / feather).clamp(0, 1) * ((X1 - xx) / feather).clamp(0, 1) * ((yy - Y0) / feather).clamp(0, 1)
            * ((Y1 - yy) / feather).clamp(0, 1))


def motion_lock(desc, rigid_box, solid, dev):
    """Where nothing may move, whatever any effect computes (applied to the final displacement, so no effect, now or
    added later, can bend a solid thing). Three independent witnesses: the solid regions the vision step named,
    every region it said cannot move (minus whatever it said can move inside it: boxes are coarse, and a "roots" box
    may cover the grass growing among them), and the segmenter's own map of walls, frames, furniture, machines and
    the like. Each effect still moves only its own pixels (grass only where the segmenter sees grass)."""
    still = torch.zeros_like(rigid_box)
    loose = torch.zeros_like(rigid_box)
    for r in desc.get("regions", []):
        if len(r.get("box", []) or []) != 4:
            continue
        mat = str(r.get("material", "")).lower()
        if r.get("can_move") is False and mat not in NOT_SOLID:
            still = torch.maximum(still, box_mask(r["box"], dev))
        elif r.get("can_move") is True and (mat in ("grass", "leaves", "fabric", "hair", "fur")
                                            or (mat == "animal" and is_alive(r))):
            loose = torch.maximum(loose, box_mask(r["box"], dev))
    seg = cv2.dilate((solid > 0.5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    seg = torch.from_numpy(cv2.GaussianBlur(seg.astype(np.float32), (0, 0), 2)).float().to(dev)
    return torch.maximum(torch.maximum(rigid_box, still * (1 - loose)), seg).clamp(0, 1)


def is_indoor(desc, prompt="", present=()):
    """Inside a room? The vision step can call a staircase or an entryway 'outdoor' (and rain would fall indoors), so
    the picture's own brief and the segmenter (a ceiling and no sky) can also say so."""
    if desc.get("setting") == "indoor" or desc.get("camera_behind_glass"):
        return True
    # the brief's opening words name the place ("Lantern room interior, ...", "Inside the wheelhouse, ..."); a room
    # mentioned later ("the lighthouse stands ..., its lantern room lit") is only something seen from outside
    head = re.split(r"[;,.:]", (prompt or "").lower(), 1)[0]
    if re.search(INDOOR_WORDS, head) and not re.search(r"\b(roof of|on the roof|balcony|outside|exterior|over|view of)\b", head):
        return True
    return "ceiling" in present and "sky" not in present


OPEN_FIRE = r"fire|flame|fireplace|hearth|campfire|bonfire|blaze|brazier|torch|flare|burner"
ENCLOSED_FLAME = r"lantern|lamp|candle|sconce|chandelier|kerosene|lamplight"


def _inside(pt, b, m=0.02):
    return b[0] - m <= pt[0] <= b[2] + m and b[1] - m <= pt[1] <= b[3] + m


def flame_sources(p, desc):
    """-> (open fires, enclosed flames) as (x0, y0, x1, y1) boxes in 0..1.
    Open fires (a hearth, a campfire, a torch) get dancing flames. A flame inside a lantern, a lamp or a candle's glass
    only wavers in brightness: its tongue is small and the frame's wires and glass cross it, so moving it would bend
    them. Only boxes the vision step drew around the thing itself are used; its flame "points" are often off by a
    whole lantern's width (ep008: a radio and a lantern's brass would have danced)."""
    regs = []
    for r in desc.get("regions", []):
        b = r.get("box", [])
        if len(b) == 4 and (b[2] - b[0]) * (b[3] - b[1]) < 0.25:
            regs.append(((str(r.get("label", "")) + " " + str(r.get("material", ""))).lower(), tuple(float(v) for v in b)))
    points = [(float(fl.get("x", 0.5)), float(fl.get("y", 0.5))) for fl in p["flames"]]
    # a plain "lamp" may be electric: it wavers only if the vision step saw a flame at it
    enclosed = [b for lab, b in regs if re.search(ENCLOSED_FLAME, lab)
                and (re.search(r"lantern|candle|oil|kerosene|chandelier", lab) or any(_inside(pt, b, 0.08) for pt in points))]
    fires = [b for lab, b in regs if re.search(OPEN_FIRE, lab) and not re.search(ENCLOSED_FLAME, lab)
             and not any(_inside(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), e) for e in enclosed)]
    return fires, enclosed


def lantern_glows(master_u8, boxes):
    """For each lantern/candle box: the glowing glass (full-frame mask), told from a dusk sky or a white wall beside it
    by its warmth; the biggest warm-bright patch in the box, gaps left by the frame's wires closed."""
    f = master_u8.astype(np.float32) / 255
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    out = []
    for b in boxes:
        x0, y0, x1, y1 = [min(1.0, max(0.0, v)) for v in b]
        X0, X1, Y0, Y1 = int(x0 * OW), int(x1 * OW), int(y0 * OH), int(y1 * OH)
        if X1 - X0 < 4 or Y1 - Y0 < 4:
            continue
        L, Fb = lum[Y0:Y1, X0:X1], f[Y0:Y1, X0:X1]
        hot = ((L > max(0.58, float(np.percentile(L, 85)))) & (Fb[..., 0] > (Fb[..., 2] + 0.02) * 1.3)).astype(np.uint8)
        hot = cv2.morphologyEx(hot, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        n, lab_, st_, _ = cv2.connectedComponentsWithStats(hot)
        if n < 2:
            continue
        hot = lab_ == 1 + int(np.argmax(st_[1:, cv2.CC_STAT_AREA]))
        if hot.sum() < 20:
            continue
        m = np.zeros((OH, OW), np.float32)
        m[Y0:Y1, X0:X1] = hot
        out.append(m)
    return out


def lantern_wires(master_u8, glow):
    """A lantern's wires, bars and frame over its glass: clearly darker than the glowing glass (full-frame mask)."""
    ys, xs = np.nonzero(glow > 0.5)
    m = np.zeros(glow.shape, np.float32)
    if len(xs) < 20:
        return m
    X0, X1, Y0, Y1 = max(0, xs.min() - 20), min(OW, xs.max() + 21), max(0, ys.min() - 20), min(OH, ys.max() + 21)
    lum = master_u8[Y0:Y1, X0:X1].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32) / 255
    glass = float(np.median(lum[glow[Y0:Y1, X0:X1] > 0.5]))
    m[Y0:Y1, X0:X1] = cv2.dilate((lum < glass - 0.15).astype(np.uint8), np.ones((3, 3), np.uint8))
    return m


def flame_mask(master_u8, box):
    """The painted flame itself inside its box: bright, warm, saturated pixels (the tongues of fire)."""
    x0, y0, x1, y1 = [min(1.0, max(0.0, v)) for v in box]
    X0, X1, Y0, Y1 = int(x0 * OW), int(x1 * OW), int(y0 * OH), int(y1 * OH)
    m = np.zeros((OH, OW), np.float32)
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return m, None
    f = master_u8[Y0:Y1, X0:X1].astype(np.float32) / 255
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    sat = f.max(2) - f.min(2)
    # flames are far more saturated and redder than the stone or wood they light (measured on painted fires:
    # flames sat ~0.53, red/blue ~2.3; a firelit wall sat ~0.32, red/blue ~1.5)
    # and the brightest things in their own box: polished brass is as orange as a flame, never as bright
    fire = (lum > max(0.55, float(np.percentile(lum, 70)))) & (f[..., 0] > (f[..., 2] + 0.02) * 1.9) & (sat > 0.42)
    fire = cv2.morphologyEx(fire.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    if fire.sum() < 40:
        return m, None
    m[Y0:Y1, X0:X1] = fire
    ys, xs = np.nonzero(fire)
    return cv2.GaussianBlur(m, (0, 0), 1.5), (X0 + xs.min(), Y0 + ys.min(), X0 + xs.max(), Y0 + ys.max())


def fire_core(master_u8, sources):
    """The painted flames of the open fires (full-frame mask): the brightest, reddest, most saturated pixels in each
    fire's box; only tongues near the main blaze (stray orange specks on firelit stone are not fire), and no long flat
    bands (firelight along a mantel or a grate)."""
    core = np.zeros((OH, OW), np.float32)
    for b in sources:                      # each fire on its own: a small fire is not a speck of a bigger one elsewhere
        m, bb = flame_mask(master_u8, b)
        if bb is None:
            continue
        m = (m > 0.5).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 2:
            big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
            bx, by, bw, bh = st[big, :4]
            for i in range(1, n):
                x, y, w, h = st[i, :4]
                near = x < bx + bw * 1.25 and x + w > bx - bw * 0.25 and y < by + bh * 1.25 and y + h > by - bh * 0.25
                if not near and st[i, cv2.CC_STAT_AREA] < 0.5 * st[big, cv2.CC_STAT_AREA]:
                    m[lab == i] = 0
        core = np.maximum(core, m.astype(np.float32))
    n, lab, st, _ = cv2.connectedComponentsWithStats((core > 0.5).astype(np.uint8))
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 30 or (w > 1.6 * h and area > 150):
            core[lab == i] = 0
    return (core > 0.5).astype(np.float32)


class SmokeMass:
    """A big smoke cloud painted into the picture (a funnel's smoke, a burning roof) billows: it swells and curls
    slowly and drifts downwind, a few pixels at a time. It is not sky, so the clouds never drag it away."""

    def __init__(self, master_u8, box, wind, dev, avoid=None):
        x0, y0, x1, y1 = [min(1.0, max(0.0, v)) for v in box]
        f = master_u8.astype(np.float32) / 255
        sat = f.max(2) - f.min(2)
        m = np.zeros((OH, OW), np.uint8)
        X0, X1, Y0, Y1 = int(x0 * OW), int(x1 * OW), int(y0 * OH), int(y1 * OH)
        m[Y0:Y1, X0:X1] = (sat[Y0:Y1, X0:X1] < 0.28)
        hard = cv2.Canny(cv2.cvtColor(master_u8, cv2.COLOR_RGB2GRAY), 60, 140)
        m[cv2.dilate(hard, np.ones((15, 15), np.uint8)) > 0] = 0
        if avoid is not None:                  # a chimney or a roof inside the smoke's box is not smoke: keep 30 px clear
            m[cv2.dilate((avoid > 0.3).astype(np.uint8), np.ones((31, 31), np.uint8)) > 0] = 0
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
        # the billow fades out over the last 24 px inside the smoke, so it can never pull a neighbour's pixels in
        dist = cv2.distanceTransform(m, cv2.DIST_L2, 5) if m.any() else np.zeros((OH, OW), np.float32)
        self.mask = T_(cv2.GaussianBlur(np.clip(dist / 24.0, 0, 1).astype(np.float32), (0, 0), 2), dev).clamp(0, 1)
        self.ok = float(self.mask.sum()) > 2000
        self.dev, self.wind = dev, wind
        self.noise = periodic_noise(128, 128, 5.0, 71, dev)
        ys, xs = torch.meshgrid(torch.arange(OH, device=dev).float(), torch.arange(OW, device=dev).float(), indexing="ij")
        self.xs, self.ys = xs, ys
        self.dirx = float(wind.dir[0])

    def displacement(self, t):
        n1 = sample_wrap(self.noise, self.xs / 70.0 - t * 0.25 * self.dirx, self.ys / 70.0 + t * 0.18)
        n2 = sample_wrap(self.noise, self.xs / 70.0 + 40.0 + t * 0.2, self.ys / 70.0 - t * 0.12)
        drift = 2.5 * math.sin(t * 0.35)
        return self.mask * (5.0 * n1 + drift * self.dirx), self.mask * (3.5 * n2 + 1.5 * math.sin(t * 0.27 + 1))


def T_(a, dev):
    return torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)


class Lightning:
    def __init__(self, seconds, rng):
        n = max(2, int(seconds / 3.5))
        self.ev = []
        lo, hi = (0.8, seconds - 1.0) if seconds > 2.5 else (0.05, max(0.1, seconds - 0.3))
        for k, t0 in enumerate(sorted(rng.uniform(lo, hi, n))):
            bolt = (k == 0) or rng.random() < 0.45
            e = dict(t0=t0, bolt=bolt, x=rng.uniform(0.12, 0.88) * OW, y=rng.uniform(0.08, 0.3) * OH, rad=rng.uniform(250, 480), amp=rng.uniform(0.7, 1.0))
            if bolt:
                def branch(x, y, y_end, step, spread):
                    pts = [(x, y)]
                    while y < y_end:
                        x += rng.normal(0, spread); y += rng.uniform(step * .5, step * 1.3); pts.append((x, y))
                    return np.array(pts, np.int32)
                main = branch(e["x"], 0.0, rng.uniform(0.38, 0.62) * OH, 34, 26)
                kids = []
                for i in rng.choice(len(main), size=min(4, len(main) - 1), replace=False):
                    bx, by = main[i]
                    kid = branch(float(bx), float(by), by + rng.uniform(70, 200), 22, 20)
                    kid[:, 0] += (np.arange(len(kid)) * rng.choice([-1, 1]) * rng.uniform(6, 14)).astype(np.int32)
                    kids.append(kid)
                e["main"], e["kids"] = main, kids
            self.ev.append(e)

    def apply(self, fr, t, sky, noise, dev):
        cool = torch.tensor([0.78, 0.84, 1.0], device=dev)[:, None, None]
        for e in self.ev:
            d = t - e["t0"]
            if d < 0 or d > 0.7:
                continue
            amp = e["amp"] * (math.exp(-d / .07) + (.65 * math.exp(-(d - .13) / .06) if d >= .13 else 0) + (.4 * math.exp(-(d - .29) / .06) if d >= .29 else 0))
            if e["bolt"]:
                if d < 0.36:
                    bl = np.zeros((OH, OW), np.float32)
                    cv2.polylines(bl, [e["main"]], False, 1.0, 2, cv2.LINE_AA)
                    cv2.polylines(bl, e["kids"], False, 0.8, 1, cv2.LINE_AA)
                    b = torch.from_numpy(bl).to(dev)
                    b = (b + gblur(b, 3) * .9 + gblur(b, 18) * 1.6) * sky * min(1.0, amp)
                    fr = fr + b[None] * cool
                fr = fr + (amp * (0.42 * sky + 0.14))[None] * cool       # the whole scene is lit from the open sky
            else:
                yy = torch.arange(OH, device=dev).float()[:, None]; xx = torch.arange(OW, device=dev).float()[None]
                blob = torch.exp(-(((xx - e["x"]) ** 2 + (yy - e["y"]) ** 2) / (2 * e["rad"] ** 2)))
                fr = fr + (amp * (0.55 * blob * (0.4 + noise) * sky + 0.06))[None] * cool
        return fr


def render_shot(name, cfg, analyse, dev, OUT, ffmpeg):
    t_a = time.time()
    intent, desc = cfg["intent"], cfg["desc"]
    master2880, sky_layer2880, A, info, ov = analyse(cfg["image_path"], ())
    if is_indoor(desc, cfg.get("prompt", ""), info.get("present", ())) and desc.get("setting") != "indoor":
        print(f"[{name}] inside a room (the brief or the picture says so), not '{desc.get('setting')}'", flush=True)
        desc = dict(desc, setting="indoor")
    p = derive(intent, desc)
    master = cv2.resize(np.asarray(master2880), (OW, OH), interpolation=cv2.INTER_AREA)
    skyL = cv2.resize(sky_layer2880, (OW, OH), interpolation=cv2.INTER_AREA)
    a = {k: _to1080(v) for k, v in A.items()}
    if desc.get("setting") == "indoor" and "sky(fallback)" in info.get("present", ()):
        # indoors, a wall or ceiling the segmenter took for sky is neither sky (no clouds drift on it) nor a window
        a["window"] = np.clip(a["window"] - a["sky"], 0, 1)
        a["sky"] = np.zeros_like(a["sky"])
    T = lambda x: torch.from_numpy(np.ascontiguousarray(x)).float().to(dev)
    base = T(master).permute(2, 0, 1) / 255
    # multiplane: the painting's own pixels cut into cards over a filled plate (RevealLayer mattes that passed the
    # fidelity gate); nearer cards move more. No kept layer: one plane, the old rigid camera.
    ML = _mp.load(cfg.get("layers_dir"), name, np.ascontiguousarray(master[..., :3]).astype(np.uint8))
    if ML is not None:
        plate_t, hole_t = T(ML["plate"]).permute(2, 0, 1) / 255, T(ML["hole"])[None]
        cards_t = [(T(c["alpha"])[None], c["factor"]) for c in ML["cards"]]
        print(f"[{name}] multiplane: {len(cards_t)} cards, factors {[round(f, 2) for _, f in cards_t]}", flush=True)
    a["water"] = refine_water(master, a["water"], a["sky"])
    depth, sky, keep, water_m = T(a["depth"]), T(a["sky"]), T(a["keep"]), T(a["water"])
    grass, tree = T(a["grass"]) * keep, T(a["tree"]) * keep
    rng = np.random.default_rng(abs(hash(name)) % 2 ** 31)
    secs = cfg.get("seconds", 10)

    wind = Wind(0.0 if p["wind"]["direction"] == "right" else math.pi, p["wind"]["speed"], p["wind"]["gustiness"], 3, dev)
    indoor = p["behind_glass"] or desc.get("setting") == "indoor"
    # cloth and hair: only the free ends move (a hem, hair tips); the body they hang from stays put
    soft = {"cloth": torch.zeros_like(depth), "hair": torch.zeros_like(depth)}
    if not indoor:
        yy = torch.arange(OH, device=dev).float()[:, None]; xx = torch.arange(OW, device=dev).float()[None]
        for r in desc.get("regions", []):
            mat = {"fabric": "cloth", "hair": "hair"}.get(r.get("material"))
            if not mat or not r.get("can_move", True) or len(r.get("box", [])) != 4:
                continue
            x0, y0, x1, y1 = r["box"]
            X0, X1, Y0, Y1 = x0 * OW, x1 * OW, y0 * OH, y1 * OH
            free = ((yy - (Y0 + 0.55 * (Y1 - Y0))) / (0.45 * (Y1 - Y0) + 1)).clamp(0, 1)          # 0 at the attachment, 1 at the end
            inside = ((xx - X0) / 12).clamp(0, 1) * ((X1 - xx) / 12).clamp(0, 1) * ((Y1 - yy) / 12).clamp(0, 1)
            soft[mat] = torch.maximum(soft[mat], free * inside)
    # rigid things (houses, towers, ships, docks, walls, furniture) never bend: whatever the masks say, nothing
    # inside them moves. "small" ones (a tower, a boat, a lamp) are also kept out of the water and sky motion
    rigid_box = torch.zeros_like(depth)
    rigid_small = torch.zeros_like(depth)
    yy_r = torch.arange(OH, device=dev).float()[:, None]; xx_r = torch.arange(OW, device=dev).float()[None]
    for r in desc.get("regions", []):
        if not is_rigid(r):
            continue
        x0, y0, x1, y1 = r["box"]
        X0, X1, Y0, Y1 = x0 * OW, x1 * OW, y0 * OH, y1 * OH
        inside = ((xx_r - X0) / 8).clamp(0, 1) * ((X1 - xx_r) / 8).clamp(0, 1) * ((yy_r - Y0) / 8).clamp(0, 1) * ((Y1 - yy_r) / 8).clamp(0, 1)
        rigid_box = torch.maximum(rigid_box, inside)
        if (x1 - x0) * (y1 - y0) < 0.3:
            rigid_small = torch.maximum(rigid_small, inside)
    lock = motion_lock(desc, rigid_box, a["solid"] if "solid" in a else np.zeros((OH, OW), np.float32), dev)
    free = 1 - rigid_box
    grass, tree = grass * free, tree * free
    soft = {k: v * free for k, v in soft.items()}
    veg = Vegetation({"grass": grass, "leaves": tree, **soft}, wind, dev, outdoor=not indoor)
    if float(water_m.max()) > 0.3:
        water_m = T(water_weight(a["water"], master, rigid_small.cpu().numpy()))
    # smoke and steam: a small source (a chimney, a cup) gets a rising plume; a big smoke cloud already painted in
    # the picture billows where it is instead (a plume drawn from its top edge would rise out of nowhere)
    plumes, masses = [], []
    for i, r in enumerate(desc.get("regions", [])):
        lab = (str(r.get("label", "")) + " " + str(r.get("material", ""))).lower()
        b = r.get("box", [])
        if len(b) != 4 or not (r.get("material") in ("steam_source", "smoke_source") or re.search(r"\b(smoke|steam)\b", lab)):
            continue
        kind = "steam" if "steam" in lab else "smoke"
        if (b[2] - b[0]) * (b[3] - b[1]) < 0.04:
            plumes.append(Plume(kind, b, depth, wind, indoor, dev, seed=20 + i))
        elif r.get("can_move") is not False:   # painted smoke moves only if it is smoke that can (not a radiator's box)
            sm = SmokeMass(master, b, wind, dev, avoid=lock.cpu().numpy())
            if sm.ok:
                masses.append(sm)
    # fire: the painter redraws each flame's moment several times and the drawings are flipped like hand-drawn
    # anime fire (spike/fire.py); without good drawings the painted flame stays and only its light wavers
    open_fires, enclosed = flame_sources(p, desc)
    srcs = open_fires + enclosed
    flames_live = []
    edit = globals().get("FLAME_EDIT")
    if open_fires:
        core = fire_core(master, open_fires)
        # tongues of one fire belong together; separate fires (two torches, a hearth and a stove) each on their own
        near = cv2.dilate((core > 0.5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
        n_, lab_, _, _ = cv2.connectedComponentsWithStats(near)
        for k in range(1, n_):
            reg = core * (lab_ == k)
            if reg.sum() < 30:
                continue
            fb = make_flipbook(master, reg, None, edit, calm=False, seed=k, dev=dev, log=lambda *a: print(f"[{name}]", *a, flush=True))
            flames_live.append(fb or FlameLight(reg, dev, seed=k))
    for k, g_ in enumerate(lantern_glows(master, enclosed)):
        fb = make_flipbook(master, g_, lantern_wires(master, g_), edit, calm=True, seed=10 + k, dev=dev,
                           log=lambda *a: print(f"[{name}]", *a, flush=True))
        flames_live.append(fb or FlameLight(g_, dev, seed=10 + k, calm=True))
    water = Water(water_m, wind, dev, depth=depth) if float(water_m.max()) > 0.3 else None
    # clouds drift, but never across a solid thing (a tower, a mast) or a painted smoke cloud standing in the sky
    # (40 px round each: a flag, a sail or a lamp's arm usually hangs just outside the thing's own box)
    near_solid = T(cv2.dilate((rigid_small.cpu().numpy() > 0.3).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (81, 81))).astype(np.float32))
    sky_move = sky * (1 - gblur(near_solid, 14).clamp(0, 1))
    for sm in masses:
        sky_move = sky_move * (1 - sm.mask)
    skyR = Sky(T(skyL).permute(2, 0, 1) / 255, sky_move, wind, dev) if float(sky.max()) > 0.5 else None
    gate = torch.ones_like(depth)
    drops = None
    if p["behind_glass"]:
        gate = T(glass_mask(master, a["window"], a["depth"]))
    precip = p["precip"]
    rain = snow = None
    ground = (((grass > 0.3) | (water_m > 0.5)).float() + ((1 - sky) * (torch.arange(OH, device=dev)[:, None] > OH * 0.62).float())).clamp(0, 1) * keep
    if precip and precip["kind"] == "rain":
        # seen through a window, rain falls only beyond the glass: the far layers, never streaks at the lens
        rain = Rain(precip["intensity"], wind, depth, sky, gate, ground * (1 - float(p["behind_glass"])), water, dev, seed=7,
                    far_only=bool(p["behind_glass"]))
        if p["behind_glass"] and float(gate.sum()) > 1000:
            drops = WindowDrops(gate.cpu().numpy(), 3)
    if precip and precip["kind"] == "snow":
        snow = Particles("snow", int(3600 * precip["intensity"]), depth, wind, dev, seed=5)
    ff = None
    if "fireflies" in p["life"]:
        ff = Particles("fireflies", 140, depth, wind, dev, seed=6, region=((grass > 0.3) | (tree > 0.3)).float() * (1 - sky))
    lightning = Lightning(secs, rng) if p["lightning"] else None
    leaves = None
    # snow lying on branches (bright, colourless pixels on trees) can slip off in a gust
    branch = None
    if not indoor and p["season"] in ("winter", "long_winter", "cold"):
        hsv = cv2.cvtColor(master, cv2.COLOR_RGB2HSV)
        snowy = ((hsv[..., 2] > 200) & (hsv[..., 1] < 40)).astype(np.float32) * a["tree"]
        snowy = cv2.erode(snowy, np.ones((5, 5), np.uint8))
        if snowy.sum() > 500:
            branch = BranchSnow(T(snowy), wind, depth, dev, seed=9)
    # sunbeams: bright, colourless, smooth streaks brighter than their surroundings; dust shows only there
    motes = None
    if (p["dust_in_beams"] or (indoor and p["sun_elev"] > 0 and not precip)) and p["sun_elev"] > -1:
        beam = beam_mask(master, desc)
        if beam is not None and beam.max() > 0.2 and (beam > 0.2).sum() > 2000:
            motes = Motes(T(beam), p["light"]["key_rgb"], depth, wind, dev, seed=10)
    # life: birds and butterflies only when the air allows it (no flying in a downpour or a gale)
    life = set(p["life"])
    calm_air = not (precip and precip["intensity"] > 0.6) and p["wind"]["speed"] < 200 and not indoor
    birds = None
    if calm_air and float(sky.mean()) > 0.05 and p["sun_elev"] > -8:
        kind = "migrating" if "migrating_birds" in life else "evening" if "evening_birds" in life else                "single" if ({"songbirds", "birdsong"} & life) else None
        if kind:
            birds = Birds(kind, sky, wind, dev, secs, seed=int(rng.integers(1 << 30)))
    flies = None
    if calm_air and "butterflies" in life and p["sun_elev"] > 10 and not precip:
        flies = Butterflies(((grass > 0.4).float() * (1 - sky)), depth, dev, n=3, seed=int(rng.integers(1 << 30)))
    # dappled light: sunlight through a moving canopy makes bright patches that shift on the ground below it
    dapple = None
    if not indoor and p["sun_elev"] > 6 and not precip and p.get("cloud_cover", 1) < 0.7 and float(tree.sum()) > 5000:
        below = cv2.dilate((a["tree"] > 0.5).astype(np.float32), np.ones((1, 1)), iterations=1)
        reach = cv2.GaussianBlur(cv2.dilate(below, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (161, 161))), (0, 0), 30)
        dapple = T(reach * (1 - a["sky"]) * (1 - (a["tree"] > 0.5)) * a["keep"]).clamp(0, 1)
        dap_noise = periodic_noise(256, 256, 2.0, 41, dev)
    sheen_on = (not indoor) and float(grass.sum()) > 5000
    leaf_noise = periodic_noise(256, 256, 1.6, 43, dev)
    # grass tips: a blade pixel whose neighbour 18 px above is not grass is near a tip; tips flutter, bases don't
    gnp = (a["grass"] * a["keep"] > 0.4).astype(np.float32)
    above = np.zeros_like(gnp); above[18:] = gnp[:-18]
    tip = T(cv2.GaussianBlur(gnp * (1 - above), (0, 0), 3) * 0.8 + gnp * 0.25) * free
    blade_noise = periodic_noise(256, 256, 2.5, 13, dev)
    grass_w = (tip * 1.1 + grass * 0.3).clamp(0, 1.1)              # blades bend from a fixed base: tips swing most
    # breathing: every animal at rest; a soft swell centred on the body, edges and head stay put
    breath = []
    for r in desc.get("regions", []):
        if r.get("material") in ("fur", "animal") and len(r.get("box", [])) == 4 and is_alive(r):
            x0, y0, x1, y1 = r["box"]
            cx, cy, rx, ry = (x0 + x1) / 2 * OW, (y0 + y1) / 2 * OH, (x1 - x0) / 2 * OW, (y1 - y0) / 2 * OH
            yy_ = torch.arange(OH, device=dev).float()[:, None]; xx_ = torch.arange(OW, device=dev).float()[None]
            bump = torch.exp(-(((xx_ - cx) / (0.45 * rx)) ** 2 + ((yy_ - cy) / (0.45 * ry)) ** 2)) * box_mask(r["box"], dev, 12)
            breath.append((bump, 0.3 + 0.15 * rng.random(), rng.random() * 6.28, max(0.6, min(1.6, ry / 60))))
    effects = CLIMATES[p["climate"]]["seasons"][p["season"]].get("effects", [])
    if "falling_leaves" in effects and not indoor and float((tree > 0.6).sum()) > 2000 and not (precip and precip["kind"] == "snow"):
        leaves = Leaves(int(10 + 25 * min(1.0, p["wind"]["speed"] / 170)), tree, ground * (1 - sky), base, depth, wind, dev, seed=8)
        if len(leaves.cols) == 0 or float(leaves.cols.mean()) < 0.25:
            leaves = None                       # foliage this dark (night, fog) would fall as black specks, like flies
    stars = T(painted_star_mask(master, a["sky"])) if p["stars"] > 0.1 else None
    fog_noise = periodic_noise(OH // 4, OW // 4, 22, 11, dev)
    shade_noise = periodic_noise(OH // 8, OW // 8, 7, 12, dev)
    L = p["light"]
    ambient = torch.tensor(L["ambient_rgb"], device=dev); ambient = (ambient / ambient.max().clamp(min=1e-3))[:, None, None]
    log_info = {k: p[k] for k in ("sun_elev", "climate", "season", "wind", "precip", "lightning", "life", "behind_glass")}
    print(f"[{name}] physics: {log_info} | flames={len(p['flames'])} fires={sum(not f_.calm for f_ in flames_live)} lantern_flames={sum(f_.calm for f_ in flames_live)} redrawn={sum(type(f_).__name__ == 'Flipbook' for f_ in flames_live)} smoke_masses={len(masses)} plumes={len(plumes)} leaves={0 if leaves is None else leaves.n} branch_snow={branch is not None} motes={motes is not None} breath={len(breath)} birds={birds is not None and birds.ok} butterflies={flies is not None and flies.ok} dapple={dapple is not None} cloth={float(soft['cloth'].max()):.1f} analysed {time.time() - t_a:.0f}s", flush=True)

    # what may move at all: the pixels an effect is meant to move (plants, loose cloth and hair, smoke that can drift,
    # a living flank), a few pixels round them, and never anything locked. Applied to the final displacement.
    permit = (grass_w + tree + soft["cloth"] + soft["hair"] + sum((sm.mask for sm in masses), torch.zeros_like(depth))
              + sum((b_[0] for b_ in breath), torch.zeros_like(depth)))
    permit = gblur(F.max_pool2d((permit > 0.02).float()[None, None], 7, 1, 3)[0, 0], 2).clamp(0, 1) * (1 - lock)
    if ML is not None:          # a cut-out card is a thing, never grass or leaves, whatever the segmenter took it for
        permit = permit * (1 - T(_mp.guard(ML)))
    ys, xs = torch.meshgrid(torch.arange(OH, device=dev).float(), torch.arange(OW, device=dev).float(), indexing="ij")
    out_path = f"{OUT}/{name}.mp4"
    proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", out_path], stdin=subprocess.PIPE)
    n = int(secs * FPS)
    pan_dir = 1 if rng.random() < 0.5 else -1
    t_r = time.time()
    gusts, qa_frames = [], []
    with torch.no_grad():
        for i in range(n):
            t, dt = i / FPS, 1 / FPS
            e = 0.5 - 0.5 * math.cos(math.pi * i / max(n - 1, 1))
            veg.step(t, dt)
            vx, _ = wind.field(t)
            gusts.append(float(vx.abs().mean()))
            u_full = F.interpolate(vx[None, None], size=(OH, OW), mode="bilinear", align_corners=False)[0, 0]
            # scene: clouds over a static sky, then plants and water displace what they show
            # clouds drift ~2-3 px/s overhead (60 px over a shot): enough to feel alive, never enough to carry a
            # pole, sail or flag the segmenter took for sky across a tower (it did at 45 px/s: a ghost sail slid in)
            frame = skyR.render(base, t, max(1.5, min(3.0, abs(p["wind"]["speed"]) * 0.015)) * (1 if p["wind"]["direction"] == "right" else -1)) if skyR is not None else base
            for fl_ in flames_live:                  # drawn into the picture itself, so the camera carries them along
                frame = fl_.paint(frame, t, dt)
            dx, dy = veg.displacement(OH, OW, depth, weights={"grass": grass_w})
            U = abs(p["wind"]["speed"])
            amp = min(1.6, 0.35 + U / 160)
            fl = sample_wrap(blade_noise, (xs - math.copysign(U, u_full.mean().item()) * 0.5 * t) / 6.0, ys / 3.0 + t * 0.7)
            dx = dx + amp * fl * tip * (0.4 + 0.6 * depth)
            for bump, f, ph, A in breath:
                s_ = math.sin(2 * math.pi * f * t + ph)
                dy = dy - A * s_ * bump                           # the flank rises and falls
            for sm in masses:
                mdx, mdy = sm.displacement(t)
                dx, dy = dx + mdx, dy + mdy
            dx, dy = dx * permit, dy * permit
            # camera: a slow, rigid drift (one zoom, one pan for the whole picture). A painted depth map is too
            # blotchy for parallax: per-pixel depth shifts bend houses and walls, so the camera never uses it
            if water is not None:
                water.step(t, dt)
                nx, ny = water.normals(OH, OW, t)

            def grid(zf, pan):
                sx = OW / 2 + (xs - OW / 2) / zf - pan - dx
                sy = OH / 2 + (ys - OH / 2) / zf - dy
                if water is not None:
                    sx, sy = sx + nx * 6, sy + ny * 6
                return torch.stack([sx / (OW - 1) * 2 - 1, sy / (OH - 1) * 2 - 1], -1)[None]
            if ML is None:
                fr = F.grid_sample(frame[None], grid(1.0 + 0.04 * e, pan_dir * (e - 0.5) * 16), mode="bicubic",
                                   padding_mode="border", align_corners=True)[0].clamp(0, 1)
            else:
                # the plate: the live picture (flames and sky included), its holes filled; then each card, far to near
                src = frame * (1 - hole_t) + plate_t * hole_t
                fr = F.grid_sample(src[None], grid(*_mp.camera(_mp.PLATE_FACTOR, e, pan_dir, OW)), mode="bicubic",
                                   padding_mode="border", align_corners=True)[0]
                for a_t, f_ in cards_t:
                    rgba = F.grid_sample(torch.cat([frame, a_t])[None], grid(*_mp.camera(f_, e, pan_dir, OW)), mode="bicubic",
                                         padding_mode="zeros", align_corners=True)[0]
                    al = rgba[3:4].clamp(0, 1)
                    fr = fr * (1 - al) + rgba[:3] * al
                fr = fr.clamp(0, 1)
            if water is not None:
                glint = (-ny).clamp(min=0) * 1.5
                key = torch.tensor(L["key_rgb"], device=dev)[:, None, None]
                fr = fr + water.mask[None] * (glint[None] * (key + ambient * 0.3) * 0.5 + (nx.abs() + ny.abs())[None] * 0.25 * ambient * 0.5)
            light = scene_light(fr, sky, L["ambient_rgb"])
            if p["cloud_shadows"]:
                sh = F.interpolate(shade_noise[None, None], size=(OH, OW), mode="bilinear", align_corners=False)[0, 0].roll(int(t * 6), 1)
                k = (0.16 * ((sh - 0.3) / 0.8).clamp(0, 1) * (1 - sky))[None]
                fr = fr * (1 - k) + fr * ambient * 0.85 * k                # shade is cooler, not just darker
            if p["haze"] > 0.06:
                fg = F.interpolate(fog_noise[None, None], size=(OH, OW), mode="bicubic", align_corners=False)[0, 0].roll(int(float(u_full.mean()) * 0.3 * t), 1)
                a_ = (p["haze"] * (0.6 + 0.3 * fg) * (1 - depth) ** 1.3).clamp(0, 0.6)[None]
                fr = fr + a_ * (light * 0.95 - fr)
            if stars is not None:
                tw = F.interpolate(fog_noise[None, None], size=(OH, OW), mode="bilinear", align_corners=False)[0, 0]
                fr = fr * (1 + (stars * 0.35 * torch.sin(t * 3.0 + tw * 9.0))[None])
            for pl in plumes:
                fr = pl.apply(fr, t, light)
            if rain is not None:
                fr = rain.apply(fr, t, dt, light, u_full)
            if snow is not None:
                snow.step(t, dt); fr = snow.render(fr, t, light)
            if sheen_on or float(tree.sum()) > 0:
                # bending blades tilt toward/away from the light: travelling bright bands sweep downwind over grass
                gdev = F.interpolate((vx - wind.U * wind.dir[0])[None, None], size=(OH, OW), mode="bilinear", align_corners=False)[0, 0] / max(wind.U, 45.0)
                lvl = veg.level
                if sheen_on:
                    fr = fr * (1 + (0.09 * lvl * gdev.clamp(-1.5, 1.5) * grass * (0.4 + 0.6 * depth)))[None]
                # leaves flip in gusts and show paler undersides: a fine shimmer, stronger where the gust is
                if float(tree.sum()) > 0:
                    sh = sample_wrap(leaf_noise, xs / 3.0 + t * (2 + 6 * lvl), ys / 3.0 - t * 1.3)
                    fr = fr * (1 + (0.05 * lvl * (0.6 + gdev.abs()) * sh * tree * (1 - sky)))[None]
            if dapple is not None:
                sway = veg.parts[-1]["d"].mean().item() * 30 if veg.parts else 0.0
                dn = sample_wrap(dap_noise, xs / 9.0 + sway + t * 0.4, ys / 5.0)
                spots = ((dn - 0.6) / 0.5).clamp(0, 1) * dapple
                key = torch.tensor(p["light"]["key_rgb"], device=dev)[:, None, None]
                fr = fr * (1 + 0.10 * spots[None] * key)
            if birds is not None:
                fr = birds.render(fr, t, light)
            if flies is not None:
                fr = flies.render(fr, t)
            if motes is not None:
                motes.step(t, dt); fr = motes.render(fr, t)
            if leaves is not None:
                leaves.step(t, dt); fr = leaves.render(fr, t)
            if branch is not None:
                branch.step(t, dt); fr = branch.render(fr, light)
            if ff is not None:
                ff.step(t, dt); fr = ff.render(fr, t, None)
            if lightning is not None:
                fr = lightning.apply(fr, t, sky, F.interpolate(fog_noise[None, None], size=(OH, OW), mode="bilinear", align_corners=False)[0, 0], dev)
            if drops is not None:
                u8 = (fr.clamp(0, 1).permute(1, 2, 0).cpu().numpy()).astype(np.float32)
                fr = torch.from_numpy(drops.apply(u8, t)).permute(2, 0, 1).to(dev)
            out = (fr.clamp(0, 1).permute(1, 2, 0) * 255).round().byte().cpu().numpy()
            if i % 6 == 0:
                qa_frames.append(F.avg_pool2d(torch.stack([dx, dy])[None], 4)[0].cpu().numpy())
            proc.stdin.write(out.tobytes())
            if i in (int(n * 0.25), int(n * 0.6), n - 1):
                Image.fromarray(out).save(f"{OUT}/{name}_f{i:03d}.png")
    proc.stdin.close(); proc.wait()
    # everything the sound needs, from the same simulation
    import json as _json
    sea_like = any(r.get("material") in ("sea", "water_flowing") for r in desc.get("regions", []))
    ev = {"seconds": secs, "indoor": bool(indoor), "behind_glass": bool(p["behind_glass"]), "gust": gusts,
          "wind_speed": p["wind"]["speed"], "precip": p["precip"], "life": p["life"], "flames": len(srcs),
          "sea": sea_like, "season": p["season"], "sun_elev": p["sun_elev"],
          "has_water": bool(float(water_m.max()) > 0.3), "has_trees": bool(float(tree.sum()) > 20000),
          "labels": [r.get("label", "") for r in desc.get("regions", [])] + [l.get("label", "") for l in desc.get("light_sources", [])],
          "lightning": [{"t0": float(e["t0"]), "bolt": bool(e["bolt"]), "x": float(e["x"]) / OW} for e in (lightning.ev if lightning else [])]}
    ev["motion_qa"] = motion_qa(qa_frames, {
        "grass": (grass_w > 0.3).float() * keep, "leaves": (tree > 0.5).float() * (1 - sky),
        "cloth_hair": ((soft["cloth"] + soft["hair"]) > 0.3).float(),
        "rigid": torch.maximum((lock > 0.5).float(), (permit < 0.05).float())},
        outdoor=not indoor)
    print(f"[{name}] motion QA: {ev['motion_qa']}", flush=True)
    _json.dump(ev, open(f"{OUT}/{name}_events.json", "w"))
    print(f"[{name}] rendered {secs}s in {time.time() - t_r:.0f}s", flush=True)
