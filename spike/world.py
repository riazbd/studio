"""One physical world for a still image: a single wind field drives vegetation, rain, snow, leaves and clouds;
water surfaces obey the 2-D wave equation; colours come from the light model. Torch, so it runs on GPU (Kaggle)
and on CPU (local tests).

Units: screen pixels (1080p output space) and seconds. Nearness `depth` in [0,1] (1 = at the camera).
"""
import math

import numpy as np
import torch
import torch.nn.functional as F


def periodic_noise(h, w, scale, seed, dev):
    g = torch.Generator().manual_seed(seed)
    fy = torch.fft.fftfreq(h)[:, None]
    fx = torch.fft.rfftfreq(w)[None, :]
    f = torch.sqrt(fx ** 2 + fy ** 2)
    spec = torch.complex(torch.randn(f.shape, generator=g), torch.randn(f.shape, generator=g)) * torch.exp(-(f * scale) ** 2)
    n = torch.fft.irfft2(spec, s=(h, w)).float()
    n = (n - n.mean()) / (n.std() + 1e-6)
    return n.to(dev)


def sample_wrap(tex, x, y):
    """Bilinear sample of a periodic 2-D tensor tex[H,W] at float pixel coords x,y (any shape)."""
    H, W = tex.shape
    # append the first row/column so the seam between W-1 and W interpolates back to 0 (no hard line)
    tp = torch.cat([tex, tex[:1]], 0)
    tp = torch.cat([tp, tp[:, :1]], 1)
    gx = (x % W) / W * 2 - 1
    gy = (y % H) / H * 2 - 1
    return F.grid_sample(tp[None, None], torch.stack([gx, gy], -1).reshape(1, -1, 1, 2), mode="bilinear",
                         align_corners=True).reshape(x.shape)


class Wind:
    """Incompressible wind on a coarse grid: mean flow + travelling gust fronts + curl-noise eddies.
    speed: mean wind at ground level in px/s for near objects (0 calm .. ~400 gale)."""

    def __init__(self, direction, speed, gustiness, seed, dev, W=1920, H=1080, cell=20):
        self.dev, self.W, self.H, self.cell = dev, W, H, cell
        self.dir = torch.tensor([math.cos(direction), math.sin(direction)], device=dev)
        self.U, self.g = float(speed), float(gustiness)
        self.gw, self.gh = W // cell, H // cell
        self.psi = periodic_noise(128, 128, 10, seed, dev)            # stream function for eddies
        self.gust = periodic_noise(256, 64, 14, seed + 1, dev)         # gust fronts (long along the wind)
        ys, xs = torch.meshgrid(torch.arange(self.gh, device=dev).float(), torch.arange(self.gw, device=dev).float(), indexing="ij")
        self.gx, self.gy = xs * cell, ys * cell

    def field(self, t):
        """Wind velocity (vx, vy) on the coarse grid at time t."""
        # gusts travel downwind at the mean speed: sample the gust texture in a frame moving with the wind
        along = self.gx * self.dir[0] + self.gy * self.dir[1] - self.U * t
        across = -self.gx * self.dir[1] + self.gy * self.dir[0]
        gust = sample_wrap(self.gust, along / 25.0, across / 60.0)
        strength = self.U * (1.0 + self.g * gust).clamp(min=0.05)
        # eddies: curl of a stream function advected with the flow -> divergence-free swirls
        e = 1.0
        px, py = (self.gx - self.U * t * self.dir[0]) / 60.0, (self.gy - self.U * t * self.dir[1]) / 60.0
        dpsi_dy = (sample_wrap(self.psi, px, py + e) - sample_wrap(self.psi, px, py - e)) / (2 * e)
        dpsi_dx = (sample_wrap(self.psi, px + e, py) - sample_wrap(self.psi, px - e, py)) / (2 * e)
        eddy = 0.35 * self.U * self.g
        vx = strength * self.dir[0] + eddy * dpsi_dy
        vy = strength * self.dir[1] - eddy * dpsi_dx * 0.4             # vertical swirls are weaker near the ground
        return vx, vy

    def at(self, t, x, y):
        """Wind at arbitrary pixel positions (for particles)."""
        vx, vy = self.field(t)
        gx = (x / self.W) * 2 - 1
        gy = (y / self.H) * 2 - 1
        grid = torch.stack([gx, gy], -1).reshape(1, -1, 1, 2)
        sx = F.grid_sample(vx[None, None], grid, align_corners=False, padding_mode="border").reshape(x.shape)
        sy = F.grid_sample(vy[None, None], grid, align_corners=False, padding_mode="border").reshape(x.shape)
        return sx, sy


