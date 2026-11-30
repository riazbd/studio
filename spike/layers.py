"""Multiplane layers: a painted picture split into depth-ordered cards over a filled backplate, the way a 2D studio
shoots stacked cels under a multiplane camera.

Each card is moved as a whole (shifted and scaled, never bent), so nothing solid can warp. Where a nearer card stood,
every card behind it is painted in (the painter fills what the picture never showed), so moving a card reveals
painted background, never a hole. At zero camera motion the cards put back together give the picture itself.

Regions, back to front: open sky; the rest of the scene in up to `max_bands` depth bands; each figure (a person or an
animal the segmenter found) as its own card at its own depth. The farthest region is the backplate (opaque)."""
import subprocess
import time
from dataclasses import dataclass

import cv2
import numpy as np

MARGIN = 24              # px: the furthest a card may shift; cards reach this far under the nearer cards in front
FIGURE_MIN = 0.005       # a figure smaller than this share of the frame stays in its band
BAND_MIN = 0.03          # a depth band smaller than this share of the frame merges into its neighbour
FEATHER = 2              # px of soft edge round every card


@dataclass
class Layer:
    rgba: np.ndarray     # H x W x 4 uint8, full frame
    depth: float         # 0 far .. 1 near
    name: str


def _regions(depth, figures, sky, max_bands):
    """[(name, mask bool, depth)] back to front, disjoint, covering the frame."""
    H, W = depth.shape
    sky_m = sky > 0.5
    fig = (figures > 0.5) & ~sky_m
    out = []
    n, lab, st, _ = cv2.connectedComponentsWithStats(fig.astype(np.uint8))
    figs = []
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= FIGURE_MIN * H * W:
            m = lab == i
            figs.append(("figure", m, float(np.median(depth[m]))))
    taken = sky_m.copy()
    for _, m, _ in figs:
        taken |= m
    rest = ~taken
    if rest.any():
        d = depth[rest]
        edges = np.quantile(d, np.linspace(0, 1, max_bands + 1)[1:-1]) if max_bands > 1 else []
        idx = np.digitize(depth, edges)
        bands = [(f"band{b}", rest & (idx == b)) for b in range(max_bands)]
        bands = [(nm, m) for nm, m in bands if m.any()]
        merged = []
        for nm, m in bands:                      # a sliver of a band joins the band behind it (or the next one)
            if merged and m.sum() < BAND_MIN * H * W:
                merged[-1] = (merged[-1][0], merged[-1][1] | m)
            else:
                merged.append((nm, m))
        if len(merged) > 1 and merged[0][1].sum() < BAND_MIN * H * W:
            merged[1] = (merged[1][0], merged[1][1] | merged[0][1])
            merged = merged[1:]
        for nm, m in merged:
            out.append((nm, m, float(np.median(depth[m]))))
    if sky_m.any():
        out.append(("sky", sky_m, -1.0))
    out += figs
    out.sort(key=lambda r: r[2])
    return out


def split_layers(master_u8, depth, figures, sky, fill, max_bands=3):
    """-> (backplate H x W x 3 uint8, [Layer] back to front). fill(img_u8, hole_u8) -> img_u8 paints a hole."""
    regs = _regions(depth, figures, sky, max_bands)
    if len(regs) <= 1:
        return master_u8.copy(), []
    reach = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * MARGIN + 1,) * 2)
    grow = np.ones((5, 5), np.uint8)
    back, layers = None, []
    for k, (name, m, d) in enumerate(regs):
        nearer = np.zeros(m.shape, bool)
        for _, m2, _ in regs[k + 1:]:
            nearer |= m2
        img = master_u8
        if nearer.any():
            img = fill(master_u8, cv2.dilate(nearer.astype(np.uint8), grow) * 255)
        if k == 0:
            back = img.copy()
            continue
        # the card reaches MARGIN px under the cards in front of it, so a shift never opens a gap at its edge
        a = m | (nearer & (cv2.dilate(m.astype(np.uint8), reach) > 0))
        a = cv2.dilate(a.astype(np.uint8), np.ones((2 * FEATHER + 1,) * 2, np.uint8)).astype(np.float32)
        a = np.maximum(cv2.GaussianBlur(a, (0, 0), FEATHER * 0.6), m.astype(np.float32))
        layers.append(Layer(np.dstack([img, (np.clip(a, 0, 1) * 255).astype(np.uint8)]), d, name))
    return back, layers


