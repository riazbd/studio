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
from engine_fx import Birds, Butterflies, Motes, BranchSnow, Leaves, Plume, Rain, Particles, Sky, gblur, scene_light, splat  # local-import
from glass import glass_mask                                         # local-import
from beams import beam_mask                                          # local-import
from rain2 import WindowDrops                                        # local-import
from world import Vegetation, Water, Wind, periodic_noise, sample_wrap            # local-import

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
    cool = (px[:, 2] - px[:, 0]) > -0.03
    ok = np.zeros(water.shape, np.float32)
    ok[cand] = (near_sky | cool).astype(np.float32)
    ok = cv2.morphologyEx(ok, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    ok = cv2.morphologyEx(ok, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats((ok > 0.5).astype(np.uint8))
    keep = np.zeros_like(ok)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 400:
            keep[lab == i] = 1
    keep = cv2.erode(keep, np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(keep, (0, 0), 2) * water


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
    p = derive(intent, desc)
    master2880, sky_layer2880, A, info, ov = analyse(cfg["image_path"], ())
    master = cv2.resize(np.asarray(master2880), (OW, OH), interpolation=cv2.INTER_AREA)
    skyL = cv2.resize(sky_layer2880, (OW, OH), interpolation=cv2.INTER_AREA)
    a = {k: _to1080(v) for k, v in A.items()}
    T = lambda x: torch.from_numpy(np.ascontiguousarray(x)).float().to(dev)
    base = T(master).permute(2, 0, 1) / 255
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
    # rigid things (houses, docks, walls, furniture) never bend: whatever the masks say, nothing inside them moves
    rigid_box = torch.zeros_like(depth)
    yy_r = torch.arange(OH, device=dev).float()[:, None]; xx_r = torch.arange(OW, device=dev).float()[None]
    for r in desc.get("regions", []):
        lab = (r.get("label", "") + " " + r.get("material", "")).lower()
        if len(r.get("box", [])) != 4 or r.get("material") in ("fabric", "hair", "leaves", "grass", "water_still", "water_flowing", "sea", "steam_source", "smoke_source", "fur", "animal", "light_shaft", "sky"):
            continue
        if not re.search(r"wood|stone|brick|metal|glass|concrete|plaster|tile|roof|house|cabin|hut|shed|building|wall|dock|pier|jetty|fence|bridge|boat|post|door|window|shutter|chair|table|bench|cabinet|furniture|lamp|lantern|rock|car|cart", lab):
            continue
        x0, y0, x1, y1 = r["box"]
        X0, X1, Y0, Y1 = x0 * OW, x1 * OW, y0 * OH, y1 * OH
        inside = ((xx_r - X0) / 8).clamp(0, 1) * ((X1 - xx_r) / 8).clamp(0, 1) * ((yy_r - Y0) / 8).clamp(0, 1) * ((Y1 - yy_r) / 8).clamp(0, 1)
        rigid_box = torch.maximum(rigid_box, inside)
    free = 1 - rigid_box
    grass, tree = grass * free, tree * free
    soft = {k: v * free for k, v in soft.items()}
    veg = Vegetation({"grass": grass, "leaves": tree, **soft}, wind, dev, outdoor=not indoor)
    plumes = [Plume("steam" if r["material"] == "steam_source" else "smoke", r["box"], depth, wind, indoor, dev, seed=20 + i)
              for i, r in enumerate(desc.get("regions", [])) if r.get("material") in ("steam_source", "smoke_source") and len(r.get("box", [])) == 4]
    water = Water(water_m, wind, dev, depth=depth) if float(water_m.max()) > 0.3 else None
    skyR = Sky(T(skyL).permute(2, 0, 1) / 255, sky, wind, dev) if float(sky.max()) > 0.5 else None
    gate = torch.ones_like(depth)
    drops = None
    if p["behind_glass"]:
        gate = T(glass_mask(master, a["window"], a["depth"]))
    precip = p["precip"]
    rain = snow = None
    ground = (((grass > 0.3) | (water_m > 0.5)).float() + ((1 - sky) * (torch.arange(OH, device=dev)[:, None] > OH * 0.62).float())).clamp(0, 1) * keep
    if precip and precip["kind"] == "rain":
        rain = Rain(precip["intensity"], wind, depth, sky, gate, ground * (1 - float(p["behind_glass"])), water, dev, seed=7)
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
        if r.get("material") in ("fur", "animal") and len(r.get("box", [])) == 4:
            x0, y0, x1, y1 = r["box"]
            cx, cy, rx, ry = (x0 + x1) / 2 * OW, (y0 + y1) / 2 * OH, (x1 - x0) / 2 * OW, (y1 - y0) / 2 * OH
            yy_ = torch.arange(OH, device=dev).float()[:, None]; xx_ = torch.arange(OW, device=dev).float()[None]
            bump = torch.exp(-(((xx_ - cx) / (0.45 * rx)) ** 2 + ((yy_ - cy) / (0.45 * ry)) ** 2))
            breath.append((bump, 0.3 + 0.15 * rng.random(), rng.random() * 6.28, max(0.6, min(1.6, ry / 60))))
    effects = CLIMATES[p["climate"]]["seasons"][p["season"]].get("effects", [])
    if "falling_leaves" in effects and not indoor and float((tree > 0.6).sum()) > 2000 and not (precip and precip["kind"] == "snow"):
        leaves = Leaves(int(10 + 25 * min(1.0, p["wind"]["speed"] / 170)), tree, ground * (1 - sky), base, depth, wind, dev, seed=8)
    # only flames flicker: keep warm-light blobs that sit near a flame the description named
    flame = torch.zeros_like(depth)
    for fl in p["flames"]:
        cx, cy = fl.get("x", 0.5) * OW, fl.get("y", 0.5) * OH
        yy = torch.arange(OH, device=dev).float()[:, None]; xx = torch.arange(OW, device=dev).float()[None]
        flame = torch.maximum(flame, T(a["light"]) * torch.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * 160.0 ** 2)))
    stars = T(painted_star_mask(master, a["sky"])) if p["stars"] > 0.1 else None
    fog_noise = periodic_noise(OH // 4, OW // 4, 22, 11, dev)
    shade_noise = periodic_noise(OH // 8, OW // 8, 7, 12, dev)
    L = p["light"]
    ambient = torch.tensor(L["ambient_rgb"], device=dev); ambient = (ambient / ambient.max().clamp(min=1e-3))[:, None, None]
    log_info = {k: p[k] for k in ("sun_elev", "climate", "season", "wind", "precip", "lightning", "life", "behind_glass")}
    print(f"[{name}] physics: {log_info} | flames={len(p['flames'])} plumes={len(plumes)} leaves={0 if leaves is None else leaves.n} branch_snow={branch is not None} motes={motes is not None} breath={len(breath)} birds={birds is not None and birds.ok} butterflies={flies is not None and flies.ok} dapple={dapple is not None} cloth={float(soft['cloth'].max()):.1f} analysed {time.time() - t_a:.0f}s", flush=True)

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
            frame = skyR.render(base, t, max(3.0, min(45.0, abs(p["wind"]["speed"]) * 0.13)) * (1 if p["wind"]["direction"] == "right" else -1)) if skyR is not None else base
            dx, dy = veg.displacement(OH, OW, depth, weights={"grass": grass_w})
            U = abs(p["wind"]["speed"])
            amp = min(1.6, 0.35 + U / 160)
            fl = sample_wrap(blade_noise, (xs - math.copysign(U, u_full.mean().item()) * 0.5 * t) / 6.0, ys / 3.0 + t * 0.7)
            dx = dx + amp * fl * tip * (0.4 + 0.6 * depth)
            for bump, f, ph, A in breath:
                s_ = math.sin(2 * math.pi * f * t + ph)
                dy = dy - A * s_ * bump                           # the flank rises and falls
            # camera: a slow, rigid drift (one zoom, one pan for the whole picture). A painted depth map is too
            # blotchy for parallax: per-pixel depth shifts bend houses and walls, so the camera never uses it
            zf = 1.0 + 0.04 * e
            pan = pan_dir * (e - 0.5) * 16
            sx = OW / 2 + (xs - OW / 2) / zf - pan - dx
            sy = OH / 2 + (ys - OH / 2) / zf - dy
            if water is not None:
                water.step(t, dt)
                nx, ny = water.normals(OH, OW, t)
                sx, sy = sx + nx * 6, sy + ny * 6
            g = torch.stack([sx / (OW - 1) * 2 - 1, sy / (OH - 1) * 2 - 1], -1)[None]
            fr = F.grid_sample(frame[None], g, mode="bicubic", padding_mode="border", align_corners=True)[0].clamp(0, 1)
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
            if flame.max() > 0:
                # a flame flickers irregularly: band-limited noise (1-8 Hz), with occasional deeper dips
                f = float(sample_wrap(fog_noise, torch.tensor([t * 23.0], device=dev), torch.tensor([7.0], device=dev))[0]) * 0.7                     + float(sample_wrap(fog_noise, torch.tensor([t * 61.0], device=dev), torch.tensor([31.0], device=dev))[0]) * 0.3
                fr = fr * (1 + 0.14 * f * flame.clamp(0, 1.2))[None]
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
          "wind_speed": p["wind"]["speed"], "precip": p["precip"], "life": p["life"], "flames": len(p["flames"]),
          "sea": sea_like, "season": p["season"], "sun_elev": p["sun_elev"],
          "has_water": bool(float(water_m.max()) > 0.3), "has_trees": bool(float(tree.sum()) > 20000),
          "labels": [r.get("label", "") for r in desc.get("regions", [])] + [l.get("label", "") for l in desc.get("light_sources", [])],
          "lightning": [{"t0": float(e["t0"]), "bolt": bool(e["bolt"]), "x": float(e["x"]) / OW} for e in (lightning.ev if lightning else [])]}
    ev["motion_qa"] = motion_qa(qa_frames, {
        "grass": (grass_w > 0.3).float() * keep, "leaves": (tree > 0.5).float() * (1 - sky),
        "cloth_hair": ((soft["cloth"] + soft["hair"]) > 0.3).float(),
        "rigid": torch.maximum((rigid_box > 0.5).float(), ((grass < 0.1) & (tree < 0.1) & (sky < 0.1) & (water_m < 0.1) & ((soft["cloth"] + soft["hair"]) < 0.05)).float())},
        outdoor=not indoor)
    print(f"[{name}] motion QA: {ev['motion_qa']}", flush=True)
    _json.dump(ev, open(f"{OUT}/{name}_events.json", "w"))
    print(f"[{name}] rendered {secs}s in {time.time() - t_r:.0f}s", flush=True)