class Vegetation:
    """Each part (grass, foliage, a hem, hair ends) is a damped spring driven by wind drag:
        d'' = w0^2 (f - d) - 2 zeta w0 d'      with f = (u / U_ref) the normalised drag.
    Only the swing about the mean lean is shown (the painting already shows the lean), so nothing slides at the
    start. Screen amplitude per material is in pixels for a near object at the reference wind; it grows
    sub-linearly with wind (drag ~ u^2, but stems stiffen as they bend). Outdoors the air is never perfectly
    still: a light breeze floor keeps plants alive on 'calm' days. Simulated on the coarse wind grid, so the
    motion is smooth (no tearing)."""

    U_REF = 170.0
    #            f0 Hz  zeta  amp px  smoothing (cells)
    MATERIALS = {"grass": (1.6, 0.22, 12.0, 0), "leaves": (1.0, 0.30, 7.0, 4), "branches": (0.45, 0.40, 2.5, 6),
                 "cloth": (0.9, 0.30, 6.0, 2), "hair": (1.4, 0.35, 5.0, 1)}
    BREEZE = 45.0                                                       # px/s floor outdoors

    def __init__(self, masks, wind, dev, outdoor=True):
        self.wind, self.dev, self.outdoor = wind, dev, outdoor
        self.parts = []
        U = max(wind.U, self.BREEZE) if outdoor else wind.U
        self.level = (U / self.U_REF) ** 0.8                              # sub-linear growth with wind
        self.breeze = (self.BREEZE / max(wind.U, 1.0)) if outdoor and wind.U < self.BREEZE else 1.0
        self.mean = torch.stack([wind.dir[0], wind.dir[1] * 0.3]).view(2, 1, 1)
        for name, m in masks.items():
            if m is None or float(m.max()) < 0.05:
                continue
            f0, zeta, amp, sm = self.MATERIALS[name]
            self.parts.append(dict(name=name, mask=m, w0=2 * math.pi * f0, zeta=zeta, amp=amp, sm=sm,
                                   d=torch.zeros(2, wind.gh, wind.gw, device=dev), v=torch.zeros(2, wind.gh, wind.gw, device=dev)))

    def step(self, t, dt):
        vx, vy = self.wind.field(t)
        U = max(self.wind.U, 1.0)
        # normalised gust: deviation from the mean flow, scaled so a light breeze still makes a visible swing
        u = (torch.stack([vx, vy * 0.3]) / U - self.mean) * self.breeze
        for p in self.parts:
            w0, z = p["w0"], p["zeta"]
            for _ in range(2):                                         # semi-implicit Euler, 2 substeps
                h = dt / 2
                p["v"] = p["v"] + h * (w0 * w0 * (u - p["d"]) - 2 * z * w0 * p["v"])
                p["d"] = p["d"] + h * p["v"]

    def displacement(self, H, W, nearness, weights=None):
        """Full-res displacement (dx, dy) in px. Near things look bigger, so they move more on screen.
        weights[name] (optional) says where along each part the motion lives (tips, hems, hair ends)."""
        dx = torch.zeros(H, W, device=self.dev); dy = torch.zeros(H, W, device=self.dev)
        for p in self.parts:
            d = F.interpolate(p["d"][None], size=(H, W), mode="bicubic", align_corners=False)[0]
            if p["sm"]:                                               # canopies/branches move in clumps: low strain
                k = p["sm"] * 8 + 1
                d = F.avg_pool2d(F.pad(d[None], (k // 2,) * 4, mode="replicate"), k, stride=1)[0]
            wgt = p["mask"] if weights is None or p["name"] not in weights else weights[p["name"]]
            scale = (0.3 + 0.7 * nearness) * wgt * p["amp"] * self.level
            dx = dx + d[0] * scale
            dy = dy + d[1] * scale * 0.5
        return dx, dy


class Water:
    """Height field obeying the damped 2-D wave equation  h_tt = c^2 lap(h) - gamma h_t, on a mid-res grid.
    Raindrops are impulses; wind adds small travelling ripples. Normals refract the reflection and catch the light."""

    def __init__(self, mask, wind, dev, res=4, c=55.0, gamma=1.2, depth=None):
        self.dev, self.res, self.c, self.gamma = dev, res, c, gamma
        if depth is not None and float((mask > 0.5).sum()) > 100:
            # a water surface lies at the water's own distance; anything nearer (posts, boats, people) is not water
            wd = torch.quantile(depth[mask > 0.5][::17], 0.8)
            mask = mask * ((wd + 0.06 - depth) / 0.04).clamp(0, 1)
        self.mask = mask
        H, W = mask.shape
        self.h, self.w = H // res, W // res
        self.m = (F.interpolate(mask[None, None], size=(self.h, self.w), mode="area")[0, 0] > 0.3).float()
        self.z = torch.zeros(self.h, self.w, device=dev)
        self.zp = torch.zeros_like(self.z)
        self.wind = wind
        k = torch.tensor([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=torch.float32, device=dev)[None, None]
        self.lap_k = k

    def drop(self, x, y, strength=1.0):
        """A raindrop hitting at output-pixel (x, y)."""
        gx, gy = int(x / self.res), int(y / self.res)
        if 1 <= gx < self.w - 1 and 1 <= gy < self.h - 1 and self.m[gy, gx] > 0:
            self.z[gy - 1:gy + 2, gx - 1:gx + 2] -= strength * torch.tensor([[.3, .6, .3], [.6, 1, .6], [.3, .6, .3]], device=self.dev)

    def step(self, t, dt):
        cell = self.res
        for _ in range(3):
            h = dt / 3
            lap = F.conv2d(self.z[None, None], self.lap_k, padding=1)[0, 0] / (cell * cell)
            acc = self.c * self.c * lap
            zn = (2 - self.gamma * h) * self.z - (1 - self.gamma * h) * self.zp + h * h * acc
            self.zp, self.z = self.z * self.m, zn * self.m

    def normals(self, H, W, t):
        """Surface slope (sx, sy) at full res: wave-equation ripples + wind-driven small waves."""
        zz = F.interpolate(self.z[None, None], size=(H, W), mode="bicubic", align_corners=False)[0, 0]
        sx = (torch.roll(zz, -1, 1) - torch.roll(zz, 1, 1)) * 0.5
        sy = (torch.roll(zz, -1, 0) - torch.roll(zz, 1, 0)) * 0.5
        # wind ripples: a random (not periodic) field of short waves carried downwind; amplitude grows with
        # wind speed and with fetch (a small puddle barely ripples, open water does)
        if not hasattr(self, "rip"):
            self.rip = periodic_noise(256, 256, 3, 31, self.dev)
            area = float(self.m.sum()) * self.res * self.res
            self.fetch = min(1.0, area / (H * W * 0.15))
        ys, xs = torch.meshgrid(torch.arange(H, device=self.dev).float(), torch.arange(W, device=self.dev).float(), indexing="ij")
        # reflection shift in px: open water is never glass-still (a faint undulation even on calm nights);
        # wind adds waves whose energy grows faster than wind speed and with fetch. (/6: caller scales by 6)
        R = (0.6 + 4.0 * min(self.wind.U / 250.0, 1.0) ** 1.5 * (0.25 + 0.75 * self.fetch)) * (0.4 + 0.6 * self.fetch) / 6.0
        drift = self.wind.dir[0] * max(self.wind.U, 20.0) * 0.15 * t
        u = (xs - drift) / 6.0
        v = ys / 2.0 + t * 0.35                                   # foreshortened, slowly evolving
        sx = sx + R * (sample_wrap(self.rip, u + 0.5, v) - sample_wrap(self.rip, u - 0.5, v)) / 0.4
        sy = sy + R * 0.6 * (sample_wrap(self.rip, u, v + 0.5) - sample_wrap(self.rip, u, v - 0.5)) / 0.4
        return sx * self.mask, sy * self.mask
