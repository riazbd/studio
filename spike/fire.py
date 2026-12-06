"""Fire on a painted picture, animated the way anime animates fire: a flipbook of drawings.

What did not work (ep008 trials, rejected by the owner): bending the painted flame (it reads as jelly), and
erasing the painted flame to draw a synthetic one each frame (no erasing finds every painted flame's whole shape:
the frozen outline showed behind the new flame, or the bricks behind it were erased too).

So the painter redraws the fire. The image model that painted the picture (FLUX.2 klein, in the engine's GPU
kernel) is shown the region around the flame and asked for the same picture with the flames in a different
moment, several times (different seeds). Each drawing is a whole painting of that region, in the picture's own
hand, so nothing of the old flame is left behind. A drawing is kept only if everything away from the flame came
back unchanged (a model that shifts the bricks or the brass would make them jitter); its colours are matched to
the original. The engine then shows the kept drawings in a shuffled loop, ~10 a second for an open fire and ~6
for a lantern's calm flame, the way fire is animated on "twos and threes" in hand-drawn film, and the light the
fire throws on the room rises and falls with each drawing's brightness.
Without the image model (a local test, or fewer than three good drawings) the painted flame stays as painted and
only its light wavers gently (FlameLight): never anything that could look broken."""
import cv2
import numpy as np
import torch
from PIL import Image

from world import periodic_noise, sample_wrap     # local-import

PROMPT_FIRE = ("The same hand-painted anime film still, unchanged in every detail, except the fire: its flames are caught "
               "at a different instant, licking upward in a new shape, flickering naturally. Same colours, same style, "
               "same composition, same lighting.")
PROMPT_LANTERN = ("The same hand-painted anime film still, unchanged in every detail, except the small flame inside the "
                  "lantern glass: it is caught at a different instant, slightly taller or shorter, leaning a little, "
                  "flickering naturally. The lantern, its glass, wires and brass are exactly the same.")


def _lum(a):
    return a.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


class FlameLight:
    """The safe fallback: the painted flame as painted; its glow (a few percent) and the light it throws (less)
    waver irregularly, as a real flame's light does."""

    def __init__(self, mask, dev, seed=0, calm=False):
        m = (mask > 0.5).astype(np.float32)
        T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
        self.core = T(cv2.GaussianBlur(m, (0, 0), 4)).clamp(0, 1)
        self.halo = T(cv2.GaussianBlur(cv2.dilate(m, np.ones((61, 61), np.uint8)), (0, 0), 30)).clamp(0, 1)
        self.noise = periodic_noise(256, 256, 3.0, 91 + seed, dev)
        self.dev, self.seed, self.calm = dev, 13.0 * seed, calm
        self.ok = bool(m.sum() > 20)

    def _w(self, t, speed, row):
        return float(sample_wrap(self.noise, torch.tensor([t * speed + self.seed], device=self.dev),
                                 torch.tensor([row + self.seed], device=self.dev))[0])

    def paint(self, frame, t, dt=1 / 30):
        w = max(-1.0, min(1.0, 0.55 * self._w(t, 3.0 if self.calm else 6.0, 11.0) + 0.3 * self._w(t, 9.0, 29.0)))
        g = (0.05 if self.calm else 0.07) * w * self.core + 0.025 * w * self.halo * (1 - self.core)
        return (frame * (1 + g)[None]).clamp(0, 1)


class Flipbook:
    """Kept drawings of a flame's region, shown in a shuffled loop; drawn into the picture itself (the camera's drift
    then carries them with everything else)."""

    def __init__(self, box, blend, drawings, original, dev, fps, seed=0, calm=False):
        self.X0, self.Y0, self.X1, self.Y1 = box
        T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
        self.blend = T(blend).clamp(0, 1)[None]
        self.draw = [T(d.astype(np.float32) / 255).permute(2, 0, 1) for d in drawings]
        inside = blend > 0.5
        lo = float(_lum(original)[inside].mean()) if inside.any() else 1.0
        self.gain = [float(_lum(d)[inside].mean()) / max(lo, 1e-3) if inside.any() else 1.0 for d in drawings]
        self.fps, self.calm, self.dev = fps, calm, dev
        rng = np.random.default_rng(seed)
        order = []
        while len(order) < 3000:                       # shuffled cycles, never the same drawing twice in a row
            c = [int(v) for v in rng.permutation(len(self.draw))]
            if order and c[0] == order[-1]:
                c = c[1:] + c[:1]
            order += c
        self.order = order
        self.region = inside.astype(np.float32)
        self.halo = None
        self.ok = len(self.draw) >= 3

    def paint(self, frame, t, dt=1 / 30):
        if self.halo is None:                          # the room's firelight round the region (full frame)
            H, W = frame.shape[1:]
            full = np.zeros((H, W), np.float32)
            full[self.Y0:self.Y1, self.X0:self.X1] = self.region
            hl = cv2.GaussianBlur(cv2.dilate(full, np.ones((81, 81), np.uint8)), (0, 0), 40)
            self.halo = torch.from_numpy(hl * (1 - full)).float().to(self.dev).clamp(0, 1)
        k = self.order[int(t * self.fps) % len(self.order)]
        frame = frame.clone()
        crop = frame[:, self.Y0:self.Y1, self.X0:self.X1]
        frame[:, self.Y0:self.Y1, self.X0:self.X1] = crop * (1 - self.blend) + self.draw[k] * self.blend
        g = max(-0.05, min(0.05, 0.6 * (self.gain[k] - 1)))
        return (frame * (1 + g * self.halo)[None]).clamp(0, 1)


