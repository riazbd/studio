"""GPU (torch) effects for the physical world. Every colour comes from the light model / the frame's own light;
every motion comes from the shared wind field, gravity and drag. Frames are float tensors [3,H,W] in 0..1."""
import math

import cv2

import numpy as np
import torch
import torch.nn.functional as F

from rain2 import LAYERS, _streak_texture              # local-import
from world import periodic_noise, sample_wrap           # local-import


def gblur(x, sigma):
    """Separable gaussian blur for [H,W] or [C,H,W] tensors."""
    if sigma <= 0.3:
        return x
    r = int(math.ceil(sigma * 3))
    k = torch.exp(-(torch.arange(-r, r + 1, device=x.device).float() ** 2) / (2 * sigma * sigma))
    k = k / k.sum()
    squeeze = x.dim() == 2
    y = x[None] if squeeze else x
    C = y.shape[0]
    y = F.conv2d(y[:, None], k.view(1, 1, 1, -1), padding=(0, r))
    y = F.conv2d(y, k.view(1, 1, -1, 1), padding=(r, 0))[:, 0]
    return y[0] if squeeze else y


def splat(H, W, x, y, val, dev):
    """Accumulate point values into an image (nearest pixel). x,y,val: 1-D tensors."""
    img = torch.zeros(H * W, device=dev)
    xi, yi = x.round().long(), y.round().long()
    ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
    img.index_add_(0, (yi[ok] * W + xi[ok]), val[ok])
    return img.view(H, W)


def scene_light(frame, sky, ambient_rgb):
    """The light a raindrop/snowflake carries: the sky's brightness with the ambient hue."""
    lum = (frame * torch.tensor([0.299, 0.587, 0.114], device=frame.device)[:, None, None]).sum(0)
    m = sky > 0.5
    sky_l = float(torch.quantile(lum[m][::31], 0.7)) if int(m.sum()) > 800 else float(torch.quantile(lum.flatten()[::97], 0.85))
    hue = torch.tensor(ambient_rgb, device=frame.device)
    hue = hue / hue.max().clamp(min=1e-3)
    return (min(1.0, sky_l * 1.08 + 0.05) * (0.7 + 0.3 * hue))[:, None, None]


