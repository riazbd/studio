"""Fire that looks like fire, on a painted picture.

Bending the painted flame (what the engine did first) reads as jelly, not fire: a real flame is not a fixed shape
that wobbles, it is a stream of hot gas whose tongues are born at the fuel, rise, split, thin out and vanish, several
times a second. So the painted flame is taken out (inpainted) and a new one is drawn into the picture on every frame:
  - shape: the painted flame's own silhouette, swollen a little and allowed to reach higher (an envelope);
  - motion: two layers of turbulence (domain-warped noise) carried upward at the buoyant speed of the gas
    (~1.5 flame heights a second), so tongues rise, detach and die at the top, while the base stays fed;
  - colour: the painting's own flame colours, ordered by heat (deep red at the cool edge, white-yellow in the core);
  - light: a bloom around it, sparks that drift up and fade, and the room's firelight rising and falling with the
    flame's size (a few percent; the room never pulses).
A lantern's flame sits in glass behind wires: it is drawn as a small, calm teardrop that sways and breathes over the
painting (nothing of the lantern is touched), and the glass glow and the light it throws follow it.
Everything is drawn in picture coordinates, so the camera's drift carries the fire with the hearth."""
import math

import cv2
import numpy as np
import torch

from engine_fx import gblur                       # local-import
from world import periodic_noise, sample_wrap     # local-import


def _smooth(e0, e1, x):
    t = ((x - e0) / (e1 - e0)).clamp(0, 1)
    return t * t * (3 - 2 * t)


def _fbm(tex, x, y, octaves=3):
    s, a, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + sample_wrap(tex, x * (2 ** o) + 17.3 * o, y * (2 ** o) - 9.1 * o) * a
        tot += a
        a *= 0.5
    return s / tot


def _palette(master_u8, mask, hot_white=(1.0, 0.96, 0.82), cool=(0.55, 0.12, 0.02)):
    """Five colours from the painted flame, coolest to hottest; the ends pulled toward real flame colours."""
    px = master_u8[mask > 0.5].astype(np.float32) / 255
    if len(px) < 10:
        px = np.array([[0.6, 0.2, 0.05], [0.9, 0.45, 0.1], [1.0, 0.75, 0.3], [1.0, 0.9, 0.6]], np.float32)
    lum = px @ np.array([0.299, 0.587, 0.114], np.float32)
    order = np.argsort(lum)
    cols = np.stack([px[order[min(len(order) - 1, int(q * len(order)))]] for q in (0.05, 0.3, 0.6, 0.85, 0.99)])
    cols[0] = cols[0] * 0.6 + np.array(cool, np.float32) * 0.4
    cols[-1] = np.clip(cols[-1] * 0.5 + np.array(hot_white, np.float32) * 0.5, 0, 1)
    return torch.tensor(cols, dtype=torch.float32)


def _ramp(pal, h):
    """h [H,W] in 0..1 -> colours [3,H,W] along the palette."""
    k = h.clamp(0, 0.9999) * (len(pal) - 1)
    i = k.floor().long()
    f = (k - i)[None]
    return pal[i].permute(2, 0, 1) * (1 - f) + pal[i + 1].permute(2, 0, 1) * f


def _screen(a, b):
    return 1 - (1 - a) * (1 - b)