def _warp(img, dx, dy, s, interp):
    H, W = img.shape[:2]
    M = np.float32([[s, 0, (1 - s) * W / 2 + dx], [0, s, (1 - s) * H / 2 + dy]])
    return cv2.warpAffine(img, M, (W, H), flags=interp, borderMode=cv2.BORDER_REPLICATE)


def compose(back, layers, offsets, scales=None, back_offset=(0.0, 0.0), back_scale=1.0):
    """Cards over the backplate, each shifted by its (dx, dy) (clamped to +-MARGIN) and scaled about the centre."""
    clamp = lambda v: float(np.clip(v, -MARGIN, MARGIN))
    out = _warp(back, clamp(back_offset[0]), clamp(back_offset[1]), back_scale, cv2.INTER_CUBIC).astype(np.float32)
    for i, l in enumerate(layers):
        dx, dy = offsets[i] if i < len(offsets) else (0.0, 0.0)
        s = scales[i] if scales else 1.0
        w = _warp(l.rgba, clamp(dx), clamp(dy), s, cv2.INTER_CUBIC).astype(np.float32)
        a = np.clip(w[..., 3:4] / 255, 0, 1)
        out = out * (1 - a) + w[..., :3] * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def recompose_error(master_u8, back, layers):
    """(mean abs, max of the 15 px-blurred abs), both /255, of the cards put back together at zero motion."""
    out = compose(back, layers, [(0.0, 0.0)] * len(layers))
    diff = np.abs(out.astype(np.float32) - master_u8.astype(np.float32)).mean(-1) / 255
    return float(diff.mean()), float(cv2.GaussianBlur(diff, (0, 0), 15).max())


def layers_trial(name, cfg, analyse, dev, OUT, ffmpeg, fill, fps=30, secs=6.0, near_px=12.0):
    """Kaggle trial: split one scene, save the cards and the backplate, and a 6 s push-in where the nearest card
    moves `near_px`, every card by its depth (parallax)."""
    from PIL import Image
    t0 = time.time()
    master2880, _, A, info, _ = analyse(cfg["image_path"], ())
    H, W = 1080, 1920
    master = cv2.resize(np.asarray(master2880), (W, H), interpolation=cv2.INTER_AREA)
    r = lambda k: cv2.resize(A[k], (W, H), interpolation=cv2.INTER_AREA) if k in A else np.zeros((H, W), np.float32)
    back, layers = split_layers(master, r("depth"), r("figures"), r("sky"), fill)
    err = recompose_error(master, back, layers)
    Image.fromarray(back).save(f"{OUT}/{name}_back.png")
    for k, l in enumerate(layers):
        Image.fromarray(l.rgba).save(f"{OUT}/{name}_layer_{k}_{l.name}.png")
    focus = min([l.depth for l in layers] or [0.5])
    span = max(1e-3, max([l.depth for l in layers] or [1.0]) - focus)
    proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p",
                             f"{OUT}/{name}_parallax.mp4"], stdin=subprocess.PIPE)
    n = int(secs * fps)
    for i in range(n):
        e = 0.5 - 0.5 * np.cos(np.pi * i / max(n - 1, 1))
        par = [(l.depth - focus) / span for l in layers]
        offs = [(-near_px * p * e * 0.6, -near_px * p * e * 0.25) for p in par]
        scales = [1.0 + 0.012 * e + 0.01 * p * e for p in par]
        proc.stdin.write(compose(back, layers, offs, scales, back_scale=1.0 + 0.012 * e).tobytes())
    proc.stdin.close(); proc.wait()
    print(f"[{name}] layers: n={len(layers)} {[l.name for l in layers]} err=({err[0]:.4f}, {err[1]:.4f}) "
          f"secs={time.time() - t0:.0f}", flush=True)