class Rain:
    """Layered streaks (near = long/fast/blurred, far = short/dim + a moving curtain). The streak angle is
    physics: horizontal wind over fall speed, varying with the gusts. Splashes are ballistic crowns."""

    def __init__(self, intensity, wind, depth, sky, gate, ground, water, dev, H=1080, W=1920, seed=0, far_only=False):
        self.dev, self.H, self.W, self.wind, self.inten = dev, H, W, wind, intensity
        self.depth, self.sky, self.gate = depth, sky, gate
        # behind glass the room itself is dry: only the distant layers exist, beyond the pane
        self.layers = [dict(p=p, op=op, vfall=sp, tex=torch.from_numpy(_streak_texture(H, W, int(n * intensity), ln, wd, bl, seed * 7 + i)).to(dev))
                       for i, (p, n, ln, wd, bl, op, sp) in enumerate(LAYERS) if not (far_only and p > 0.4)]
        self.curtain = periodic_noise(H // 4, W // 4, 18, seed + 3, dev)
        self.density = periodic_noise(H // 8, W // 8, 6, seed + 4, dev)
        ys, xs = torch.meshgrid(torch.arange(H, device=dev).float(), torch.arange(W, device=dev).float(), indexing="ij")
        self.X, self.Y = xs, ys
        g = (ground > 0.5) & (gate > 0.5)
        self.ground_pts = torch.nonzero(g).float()
        self.splash = torch.zeros(0, 6, device=dev)          # x, y, vx, vy, age, size
        self.gen = torch.Generator(device="cpu").manual_seed(seed)
        self.water = water

    def _sample(self, tex, mx, my):
        return sample_wrap(tex, mx, my)

    def apply(self, fr, t, dt, light, u_full):
        H, W = self.H, self.W
        dens = 0.45 + 0.9 * (F.interpolate(self.density[None, None], size=(H, W), mode="bilinear", align_corners=False)[0, 0]
                             .roll(int(float(u_full.mean()) * t * 0.5) % W, 1) * 0.25 + 0.5).clamp(0, 1)
        # far curtain greys the distance
        ch = F.interpolate(self.curtain[None, None], size=(H, W), mode="bicubic", align_corners=False)[0, 0].roll(int(t * 260) % H, 0)
        a = 0.12 * self.inten * (0.6 + 0.25 * ch).clamp(0, 1.5) * (1 - self.depth) ** 1.5 * dens * self.gate
        fr = fr + a[None] * (light - fr)
        for L in self.layers:
            drift = 0.55 + 0.45 * L["p"]
            slope = u_full * drift / L["vfall"]
            fall = L["vfall"] * t
            # tilt comes from the CURRENT wind/fall ratio only; the drift is the integrated mean wind (no growing shear -> no moire)
            s = self._sample(L["tex"], self.X - slope * self.Y - float(u_full.mean()) * drift * t, self.Y - fall)
            vis = ((L["p"] - self.depth) / 0.08 + 0.5).clamp(0, 1) if L["p"] < 0.9 else 1.0
            a = s * L["op"] * vis * dens * self.gate * min(1.3, self.inten ** 0.5 * 1.1)
            fr = fr + a[None] * (light - fr) * 1.1
        # splashes: crowns of 4 droplets thrown up and out, falling back under gravity
        n_new = int(np.random.default_rng(int(t * 1000)).poisson(self.inten * 900 * dt)) if len(self.ground_pts) else 0
        if n_new:
            idx = torch.randint(len(self.ground_pts), (n_new,), generator=self.gen).to(self.dev)
            pts = self.ground_pts[idx]
            near = self.depth[pts[:, 0].long(), pts[:, 1].long()]
            ang = torch.rand(n_new, 4, generator=self.gen).to(self.dev) * 6.283
            sp = (30 + 90 * near)[:, None]
            new = torch.stack([pts[:, 1:2].expand(-1, 4), pts[:, 0:1].expand(-1, 4), torch.cos(ang) * sp, -(60 + 140 * near)[:, None] * (0.6 + 0.4 * torch.rand(n_new, 4, generator=self.gen).to(self.dev)),
                               torch.zeros(n_new, 4, device=self.dev), (0.5 + 1.5 * near)[:, None].expand(-1, 4)], -1).reshape(-1, 6)
            self.splash = torch.cat([self.splash, new])
            if self.water is not None:
                for k in range(min(n_new, 40)):
                    y, x = pts[k].tolist()
                    if float(self.water.mask[int(y), int(x)]) > 0.5:
                        self.water.drop(x, y, 0.6 + 0.6 * float(near[k]))
        if len(self.splash):
            s = self.splash
            s[:, 0] += s[:, 2] * dt; s[:, 1] += s[:, 3] * dt; s[:, 3] += 900 * dt; s[:, 4] += dt
            self.splash = s[s[:, 4] < 0.16]
            s = self.splash
            img = splat(H, W, s[:, 0], s[:, 1], (1 - s[:, 4] / 0.16) * 0.8, self.dev)
            img = gblur(img, 0.8) * 1.6
            fr = fr + img[None] * (light * 1.1 - fr)
        return fr.clamp(0, 1)


class Particles:
    """Snow / petals / fireflies: point masses with gravity, drag towards the local wind, and inertia.
    dv/dt = g + (u_wind - v) / tau.  Light flakes (small tau) follow every eddy; heavier ones lag."""

    def __init__(self, kind, n, depth, wind, dev, H=1080, W=1920, seed=0, region=None):
        self.kind, self.dev, self.H, self.W, self.wind, self.depth = kind, dev, H, W, wind, depth
        g = torch.Generator(device="cpu").manual_seed(seed)
        r = lambda *s: torch.rand(*s, generator=g).to(dev)
        self.p = r(n) ** 0.8                                  # nearness of each particle
        if region is not None and int(region.sum()) > 100:
            pts = torch.nonzero(region > 0.5).float()
            pick = pts[torch.randint(len(pts), (n,), generator=g).to(dev)]
            self.x, self.y = pick[:, 1].clone(), pick[:, 0].clone()
            self.home = torch.stack([self.x.clone(), self.y.clone()], 1)
        else:
            self.x, self.y = r(n) * W, r(n) * H * 2 - H
            self.home = None
        self.vx, self.vy = torch.zeros(n, device=dev), torch.zeros(n, device=dev)
        self.phase = r(n) * 6.283
        if kind == "snow":
            self.fall, self.tau = 25 + 70 * self.p, 0.25 + 0.4 * r(n)
        elif kind == "fireflies":
            self.fall, self.tau = torch.zeros(n, device=dev), torch.full((n,), 1.5, device=dev)

    def step(self, t, dt):
        ux, uy = self.wind.at(t, self.x.clamp(0, self.W - 1), self.y.clamp(0, self.H - 1))
        scale = 0.25 + 0.75 * self.p                         # parallax: far things move less on screen
        if self.kind == "snow":
            # flakes are light, irregular plates: they flutter side to side (~0.5-1.5 Hz) as they sink
            flutter = (6 + 14 * self.p) * torch.sin(t * (3 + 6 * self.tau) + self.phase)
            tx, ty = ux * scale + flutter, uy * scale + self.fall
            self.vx += (tx - self.vx) / self.tau * dt
            self.vy += (ty - self.vy) / self.tau * dt
            self.x = (self.x + self.vx * dt) % self.W
            self.y = self.y + self.vy * dt
            wrap = self.y > self.H + 10
            self.y[wrap] -= self.H + 40
        elif self.kind == "fireflies":
            # fireflies fly on their own, loosely around where they live, nudged by the breeze
            # each firefly follows its own wandering path (smooth noise, never a repeating loop): slow drifts,
            # small hovers, the odd short dart; the breeze nudges them
            if not hasattr(self, "wander"):
                self.wander = periodic_noise(512, 64, 3, 77, self.dev)
            k = torch.arange(len(self.x), device=self.dev).float() % 64
            s = t * (0.25 + 0.35 * self.p) * 6 + self.phase * 40
            wx = sample_wrap(self.wander, s, k) * 38
            wy = sample_wrap(self.wander, s + 211.0, k + 17) * 18 - 4 * t * 0.3
            self.x = self.home[:, 0] + wx + ux * 0.05 * t
            self.y = self.home[:, 1] + wy

    def render(self, fr, t, light_rgb):
        H, W = self.H, self.W
        xi, yi = self.x.clamp(0, W - 1).long(), self.y.clamp(0, H - 1).long()
        vis = (self.p >= self.depth[yi, xi] - 0.05).float() * ((self.y >= 0) & (self.y < H)).float()
        if self.kind == "snow":
            out = torch.zeros(H, W, device=self.dev)
            for lo, hi, sig, gain in ((0, .5, .7, 1.2), (.5, .85, 1.3, 3.0), (.85, 1.01, 3.0, 14.0)):
                m = (self.p >= lo) & (self.p < hi)
                out = out + gblur(splat(H, W, self.x[m], self.y[m], (0.6 + 0.4 * self.p[m]) * vis[m], self.dev), sig) * gain
            # a flake only reflects the light falling on it: greyer than a bright sky, whiter than dark walls
            snow_col = light_rgb.clamp(max=1.0) * 0.82 + 0.03
            return (fr + out.clamp(0, 1)[None] * (snow_col - fr)).clamp(0, 1)
        if self.kind == "fireflies":
            blink = (torch.sin(t * (0.8 + self.p) + self.phase) * 1.6 - 0.4).clamp(min=0) ** 1.5
            core = splat(H, W, self.x, self.y, blink * vis, self.dev)
            glow = gblur(core, 1.2) * 9 + gblur(core, 5) * 60 + gblur(core, 16) * 150   # bright core, soft halo, faint air glow
            col = torch.tensor([1.0, 0.92, 0.45], device=self.dev)[:, None, None]   # bioluminescence is its own light
            return (fr + glow.clamp(0, 2)[None] * col * 0.5).clamp(0, 1)
        return fr


class Sky:
    """Clouds move; the sky's own colour does not. The sky layer is split into a smooth, static background
    (the gradient, the sunset glow) and the cloud detail. The detail drifts with the wind aloft and slowly
    reshapes. Perspective: overhead clouds are nearer, so they cross the screen faster than clouds near the horizon."""

    def __init__(self, sky_layer, sky_mask, wind, dev, H=1080, W=1920, sigma=45):
        self.dev, self.H, self.W, self.wind = dev, H, W, wind
        self.mask = sky_mask
        self.bg = gblur(sky_layer, sigma)                      # static sky: gradients and glows stay where they are
        self.detail = sky_layer - self.bg                      # the clouds themselves
        # light shafts and the glow around the sun belong to the sun, not to the clouds: keep them still
        lum = (gblur(sky_layer, 25) * torch.tensor([0.299, 0.587, 0.114], device=dev)[:, None, None]).sum(0)
        sat = sky_layer.max(0).values - sky_layer.min(0).values
        glare = ((lum - 0.78) / 0.12).clamp(0, 1) * ((0.18 - gblur(sat, 25)) / 0.1).clamp(0, 1)
        self.still = gblur(glare, 20).clamp(0, 1)
        self.sky_layer = sky_layer
        rows = torch.nonzero(sky_mask > 0.5)
        horizon = float(rows[:, 0].float().quantile(0.97)) if len(rows) else H * 0.6
        ys = torch.arange(H, device=dev).float()
        # apparent speed: 1 at the top of the frame (overhead), falling to ~0.15 at the horizon
        self.persp = (0.15 + 0.85 * ((horizon - ys) / max(horizon, 1)).clamp(0, 1) ** 1.3)[:, None]
        yy, xx = torch.meshgrid(ys, torch.arange(W, device=dev).float(), indexing="ij")
        self.X, self.Y = xx, yy

    def render(self, base, t, aloft_speed):
        """aloft_speed: signed px/s for overhead clouds."""
        vx, vy = self.wind.field(t * 0.12)                     # slowly varying flow for billowing
        fx = F.interpolate(vx[None, None], size=(self.H, self.W), mode="bicubic", align_corners=False)[0, 0]
        fy = F.interpolate(vy[None, None], size=(self.H, self.W), mode="bicubic", align_corners=False)[0, 0]
        m = float(fx.mean())
        morph = 5.0 / max(abs(m), 1.0)
        sx = self.X - aloft_speed * self.persp * t - (fx - m) * morph
        sy = self.Y - fy * morph * 0.5
        g = torch.stack([sx / (self.W - 1) * 2 - 1, sy / (self.H - 1) * 2 - 1], -1)[None]
        moved = F.grid_sample(self.detail[None], g, mode="bilinear", padding_mode="reflection", align_corners=True)[0]
        sky = (self.bg + moved).clamp(0, 1)
        sky = sky * (1 - self.still[None]) + self.sky_layer * self.still[None]
        return base * (1 - self.mask[None]) + sky * self.mask[None]


class Plume:
    """Steam or smoke rising from a source. Buoyancy lifts it at speed w; the local wind bends the column
    (tilt = u/w); entrainment widens it (~10 deg half-angle); turbulence is a noise texture advected up the
    column, its wobble growing with height; steam evaporates within a few source widths, smoke lingers.
    It sits at the source's depth, so anything nearer the camera hides it."""

    def __init__(self, kind, box, depth, wind, indoor, dev, H=1080, W=1920, seed=0):
        x0, y0, x1, y1 = box
        self.kind, self.wind, self.indoor, self.dev, self.H, self.W = kind, wind, indoor, dev, H, W
        self.sx = (x0 + x1) / 2 * W
        self.sy = (y0 + 0.08 * (y1 - y0)) * H                   # rim / chimney top
        self.s = max(8.0, min(80.0, (x1 - x0) * W * (0.45 if kind == "steam" else 0.6)))
        self.w = 28.0 if kind == "steam" else 40.0             # rise speed px/s
        self.L = self.s * (3.5 if kind == "steam" else 18.0)   # how high it survives
        iy, ix = int(min(H - 1, max(0, self.sy + 4))), int(min(W - 1, max(0, self.sx)))
        self.dsrc = float(depth[iy, ix])
        self.vis = ((self.dsrc + 0.04 - depth) / 0.03).clamp(0, 1)   # nearer things occlude
        self.noise = periodic_noise(256, 256, 6, seed, dev)
        self.noise2 = periodic_noise(256, 256, 14, seed + 1, dev)
        ys, xs = torch.meshgrid(torch.arange(H, device=dev).float(), torch.arange(W, device=dev).float(), indexing="ij")
        self.xs, self.ys = xs, ys

    def apply(self, fr, t, light):
        if self.indoor:
            u = 2.0 * math.sin(t * 0.37) + 1.5 * math.sin(t * 0.91 + 1)   # room drafts only
        else:
            u, _ = self.wind.at(t, torch.tensor([self.sx], device=self.dev), torch.tensor([self.sy], device=self.dev))
            u = float(u[0])
        # the column leans by u/w; measure along and across its axis so the cross-section stays round
        vx, vy = 0.8 * u, -self.w
        speed = math.hypot(vx, vy); dxn, dyn = vx / speed, vy / speed
        rx, ry = self.xs - self.sx, self.ys - self.sy
        along = rx * dxn + ry * dyn
        across = -rx * dyn + ry * dxn
        h = along.clamp(min=0)
        wob = (0.1 * self.s + 0.08 * h) * sample_wrap(self.noise2, (h - t * speed) / 45.0, torch.zeros_like(h) + 7.0)
        sig = self.s / 2 + h * 0.17                             # entrainment: ~10 deg half-angle
        core = torch.exp(-((across - wob) ** 2) / (2 * sig * sig)) * (self.s / 2 / sig)
        turb = sample_wrap(self.noise, (across - wob) / 9.0, (along - speed * t) / 9.0)
        fade = torch.exp(-h / self.L) * (along / (0.4 * self.s + 1)).clamp(0, 1)
        dens = core * fade * torch.exp(0.55 * turb - 0.15) * self.vis
        if self.kind == "steam":
            a = (dens * 0.45).clamp(0, 0.5)[None]
            col = (light * 1.15 + 0.08).clamp(0, 1)            # tiny droplets scatter the room's light
        else:
            # thin wood smoke scatters the ambient light: a soft grey near the sky's own brightness
            # (lighter than dark trees behind it, slightly darker than a bright sky)
            a = (dens * 0.42).clamp(0, 0.45)[None]
            col = light * 0.85 + 0.03
        return fr + a * (col - fr)


class Leaves:
    """Falling leaves. A leaf is a flat plate: it does not fall straight, it swings side to side (falling-leaf
    flutter), gliding fast through the bottom of each swing and nearly stopping at the ends, while it tumbles.
    It drifts with the local wind, lands on the ground, and a strong gust skitters it along before it settles.
    Colours are sampled from the painting's own foliage, so the leaves always match the tree they came from."""

    def __init__(self, n, tree, ground, master, depth, wind, dev, H=1080, W=1920, seed=0):
        self.dev, self.H, self.W, self.wind, self.depth = dev, H, W, wind, depth
        g = torch.Generator(device="cpu").manual_seed(seed)
        self.g = g
        self.r = lambda *s: torch.rand(*s, generator=g).to(dev)
        self.src = torch.nonzero(tree > 0.6).float()
        self.gnd = torch.nonzero(ground > 0.5).float()
        cols = master[:, self.src[:, 0].long(), self.src[:, 1].long()].T if len(self.src) else torch.ones(1, 3, device=dev) * 0.5
        lum = cols.mean(1)
        self.cols = cols[(lum > lum.quantile(0.3)) & (lum < lum.quantile(0.97))]      # skip deep shadows / highlights
        self.n = n
        self.x = torch.zeros(n, device=dev); self.y = torch.zeros(n, device=dev)
        self.land = torch.zeros(n, device=dev); self.age = torch.zeros(n, device=dev)
        self.rest = torch.zeros(n, device=dev); self.p = torch.zeros(n, device=dev)
        self.col = torch.zeros(n, 3, device=dev); self.ph = torch.zeros(n, device=dev)
        self.w = torch.zeros(n, device=dev); self.A = torch.zeros(n, device=dev); self.cx = torch.zeros(n, device=dev)
        self.spin = torch.zeros(n, device=dev); self.size = torch.zeros(n, device=dev)
        self._spawn(torch.ones(n, dtype=torch.bool, device=dev), first=True)

    def _spawn(self, m, first=False):
        k = int(m.sum())
        if k == 0 or len(self.src) == 0:
            return
        s = self.src[torch.randint(len(self.src), (k,), generator=self.g).to(self.dev)]
        self.cx[m], self.y[m] = s[:, 1], s[:, 0]
        if first:                                           # start the clip with leaves already in the air
            self.y[m] = self.y[m] + self.r(k) * 250
        self.x[m] = self.cx[m]
        near = self.depth[s[:, 0].long(), s[:, 1].long()]
        self.p[m] = near
        gp = self.gnd[torch.randint(len(self.gnd), (k,), generator=self.g).to(self.dev)] if len(self.gnd) else None
        self.land[m] = torch.maximum(gp[:, 0], s[:, 0] + 80) if gp is not None else s[:, 0] + 300
        self.col[m] = self.cols[torch.randint(len(self.cols), (k,), generator=self.g).to(self.dev)]
        self.ph[m] = self.r(k) * 6.283
        self.w[m] = 2.2 + 1.6 * self.r(k)                    # swing rate (rad/s)
        self.A[m] = (12 + 22 * self.r(k)) * (0.4 + 0.6 * near)
        self.spin[m] = (self.r(k) - 0.5) * 8
        self.size[m] = (3.0 + 4.0 * self.r(k)) * (0.5 + 1.2 * near)
        self.age[m] = 0; self.rest[m] = 0

    def step(self, t, dt):
        ux, _ = self.wind.at(t, self.x.clamp(0, self.W - 1), self.y.clamp(0, self.H - 1))
        scale = 0.3 + 0.7 * self.p
        air = self.rest == 0
        swing = torch.sin(self.w * t + self.ph)
        # glide: sinks fastest through the middle of the swing, nearly hangs at the ends
        vy = (35 + 45 * (1 - swing.abs())) * (0.4 + 0.6 * self.p)
        self.cx = self.cx + torch.where(air, ux * scale * 0.55 * dt, torch.zeros_like(ux))
        self.x = torch.where(air, self.cx + self.A * swing, self.x)
        self.y = torch.where(air, self.y + vy * dt, self.y)
        landed = air & (self.y >= self.land)
        self.rest[landed] = 1e-3
        on = self.rest > 0
        gust = ux.abs() > 140                                 # only a real gust can move a leaf lying on the ground
        self.x = torch.where(on & gust, self.x + ux * scale * 0.25 * dt, self.x)
        self.rest = torch.where(on, self.rest + dt, self.rest)
        self.age += dt
        self._spawn((self.rest > 2.5) | (self.x < -40) | (self.x > self.W + 40))

    def render(self, fr, t):
        H, W = self.H, self.W
        out = fr
        rot = self.spin * t + self.ph
        flat = torch.cos(rot).abs() * 0.8 + 0.2                 # tumbling: seen edge-on, it narrows
        alpha_all = torch.where(self.rest > 0, (1 - (self.rest - 1.5).clamp(0, 1)), torch.ones_like(self.rest))
        R = 8
        oy, ox = torch.meshgrid(torch.arange(-R, R + 1, device=self.dev).float(), torch.arange(-R, R + 1, device=self.dev).float(), indexing="ij")
        for i in range(self.n):
            x, y = float(self.x[i]), float(self.y[i])
            xi, yi = int(round(x)), int(round(y))
            if xi < R or yi < R or xi >= W - R or yi >= H - R:
                continue
            if float(self.depth[yi, xi]) > float(self.p[i]) + 0.05:   # behind something nearer
                continue
            a = float(rot[i]) * 0.5
            c, s = math.cos(a), math.sin(a)
            lx = ((ox - (x - xi)) * c + (oy - (y - yi)) * s) / max(0.6, float(self.size[i]))
            ly = (-(ox - (x - xi)) * s + (oy - (y - yi)) * c) / max(0.4, float(self.size[i]) * 0.5 * float(flat[i]))
            m = (1.2 - (lx * lx + ly * ly)).clamp(0, 0.25) * 4 * float(alpha_all[i])
            shade = 0.75 + 0.25 * float(flat[i])            # the underside faces away from the light
            col = (self.col[i] * shade)[:, None, None]
            patch = out[:, yi - R:yi + R + 1, xi - R:xi + R + 1]
            out[:, yi - R:yi + R + 1, xi - R:xi + R + 1] = patch + m[None] * (col - patch)
        return out


class BranchSnow:
    """Snow lying on branches. A gust (or just the load) lets a clump slip off: it drops as a lump, breaks into
    powder, the powder drifts downwind and settles slowly. Events are rare and stronger when the wind gusts."""

    def __init__(self, snowy, wind, depth, dev, H=1080, W=1920, seed=0):
        self.pts = torch.nonzero(snowy > 0.5).float()
        self.wind, self.depth, self.dev, self.H, self.W = wind, depth, dev, H, W
        self.g = torch.Generator(device="cpu").manual_seed(seed)
        self.parts = torch.zeros(0, 6, device=dev)            # x, y, vx, vy, age, life
        self.next_t = 1.0

    def _rand(self, *s):
        return torch.rand(*s, generator=self.g).to(self.dev)

    def step(self, t, dt):
        if len(self.pts) and t >= self.next_t:
            c = self.pts[int(self._rand(1) * len(self.pts))]
            n = 90
            x = c[1] + torch.randn(n, generator=self.g).to(self.dev) * 7
            y = c[0] + torch.randn(n, generator=self.g).to(self.dev) * 4
            ux, _ = self.wind.at(t, x[:1], y[:1])
            vx = ux[0] * 0.2 + torch.randn(n, generator=self.g).to(self.dev) * 12
            vy = self._rand(n) * 30 + 10
            life = 2.0 + self._rand(n) * 2.5
            self.parts = torch.cat([self.parts, torch.stack([x, y, vx, vy, torch.zeros(n, device=self.dev), life], 1)])
            gust = float(self.wind.g)
            self.next_t = t + 1.5 + float(self._rand(1)) * (6.0 / (0.5 + gust))
        if len(self.parts):
            P = self.parts
            ux, uy = self.wind.at(t, P[:, 0].clamp(0, self.W - 1), P[:, 1].clamp(0, self.H - 1))
            powder = (P[:, 4] > 0.25).float()                  # first a falling lump, then drifting powder
            tau = 0.15 + 1.2 * powder
            P[:, 2] += ((ux * 0.5) - P[:, 2]) / tau * dt * powder
            P[:, 3] += (900 * (1 - powder) * dt) + ((uy * 0.3 + 30) - P[:, 3]) / tau * dt * powder
            P[:, 0] += P[:, 2] * dt; P[:, 1] += P[:, 3] * dt; P[:, 4] += dt
            self.parts = P[(P[:, 4] < P[:, 5]) & (P[:, 1] < self.H + 5)]

    def render(self, fr, light):
        if not len(self.parts):
            return fr
        from_age = (1 - self.parts[:, 4] / self.parts[:, 5]).clamp(0, 1)
        img = splat(self.H, self.W, self.parts[:, 0], self.parts[:, 1], from_age * 0.5, self.dev)
        img = gblur(img, 1.2) * 4 + gblur(img, 4) * 6
        col = (light * 1.05 + 0.08).clamp(0, 1)
        return fr + img.clamp(0, 0.8)[None] * (col - fr)


class Motes:
    """Dust and pollen in sunbeams. Motes are everywhere in the air but are only seen where a beam lights them
    against darker surroundings (strong forward scattering). They drift on tiny convection currents and
    Brownian jitter, and glint as their flat facets turn toward the light."""

    def __init__(self, beam, key_rgb, depth, wind, dev, n=320, H=1080, W=1920, seed=0):
        self.beam, self.dev, self.H, self.W, self.wind = beam, dev, H, W, wind
        g = torch.Generator(device="cpu").manual_seed(seed)
        r = lambda *s_: torch.rand(*s_, generator=g).to(dev)
        pts = torch.nonzero(beam > 0.2).float()
        pick = pts[torch.randint(len(pts), (n,), generator=g).to(dev)] if len(pts) else torch.zeros(n, 2, device=dev)
        self.x, self.y = pick[:, 1].clone(), pick[:, 0].clone()
        self.p = r(n)
        self.ph, self.w = r(n) * 6.283, 1.5 + 4 * r(n)
        self.col = torch.tensor(key_rgb, device=dev)[:, None, None]
        self.g = g

    def step(self, t, dt):
        n = len(self.x)
        ux, _ = self.wind.at(t, self.x.clamp(0, self.W - 1), self.y.clamp(0, self.H - 1))
        jx = torch.randn(n, generator=self.g).to(self.dev); jy = torch.randn(n, generator=self.g).to(self.dev)
        self.x = (self.x + (ux * 0.04 + 4 * torch.sin(t * 0.3 + self.ph)) * dt + jx * 0.6) % self.W
        self.y = (self.y + (-3.0 + 2 * torch.cos(t * 0.23 + self.ph)) * dt + jy * 0.6) % self.H

    def render(self, fr, t):
        xi, yi = self.x.long().clamp(0, self.W - 1), self.y.long().clamp(0, self.H - 1)
        lit = self.beam[yi, xi]
        glint = 0.25 + 0.75 * torch.sin(self.w * t + self.ph).abs() ** 4
        val = lit * glint * (0.4 + 0.6 * self.p)
        near = self.p > 0.8
        img = gblur(splat(self.H, self.W, self.x[~near], self.y[~near], val[~near], self.dev), 0.8) * 2.5
        img = img + gblur(splat(self.H, self.W, self.x[near], self.y[near], val[near], self.dev), 2.5) * 10
        return fr + img.clamp(0, 0.6)[None] * self.col


class Birds:
    """Birds crossing the sky. Far away they are tiny dark silhouettes: wings beat ~3-5 Hz in short bursts
    between glides; a flock flies in a loose V (migrating) or a loose line (going home at dusk).
    Their colour is the sky's own colour, darkened and softened by the air between us (aerial perspective)."""

    def __init__(self, kind, sky, wind, dev, secs, H=1080, W=1920, seed=0):
        self.dev, self.H, self.W, self.kind = dev, H, W, kind
        rng = np.random.default_rng(seed)
        rows = torch.nonzero(sky > 0.7)
        self.ok = len(rows) > 5000
        if not self.ok:
            return
        top = float(rows[:, 0].float().quantile(0.05)); bot = float(rows[:, 0].float().quantile(0.6))
        self.birds = []                                        # x0, y0, vx, vy, t0, size, phase, beat
        n_flocks = max(1, int(secs / 9)) if kind != "single" else max(1, int(secs / 6))
        for f in range(n_flocks):
            t0 = rng.uniform(0, max(0.5, secs * 0.6))
            dirn = rng.choice([-1, 1])
            y = rng.uniform(top, bot); speed = rng.uniform(45, 85) * (0.6 + 0.4 * (bot - y) / max(bot - top, 1))
            size = rng.uniform(4, 7) * (1.2 - 0.5 * (y - top) / max(bot - top, 1))
            count = {"migrating": rng.integers(7, 14), "evening": rng.integers(3, 8), "single": 1}[kind]
            x_start = -30 if dirn > 0 else W + 30
            for k in range(count):
                side = 1 if k % 2 else -1
                rank = (k + 1) // 2
                if kind == "migrating":
                    off_x, off_y = -dirn * rank * 16, side * rank * 9
                else:
                    off_x, off_y = -dirn * (k * rng.uniform(18, 40)), rng.normal(0, 10)
                self.birds.append([x_start + off_x, y + off_y, dirn * speed, rng.normal(0, 2), t0,
                                   size * rng.uniform(0.85, 1.1), rng.uniform(0, 6.28), rng.uniform(3.2, 4.8)])

    def render(self, fr, t, sky_rgb):
        if not self.ok:
            return fr
        m = np.zeros((self.H, self.W), np.float32)
        for x0, y0, vx, vy, t0, s, ph, beat in self.birds:
            if t < t0:
                continue
            dt = t - t0
            x, y = x0 + vx * dt, y0 + vy * dt + 2.0 * math.sin(dt * 0.8 + ph)
            if not (-20 < x < self.W + 20):
                continue
            # flap in bursts, glide in between (wings held slightly up)
            burst = math.sin(dt * 0.9 + ph) > -0.2
            wing = math.sin(2 * math.pi * beat * dt + ph) if burst else 0.25
            lift = wing * s * 0.7
            pts = np.array([[x - s, y - lift], [x - s * 0.35, y - lift * 0.3 - s * 0.12], [x, y],
                            [x + s * 0.35, y - lift * 0.3 - s * 0.12], [x + s, y - lift]], np.float32)
            cv2.polylines(m, [np.round(pts * 4).astype(np.int32)], False, 1.0, max(1, int(s * 0.35 * 4 / 2.5)), cv2.LINE_AA, shift=2)
        if m.max() == 0:
            return fr
        mt = torch.from_numpy(cv2.GaussianBlur(m, (0, 0), 0.6)).to(self.dev).clamp(0, 1)
        col = sky_rgb * 0.38                                          # a silhouette, softened by distance
        return fr + mt[None] * 0.85 * (col - fr)


class Butterflies:
    """A few butterflies over flowers and grass on warm days: erratic, bobbing flight (they flap in bursts and
    their path jinks), wings seen as a flickering pair of coloured spots."""

    COLOURS = [(1.0, 0.95, 0.85), (1.0, 0.85, 0.3), (0.98, 0.6, 0.2), (0.85, 0.9, 1.0)]

    def __init__(self, region, depth, dev, n=3, H=1080, W=1920, seed=0):
        self.dev, self.H, self.W = dev, H, W
        rng = np.random.default_rng(seed)
        pts = torch.nonzero(region > 0.5)
        self.ok = len(pts) > 2000
        if not self.ok:
            return
        pick = pts[torch.from_numpy(rng.integers(0, len(pts), n)).to(dev)].float().cpu().numpy()
        self.b = [dict(hx=float(p[1]), hy=float(p[0]) - rng.uniform(20, 70), ph=rng.uniform(0, 6.28),
                       col=self.COLOURS[rng.integers(len(self.COLOURS))], s=rng.uniform(3, 5) * (0.6 + 0.8 * float(depth[int(p[0]), int(p[1])])))
                  for p in pick]
        self.noise = np.random.default_rng(seed + 1).standard_normal((n, 4096)).cumsum(1) * 0.9

    def render(self, fr, t):
        if not self.ok:
            return fr
        for i, b in enumerate(self.b):
            k = int(t * 30) % 4096
            x = b["hx"] + 60 * math.sin(t * 0.5 + b["ph"]) + self.noise[i, k] * 2
            y = b["hy"] + 18 * math.sin(t * 1.3 + b["ph"] * 2) + 8 * math.sin(t * 3.1 + b["ph"])
            open_ = abs(math.sin(2 * math.pi * 7.0 * t + b["ph"]))       # wings open/close; aliasing makes it flicker naturally
            s = b["s"]
            xi, yi = int(x), int(y)
            R = int(s * 2) + 2
            if xi < R or yi < R or xi >= self.W - R or yi >= self.H - R:
                continue
            yy, xx = torch.meshgrid(torch.arange(-R, R + 1, device=self.dev).float(), torch.arange(-R, R + 1, device=self.dev).float(), indexing="ij")
            wings = torch.exp(-(((xx.abs() - s * 0.6 * open_ - 0.5) / (s * 0.55 * max(open_, 0.25))) ** 2 + (yy / (s * 0.7)) ** 2))
            col = torch.tensor(b["col"], device=self.dev)[:, None, None]
            patch = fr[:, yi - R:yi + R + 1, xi - R:xi + R + 1]
            fr[:, yi - R:yi + R + 1, xi - R:xi + R + 1] = patch + wings.clamp(0, 1)[None] * 0.9 * (col * patch.mean() * 1.6 - patch).clamp(-1, 1)
        return fr