class OpenFire:
    """A hearth, a campfire, a torch: the painted flames (core: a mask of them, full frame) redrawn alive."""

    def __init__(self, master_u8, core, light, dev, seed=0, calm=False):
        """calm: a lantern's or a candle's flame (slow, gentle licking, no sparks), drawn behind the wires and
        bars in front of it, which are left exactly as painted."""
        H, W = core.shape
        self.dev, self.ok, self.calm = dev, False, calm
        ys, xs = np.nonzero(core > 0.5)
        if len(xs) < 60:
            return
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        fw, fh = float(x1 - x0 + 1), float(y1 - y0 + 1)
        self.X0, self.X1 = int(max(0, x0 - 0.35 * fw - 12)), int(min(W, x1 + 0.35 * fw + 12))
        self.Y0, self.Y1 = int(max(0, y0 - 0.6 * fh - 12)), int(min(H, y1 + 0.12 * fh + 6))
        c = core[self.Y0:self.Y1, self.X0:self.X1].astype(np.float32)
        h, w = c.shape
        # where flames may burn: the painted flame, swollen, and allowed to rise above its painted tips
        e = cv2.dilate(c, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.12 * fw) | 1, int(0.08 * fh) | 1)))
        up = e.copy()
        reach = max(3, int(0.25 * fh))
        for k in range(2, reach, 2):
            up[:-k] = np.maximum(up[:-k], e[k:] * (1 - k / reach))
        up[:, :3] = up[:, -3:] = 0
        up[:3] = 0
        E = cv2.GaussianBlur(up, (0, 0), 0.05 * fw + 1.5)
        # the wall behind: the painted flame is taken out so the new one is not drawn over a frozen copy
        crop = np.ascontiguousarray(master_u8[self.Y0:self.Y1, self.X0:self.X1])
        lum = crop.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32) / 255
        if calm:
            # wires, bars and the frame in front of the flame: clearly darker than the glowing glass around them
            ring = cv2.dilate((c > 0.3).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
            glass = float(np.median(lum[ring])) if ring.any() else 0.7
            keep = cv2.dilate((lum < glass - 0.15).astype(np.uint8), np.ones((3, 3), np.uint8))
            hole = cv2.dilate((c > 0.3).astype(np.uint8), np.ones((5, 5), np.uint8)) * (1 - keep)
        else:
            keep = np.zeros_like(c, np.uint8)
            hole = cv2.dilate((c > 0.3).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        bg = cv2.inpaint(crop, hole, 7, cv2.INPAINT_TELEA).astype(np.float32) / 255
        T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
        self.E = T(E).clamp(0, 1)
        self.hole = T(cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1.0 if calm else 2.0)).clamp(0, 1)
        self.keep = T(cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 0.7)).clamp(0, 1)
        self.bg = T(bg).permute(2, 0, 1)
        yy, xx = torch.meshgrid(torch.arange(h, device=dev).float(), torch.arange(w, device=dev).float(), indexing="ij")
        self.xx, self.yy = xx, yy
        base = float(y1 - self.Y0)
        self.v = (base - yy) / fh                                   # 0 at the fuel, 1 at the painted tips
        self.fw, self.fh = fw, fh
        self.rise = (0.7 if calm else 1.5) * fh                    # px/s: the hot gas's climb (a wick's flame is lazy)
        # flames are tall and thin: the turbulence is stretched upward (narrow across, long along the rise)
        self.lx, self.ly = max(4.0, 0.11 * fw), max(8.0, 0.3 * fh)
        self.pal = _palette(master_u8, core).to(dev)
        self.n1 = periodic_noise(256, 256, 2.5, 81 + seed, dev)
        self.n2 = periodic_noise(256, 256, 4.0, 82 + seed, dev)
        # the room's firelight (outside the flame) follows the flame's size
        lt = light.clone()
        lt[self.Y0:self.Y1, self.X0:self.X1] = lt[self.Y0:self.Y1, self.X0:self.X1] * (1 - self.hole)
        self.room = lt.clamp(0, 1)
        self.rng = np.random.default_rng(97 + seed)
        self.sparks = []                                            # [x, y, vx, vy, age, life]
        self.spark_rate = max(0.0, min(6.0, fw / 45.0)) if fw > 50 and not calm else 0.0
        self.base_px, self.cx = base, float((x0 + x1) / 2 - self.X0)
        self.ref = None
        self.level = 1.0
        self.ok = True

    def _field(self, t):
        X = self.xx / self.lx
        Y = (self.yy + t * self.rise) / self.ly
        warp = _fbm(self.n2, X * 0.5 + 3.1, Y * 0.5 - t * 0.6, 2)
        n = _fbm(self.n1, X + 0.7 * warp, Y + 0.35 * warp, 3)
        vv = self.v.clamp(0, 1.6)
        # solid where the fuel feeds it, torn into tongues higher up, and narrower toward the top
        # (the turbulence lives only inside the envelope: no flame can appear over the mantel or out of thin air)
        amp = (0.12 + 0.25 * vv) if self.calm else (0.3 + 0.5 * vv)
        return self.E * ((1 - 0.35 * vv) * (1.3 - 0.95 * vv) + n * amp)

    def paint(self, frame, t, dt=1 / 30):
        Fv = self._field(t)
        a = _smooth(0.43, 0.50, Fv)                                  # a crisp edge, like the painting's own fire
        # three bands like painted fire: white-yellow heart low down, orange body, red-orange tips
        heat = ((Fv - 0.43) / 0.55 - 0.35 * self.v.clamp(0, 1.5)).clamp(0, 1)
        band = _smooth(0.18, 0.26, heat) * 0.5 + _smooth(0.55, 0.63, heat) * 0.5
        col = _ramp(self.pal, 0.15 + 0.85 * (0.7 * band + 0.3 * heat))
        crop = frame[:, self.Y0:self.Y1, self.X0:self.X1]
        under = crop * (1 - self.hole) + self.bg * self.hole
        a = a * (1 - self.keep)                                      # behind the wires
        out = under * (1 - a) + col * a
        out = _screen(out, gblur(col * a, max(2.0, 0.08 * self.fw)) * (0.25 if self.calm else 0.35))
        out = self._sparks(out, t, dt)
        frame = frame.clone()
        frame[:, self.Y0:self.Y1, self.X0:self.X1] = out.clamp(0, 1)
        m = float(a.mean())
        self.ref = self.ref or max(m, 1e-4)
        self.level = m / self.ref
        # firelight on the room rises and falls with the flame (a few percent at most)
        g = max(-0.07, min(0.07, (0.8 if self.calm else 0.5) * (self.level - 1)))
        return (frame * (1 + g * self.room)[None]).clamp(0, 1)

    def _sparks(self, out, t, dt):
        if not self.spark_rate:
            return out
        for _ in range(self.rng.poisson(self.spark_rate * dt)):
            x = self.cx + self.rng.normal(0, 0.2 * self.fw)
            y = self.base_px - self.rng.uniform(0.3, 0.8) * self.fh
            self.sparks.append([x, y, self.rng.normal(0, 0.1 * self.fw), -self.rng.uniform(0.8, 1.6) * self.fh, 0.0,
                                self.rng.uniform(0.5, 1.3), self.rng.uniform(0, 6.28)])
        alive = []
        h, w = out.shape[1:]
        hot = self.pal[-1].to(out.device)[:, None, None]
        for s in self.sparks:
            s[4] += dt
            if s[4] > s[5]:
                continue
            s[0] += (s[2] + 0.25 * self.fw * math.sin(s[4] * 7 + s[6])) * dt
            s[1] += s[3] * dt
            s[3] *= 0.985
            xi, yi = int(round(s[0])), int(round(s[1]))
            if 1 <= xi < w - 1 and 1 <= yi < h - 1:
                b = (1 - s[4] / s[5]) * 0.9
                out[:, yi - 1:yi + 2, xi - 1:xi + 2] = _screen(out[:, yi - 1:yi + 2, xi - 1:xi + 2], hot * b * 0.35)
                out[:, yi, xi] = _screen(out[:, yi, xi], hot[:, 0, 0] * b)
                alive.append(s)
        self.sparks = alive
        return out


def lantern_fire(master_u8, glow, dev, seed=0):
    """A lantern's or a candle's flame: the brightest heart of its glowing glass, redrawn as a calm living flame; the
    glass's glow (and the light around it) rises and falls with the flame. None if no flame can be found."""
    f = master_u8.astype(np.float32) / 255
    lum = f @ np.array([0.299, 0.587, 0.114], np.float32)
    g = glow > 0.5
    if g.sum() < 30:
        return None
    hot = g & (lum > max(0.8, float(np.percentile(lum[g], 80))))
    hot = cv2.morphologyEx(hot.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(hot)
    if n < 2:
        return None
    core = (lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.float32)
    if core.sum() < 25:
        return None
    halo = cv2.GaussianBlur(cv2.dilate(g.astype(np.float32), np.ones((41, 41), np.uint8)), (0, 0), 20)
    T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
    fl = OpenFire(master_u8, core, T(np.clip(halo + g * 0.5, 0, 1)), dev, seed=seed, calm=True)
    return fl if fl.ok else None
