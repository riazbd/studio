"""Multiplane layers from RevealLayer's output, built at render time from the painting itself (the hybrid ruling of
phase 1): what we see is always the painter's own pixels.
  - a card is the painting times a RevealLayer matte that passed the fidelity gate (the reveal step keeps those only);
  - the plate is the painting, with the holes behind the cards filled by RevealLayer's backplate, colour-matched to
    the ring round each hole, so a card moving aside shows a believable background, never a black hole or a smear;
  - nearer things (standing lower in the frame) move more: factor 0.5 + 0.5 * (base_y / H)^2, the plate 0.5.
The reveal step saves, per scene: <name>_meta.json (the crop RevealLayer worked in, the painting's size, the kept layer
numbers), <name>_bp.png (backplate, crop space) and <name>_a<k>.png (each kept matte, crop space)."""
import json
import os

import cv2
import numpy as np

PLATE_FACTOR = 0.5
PUSH = 0.05          # push-in over a shot for a layer of factor 1.0 (the plate gets half)
DRIFT = 0.03         # sideways drift over a shot, as a share of the frame width, for factor 1.0
HOLE_DILATE = 9      # px at RevealLayer's resolution: the hole reaches past the matte's soft edge
RING = 31            # px at RevealLayer's resolution: the ring whose colours the fill matches


def crop_meta(W, H, res=768, k=16):
    """RevealLayer's consistent crop (resize_with_bbox_edge): the painting is resized to (cw, ch), then (tw, th) is cut
    at (ox, oy)."""
    s = res / max(W, H)
    cw, ch = int(round(W * s)), int(round(H * s))
    tw, th = max(k, cw // k * k), max(k, ch // k * k)
    return {"cw": cw, "ch": ch, "tw": tw, "th": th, "ox": (cw - tw) // 2, "oy": (ch - th) // 2}


def uncrop(a, m, out_w, out_h):
    """A crop-space array back onto the painting's frame at (out_w, out_h); outside the crop it is 0."""
    canvas = np.zeros((m["ch"], m["cw"]) + a.shape[2:], a.dtype)
    canvas[m["oy"]:m["oy"] + m["th"], m["ox"]:m["ox"] + m["tw"]] = a[:m["th"], :m["tw"]]
    return cv2.resize(canvas, (out_w, out_h), interpolation=cv2.INTER_LINEAR)


def _odd(x):
    x = max(1, int(round(x)))
    return x if x % 2 else x + 1


def fill_plate(I, B, hole, ring=RING):
    """I, B: HxWx3 uint8 (painting, backplate); hole: HxW 0/1. Each hole gets the backplate with its colours matched
    (per channel mean and spread) to the painting's ring round that hole, blended in with a soft edge."""
    If, Bf = I.astype(np.float32), B.astype(np.float32)
    out = If.copy()
    n, lab = cv2.connectedComponents(hole.astype(np.uint8))
    for c in range(1, n):
        h = (lab == c).astype(np.uint8)
        rg = (cv2.dilate(h, np.ones((ring, ring), np.uint8)) - h).astype(bool)
        if rg.sum() < 20:
            continue
        fb = Bf.copy()
        for ch in range(3):
            mi, si = If[..., ch][rg].mean(), If[..., ch][rg].std() + 1
            mb, sb = Bf[..., ch][rg].mean(), Bf[..., ch][rg].std() + 1
            fb[..., ch] = (Bf[..., ch] - mb) * np.clip(si / sb, 0.7, 1.4) + mi
        soft = cv2.GaussianBlur(h.astype(np.float32), (0, 0), 2)[..., None]
        soft[h.astype(bool)] = 1.0
        out = out * (1 - soft) + fb * soft
    return np.clip(out, 0, 255).astype(np.uint8)


def load(d, name, master):
    """-> {"plate": HxWx3 uint8, "hole": HxW float32 (soft), "cards": [{"k", "alpha", "factor", "base_y"}] far to
    near} at the master's size, or None when the scene has no kept layer (it renders as one plane)."""
    mp_ = os.path.join(d or "", f"{name}_meta.json")
    if not d or not os.path.exists(mp_):
        return None
    m = json.load(open(mp_))
    H, W = master.shape[:2]
    cards, holes = [], np.zeros((H, W), np.uint8)
    scale = W / m["cw"]
    for k in m.get("keep", []):
        p = os.path.join(d, f"{name}_a{k}.png")
        if not os.path.exists(p):
            continue
        a = uncrop(cv2.imread(p, cv2.IMREAD_GRAYSCALE), m, W, H).astype(np.float32) / 255
        rows = np.nonzero((a > 0.5).any(axis=1))[0]
        if not len(rows):
            continue
        base_y = float(rows[-1] + 1) / H
        cards.append({"k": k, "alpha": a, "base_y": base_y, "factor": PLATE_FACTOR + (1 - PLATE_FACTOR) * base_y ** 2})
        holes |= cv2.dilate((a > 20 / 255).astype(np.uint8), np.ones((_odd(HOLE_DILATE * scale),) * 2, np.uint8))
    if not cards:
        return None
    bp_path = os.path.join(d, f"{name}_bp.png")
    if os.path.exists(bp_path):
        bp = cv2.cvtColor(cv2.imread(bp_path), cv2.COLOR_BGR2RGB)
        inside = uncrop(np.full(bp.shape[:2], 255, np.uint8), m, W, H) > 127
        B = np.where(inside[..., None], uncrop(bp, m, W, H), master)
    else:
        B = cv2.inpaint(master, holes, 5, cv2.INPAINT_TELEA)
    plate = fill_plate(master, B, holes, ring=_odd(RING * scale))
    hole = np.clip(cv2.GaussianBlur(holes.astype(np.float32), (0, 0), 2) + holes, 0, 1)
    cards.sort(key=lambda c: c["factor"])
    return {"plate": plate, "hole": hole, "cards": cards}


def camera(factor, e, pan_dir, width):
    """A layer's (zoom, sideways shift in px) at eased progress e (0..1): the push-in grows with e, the drift runs
    from -half to +half through the shot; both scale with the layer's factor."""
    return 1.0 + PUSH * e * factor, pan_dir * (e - 0.5) * DRIFT * width * factor
