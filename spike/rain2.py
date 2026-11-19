"""Rain v2: physically-motivated rain for still-image cinemagraphs (numpy/cv2, 1080p output space).

How real rain reads on camera, and what each part here does about it:
- A drop moving during the shutter becomes a streak; near drops move faster on screen -> longer, wider, blurrier.
  Far rain is not individual streaks but a moving grey curtain.               -> depth LAYERS + HAZE curtain
- Drops refract the sky dome, so a streak has roughly the sky's brightness: visible against dark
  things, invisible against bright sky.                                        -> composite towards SKY LIGHT, not white
- Wind gusts sweep sheets of heavier rain across the scene and swing the angle -> moving DENSITY field + angle sway
- Drops burst into tiny crowns where they hit the ground, and ring on water    -> SPLASHES / ripples
- Behind glass (interior) you see beads on the pane that refract a flipped,
  blurred view, and now and then one runs down                                 -> WindowDrops
Falling rain itself is never painted into the still image; it only exists here, so nothing sits frozen.
"""
import math

import cv2
import numpy as np


def _periodic_noise(h, w, scale, seed):
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2)
    spec = (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape)) * np.exp(-(f * scale) ** 2)
    n = np.fft.irfft2(spec, s=(h, w)).astype(np.float32)
    return (n - n.min()) / (n.max() - n.min() + 1e-6)


def _streak_texture(h, w, count, length, width, blur, seed):
    """Tileable texture of vertical streaks (drawn straight down; the angle is applied at sampling time).
    Each streak has its own length and strength and a brighter head, like a drop smeared by the shutter."""
    rng = np.random.default_rng(seed)
    tex = np.zeros((h, w), np.float32)
    for _ in range(count):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        ln = rng.uniform(*length)
        a = rng.uniform(0.35, 1.0)
        segs = 4
        for k in range(segs):              # fade from tail to head
            y0, y1 = y + ln * k / segs, y + ln * (k + 1) / segs
            val = a * (0.45 + 0.55 * (k + 1) / segs)
            for dx in (0, w):              # draw wrapped copies so the texture tiles horizontally
                for dy in (0, h):
                    cv2.line(tex, (int(x - dx), int(y0 - dy)), (int(x - dx), int(y1 - dy)), val, width, cv2.LINE_AA)
                    cv2.line(tex, (int(x + dx), int(y0 + dy)), (int(x + dx), int(y1 + dy)), val, width, cv2.LINE_AA)
    if blur:
        pad = int(blur * 4) + 2                       # blur with wrap-around so the texture still tiles
        tex = cv2.GaussianBlur(np.pad(tex, pad, mode="wrap"), (0, 0), blur)[pad:-pad, pad:-pad]
    return np.clip(tex, 0, 1)


# nearness p (0 far .. 1 at the lens), streaks per 1080p tile, length px, width px, blur, opacity, fall speed px/s
LAYERS = [
    (0.12, 2600, (8, 16), 1, 0.5, 0.20, 700),
    (0.35, 1300, (20, 40), 1, 0.7, 0.32, 1300),
    (0.65, 380, (55, 100), 2, 1.2, 0.30, 2300),
    (0.95, 45, (150, 240), 3, 3.5, 0.20, 3600),
]