def _edge_corr(a, b, mask):
    """Correlation of the edge strength of two RGB float images inside mask (1 = the same edges)."""
    def mag(x):
        # log brightness: a flame's new glow multiplies the light round it, which shifts log values smoothly and
        # leaves their edges where they were; a drawing that moved or reshaped things moves the edges
        g = np.log1p(cv2.GaussianBlur(cv2.cvtColor(np.clip(x, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1))
        return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    ma, mb = mag(a)[mask], mag(b)[mask]
    if ma.std() < 1e-3 or mb.std() < 1e-3:
        return 0.0
    return float(np.corrcoef(ma, mb)[0, 1])


def make_flipbook(master_u8, region, keep, edit, calm=False, n=8, seed=0, dev="cpu", log=print):
    """region: full-frame mask of the flame (and what may change round it); keep: pixels that must never change (a
    lantern's wires). edit(image PIL, prompt, seed) -> PIL, the image model. -> Flipbook or None."""
    H, W = region.shape
    ys, xs = np.nonzero(region > 0.5)
    if len(xs) < 30 or edit is None:
        return None
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    side = int(max(x1 - x0, y1 - y0) * 1.9 + 96)                       # context round the flame for the painter
    side = min(side, H, W)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    X0, Y0 = int(np.clip(cx - side // 2, 0, W - side)), int(np.clip(cy - side // 2, 0, H - side))
    X1, Y1 = X0 + side, Y0 + side
    crop = np.ascontiguousarray(master_u8[Y0:Y1, X0:X1])
    reg = (region[Y0:Y1, X0:X1] > 0.5).astype(np.uint8)
    kp = (keep[Y0:Y1, X0:X1] > 0.5).astype(np.float32) if keep is not None else np.zeros(reg.shape, np.float32)
    grow = 9 if calm else (int(max(9, 0.12 * max(x1 - x0, y1 - y0))) | 1)
    area = cv2.dilate(reg, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow)))
    blend = cv2.GaussianBlur(area.astype(np.float32), (0, 0), 2.0 if calm else 4.0) * (1 - cv2.GaussianBlur(kp, (0, 0), 0.8))
    # the ring right round the flame must not change (the flame stays in its lamp); farther out the painter may retouch
    # what it likes (a face, a wall): only the flame's own area reaches the film (ep012 lost 16 flames to such retouches)
    ring = (cv2.dilate(area, np.ones((41, 41), np.uint8)) == 0) & (cv2.dilate(area, np.ones((121, 121), np.uint8)) > 0)
    if ring.sum() < 500:
        return None
    s = 768 / side
    m = max(256, int(round(side * s / 16)) * 16)
    src = Image.fromarray(crop).resize((m, m), Image.LANCZOS)
    orig = crop.astype(np.float32)
    kept = []
    for k in range(n):
        try:
            out = edit(src, PROMPT_LANTERN if calm else PROMPT_FIRE, 1000 * seed + k + 1)
        except Exception as e:
            log("flame redraw failed:", repr(e)[:160])
            break
        d = np.asarray(out.convert("RGB").resize((side, side), Image.LANCZOS)).astype(np.float32)
        gain = (orig[ring].mean(0) + 1) / (d[ring].mean(0) + 1)           # colour drift, matched where nothing changed
        d = np.clip(d * gain, 0, 255)
        away = float(np.abs(d[ring] - orig[ring]).mean() / 255)
        near = float(np.abs(d[area > 0] - orig[area > 0]).mean() / 255)
        # in place = the same edges round the flame. The painter often retouches tones (or a face in the crop), which
        # the colour test calls a change though nothing moved; a drawing that slid or reshaped things loses the edges.
        same = _edge_corr(d, orig, ring)
        ok = (away < (0.035 if calm else 0.05) or same > 0.6) and near > 0.012
        log(f"   flame drawing {k + 1}: away {away:.3f} edges {same:.2f} near {near:.3f} {'kept' if ok else 'dropped'}")
        if ok:
            kept.append(d.astype(np.uint8))
    if len(kept) < 3:
        return None
    if not calm and area.sum() < 20000:
        # A small painted flame is found only in part by its colour (a pale flame behind glass: a sliver of it).
        # The drawings show where the flame is: wherever one differs strongly from the painting, near the flame, is
        # flame (the old shape or a new one). All of it is replaced, so no part of the painted flame stays frozen
        # beside the redrawn one. (A big fire's colour already finds all of it, and its firelit stone, as saturated as
        # the flame, would be redrawn too and shimmer: so only small flames.)
        zone = cv2.dilate(reg, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(61, 3 * grow) | 1,) * 2))
        moved = np.zeros(reg.shape, np.uint8)
        for d in kept:
            diff = cv2.GaussianBlur(np.abs(d.astype(np.float32) - orig).mean(-1) / 255, (0, 0), 2)
            moved |= (diff > 0.08).astype(np.uint8)
        moved = cv2.morphologyEx(moved, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        moved = cv2.morphologyEx(moved, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) * (zone > 0)
        area2 = np.maximum(area, cv2.dilate(moved.astype(np.uint8), np.ones((5, 5), np.uint8)))
        log(f"   flame area {int(area.sum())} px -> {int(area2.sum())} px (where the drawings move)")
        blend = cv2.GaussianBlur(area2.astype(np.float32), (0, 0), 4.0)
    if len(kept) < 4:                      # few drawings: the painting itself is one of them (with many it is left out,
        kept.insert(0, crop)               # its flame, painted in a paler hand, would flash among the redrawn ones)
    fb = Flipbook((X0, Y0, X1, Y1), blend, kept, crop, dev, fps=6 if calm else 10, seed=seed, calm=calm)
    return fb if fb.ok else None