class Rain2:
    def __init__(self, cfg, depth, sky, ground, water, seed, W=1920, H=1080, fps=30):
        self.cfg, self.W, self.H, self.fps = cfg, W, H, fps
        self.rng = np.random.default_rng(seed)
        inten = cfg.get("intensity", 1.0)                # 0.3 drizzle .. 1 rain .. 1.6 storm
        self.inten = inten
        self.layers = []
        for i, (p, n, ln, wd, bl, op, sp) in enumerate(LAYERS):
            n = int(n * inten * (0.6 if p > 0.9 and inten < 1 else 1))
            self.layers.append(dict(p=p, op=op, speed=sp * cfg.get("speed", 1.0),
                                    tex=_streak_texture(H, W, n, ln, wd, bl, seed * 10 + i)))
        self.base_angle = math.radians(cfg.get("angle", 10))
        self.gust = math.radians(cfg.get("gust", 4))
        self.curtain = _periodic_noise(H // 4, W // 4, 18, seed + 7)        # streaky far curtain, stretched later
        self.density = _periodic_noise(H // 8, W // 8, 6, seed + 8)         # sheets of heavier rain
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.X, self.Y = xx, yy
        self.depth, self.sky, self.water = depth, sky, water
        g = np.clip(ground, 0, 1)
        g[: int(H * 0.25)] = 0
        self.ground_pts = np.argwhere(g > 0.5)[:, ::-1] if g.max() > 0.5 else np.zeros((0, 2), int)
        self.water_pts = np.argwhere(water > 0.6)[:, ::-1] if water.max() > 0.6 else np.zeros((0, 2), int)
        self.splashes, self.ripples = [], []
        # light a raindrop carries: the sky's brightness (computed per frame from the frame itself)
        self.tint = np.array(cfg.get("tint", (0.92, 0.95, 1.0)), np.float32)
        self.gate = cfg.get("_gate")          # optional mask: rain only here (e.g. seen through a window)

    def _angle(self, t):
        return self.base_angle + self.gust * (0.6 * math.sin(t * 0.7) + 0.4 * math.sin(t * 1.9 + 1.3))

    def apply(self, fr, t):
        H, W = self.H, self.W
        ang = self._angle(t)
        lum = fr @ np.array([0.299, 0.587, 0.114], np.float32)
        sky_l = float(np.percentile(lum[self.sky > 0.5], 70)) if (self.sky > 0.5).sum() > 500 else float(np.percentile(lum, 85))
        light = np.clip(sky_l * 1.05 + 0.05, 0.25, 1.0) * self.tint * self.cfg.get("brightness", 1.0)
        # sheets of rain: density drifts with the wind
        dens = cv2.resize(np.roll(self.density, (int(-t * 3), int(t * 9 * math.tan(ang) + t * 4)), (0, 1)), (W, H),
                          interpolation=cv2.INTER_LINEAR)
        dens = 0.45 + 0.9 * dens
        gate = self.gate if self.gate is not None else 1.0

        # far curtain: a soft, fast, vertically stretched veil that greys out distance
        ch = cv2.resize(np.roll(self.curtain, (int(t * 260 / 4) % (H // 4), 0), (0, 1)), (W, H), interpolation=cv2.INTER_CUBIC)
        a = self.cfg.get("haze", 0.10) * self.inten * (0.4 + ch) * (1 - self.depth) ** 1.5 * dens * gate
        fr = fr + a[..., None] * (light - fr)

        for L in self.layers:
            sx = math.tan(ang)
            fall = L["speed"] * t
            mx = (self.X - sx * (self.Y + fall) + 13.0 * L["p"] * t) % W
            my = (self.Y - fall) % H
            s = cv2.remap(L["tex"], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
            # hidden behind anything nearer than this layer
            vis = np.clip((L["p"] - self.depth) / 0.08 + 0.5, 0, 1) if L["p"] < 0.9 else 1.0
            mod = dens if L["p"] < 0.9 else (0.7 + 0.3 * dens)
            a = s * L["op"] * vis * mod * gate * min(1.3, self.inten ** 0.5)
            fr = fr + a[..., None] * (light - fr) * 1.15

        # splashes: tiny crowns where drops hit the ground, rings on water
        rate = self.cfg.get("splash_rate", 90) * self.inten
        dt = 1.0 / self.fps
        if len(self.ground_pts):
            for _ in range(self.rng.poisson(rate * dt * 30)):
                x, y = self.ground_pts[self.rng.integers(len(self.ground_pts))]
                near = float(self.depth[y, x])
                self.splashes.append((float(x), float(y), t, near, self.rng.uniform(0, 6.28)))
        if len(self.water_pts):
            for _ in range(self.rng.poisson(rate * 0.25 * dt * 30)):
                x, y = self.water_pts[self.rng.integers(len(self.water_pts))]
                self.ripples.append((float(x), float(y), t, float(self.depth[y, x])))
        sp = np.zeros((H, W), np.float32)
        keep = []
        for x, y, t0, near, ph in self.splashes:
            age = t - t0
            if age > 0.14:
                continue
            keep.append((x, y, t0, near, ph))
            sz = 1.5 + 6 * near
            u = age / 0.14
            for k in range(4):
                ang_k = ph + k * 1.57 + 0.4 * math.sin(k)
                dx = math.cos(ang_k) * sz * u * 1.6
                dy = -abs(math.sin(ang_k)) * sz * (u - u * u) * 3.0
                cv2.circle(sp, (int(x + dx), int(y + dy)), max(1, int(0.5 + near * 1.5)), float(1 - u), -1, cv2.LINE_AA)
        self.splashes = keep
        keep = []
        for x, y, t0, near in self.ripples:
            age = t - t0
            if age > 0.7:
                continue
            keep.append((x, y, t0, near))
            r = (2 + 18 * near) * (age / 0.7) + 1
            cv2.ellipse(sp, (int(x), int(y)), (int(r), max(1, int(r * 0.3))), 0, 0, 360, float(0.6 * (1 - age / 0.7)), 1, cv2.LINE_AA)
        self.ripples = keep
        if sp.max() > 0:
            sp = cv2.GaussianBlur(sp, (0, 0), 0.6) * self.cfg.get("splash_opacity", 0.55)
            fr = fr + sp[..., None] * (light * 1.1 - fr)
        return np.clip(fr, 0, 1)


class WindowDrops:
    """Water beads on a window pane: each bead is a tiny lens showing a flipped, blurred view of what is behind it.
    A few drops run down now and then, leaving a trail of small beads."""

    def __init__(self, window, seed, W=1920, H=1080, fps=30, count=420):
        self.W, self.H, self.fps = W, H, fps
        self.rng = np.random.default_rng(seed)
        self.win = (window > 0.5).astype(np.float32)
        ys, xs = np.nonzero(self.win > 0)
        self.box = (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else (0, 0, W, H)
        r = self.rng
        self.drops = []
        for _ in range(count):
            i = r.integers(len(xs)) if len(xs) else 0
            rad = float(np.clip(r.lognormal(1.0, 0.55), 1.2, 11))
            self.drops.append([float(xs[i]), float(ys[i]), rad])
        self.runners = []
        self.next_run = r.uniform(0.5, 2.0)

    def _lens(self, drops):
        """Offset field (where each pixel looks), coverage alpha and shading for a list of beads."""
        H, W = self.H, self.W
        ox = np.zeros((H, W), np.float32); oy = np.zeros((H, W), np.float32)
        cov = np.zeros((H, W), np.float32); shade = np.zeros((H, W), np.float32)
        for x, y, rad in drops:
            R = int(math.ceil(rad)) + 1
            x0, y0 = int(x) - R, int(y) - R
            if x0 < 0 or y0 < 0 or x0 + 2 * R + 1 >= W or y0 + 2 * R + 1 >= H:
                continue
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
            yy = yy / 1.15                                   # beads sag a little: slightly taller than wide
            d = np.sqrt(xx ** 2 + yy ** 2) / rad
            inside = np.clip((1 - d) * rad, 0, 1)            # anti-aliased edge
            sl = (slice(y0, y0 + 2 * R + 1), slice(x0, x0 + 2 * R + 1))
            # a bead flips and minifies the scene behind it: look back across the centre, ~4 radii away
            # a bead is a strong lens: it shows a wide, flipped view (sky at its bottom, ground at its top)
            ox[sl] = np.where(inside > 0, -xx * 11.0 - xx, ox[sl])
            oy[sl] = np.where(inside > 0, -yy * 11.0 - yy - rad * 1.5, oy[sl])
            cov[sl] = np.maximum(cov[sl], inside)
            # dark rim at the bottom edge, bright speck upper-left
            # total internal reflection darkens the whole edge (most at the bottom); the specular glint is a tiny
            # sharp point that only larger beads show
            rim = np.clip((d - 0.6) / 0.4, 0, 1) * inside * (0.6 + 0.4 * np.clip(0.5 + yy / max(R, 1), 0, 1))
            spec = np.exp(-(((xx + rad * 0.35) ** 2 + (yy + rad * 0.4) ** 2) / (0.012 * rad * rad + 0.08))) * inside
            spec *= np.clip((rad - 1.8) / 2.0, 0, 1)
            shade[sl] += spec * 0.7 - rim * 0.55
        return ox, oy, cov, shade

    def apply(self, fr, t, behind_glass_blur=2.0):
        H, W = self.H, self.W
        dt = 1.0 / self.fps
        win3 = self.win[..., None]
        glass = cv2.GaussianBlur(fr, (0, 0), behind_glass_blur)          # the camera focuses on the room, not outside
        fr = fr * (1 - win3) + (glass * 0.96 + 0.03) * win3
        # runners: occasionally a bead gets heavy and slides down, leaving tiny beads behind
        if t >= self.next_run:
            x0, y0, x1, y1 = self.box
            self.runners.append([self.rng.uniform(x0 + 20, x1 - 20), self.rng.uniform(y0, y0 + (y1 - y0) * 0.4),
                                 self.rng.uniform(3.5, 6.5), 0.0, self.rng.uniform(0, 6.28)])
            self.next_run = t + self.rng.uniform(1.5, 4.0)
        alive = []
        for rnr in self.runners:
            x, y, rad, v, ph = rnr
            v = min(v + 260 * dt, 160)                                       # accelerates, then terminal-ish
            ny = y + v * dt
            nx = x + 0.8 * math.sin(ny * 0.05 + ph)                          # wobbles across the glass
            if int(ny) % 9 == 0:
                self.drops.append([nx + self.rng.normal(0, 0.8), ny - rad * 1.2, self.rng.uniform(0.8, 1.8)])
            if 0 < ny < H - 5 and self.win[int(ny), int(np.clip(nx, 0, W - 1))] > 0:
                alive.append([nx, ny, rad, v, ph])
        self.runners = alive
        ox, oy, cov, shade = self._lens(self.drops + [[r[0], r[1], r[2]] for r in self.runners])
        cov *= self.win
        mx = (np.arange(W, dtype=np.float32)[None, :] + ox)
        my = (np.arange(H, dtype=np.float32)[:, None] + oy)
        seen = cv2.remap(cv2.GaussianBlur(fr, (0, 0), 1.2), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        fr = fr * (1 - cov[..., None]) + seen * cov[..., None]
        fr = fr + (shade * self.win)[..., None] * 0.35
        return np.clip(fr, 0, 1)
