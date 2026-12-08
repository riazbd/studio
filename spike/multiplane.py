"""Multiplane layers from RevealLayer's output, built at render time from the painting itself (the hybrid ruling of
phase 1): what we see is always the painter's own pixels.
  - a card is the painting times a RevealLayer matte that passed the fidelity gate (the reveal step keeps those only);
  - the plate is the painting, with the holes behind the cards filled by RevealLayer's backplate, colour-matched to
    the ring round each hole, so a card moving aside shows a believable background, never a black hole or a smear;
  - nearer things (standing lower in the frame) move more: factor 0.5 + 0.5 * (base_y / H)^2, the plate 0.5, but a
    card never slides more than MAX_GAP against the plate anywhere on its outline.
The reveal step saves, per scene: <name>_meta.json (the crop RevealLayer worked in, the painting's size, the kept layer
numbers), <name>_bp.png (backplate, crop space) and <name>_a<k>.png (each kept matte, crop space)."""
import json
import os

import cv2
import numpy as np

PLATE_FACTOR = 0.5
PUSH = 0.05          # push-in over a shot for a layer of factor 1.0 (the plate gets half)
DRIFT = 0.03         # sideways drift over a shot, as a share of the frame width, for factor 1.0
HOLE_DILATE = 3      # px at RevealLayer's resolution: the hole reaches just past the (refined) matte's edge; beyond it
                     # the painter's own background stays (a wider hole showed the fill's smudges by a girl's feet)
MAX_GAP = 10         # px on a 1920-wide frame: the most a card ever slides against the plate, so only a strip the
                     # fill can be trusted with is ever uncovered (20 px showed the fill's breaks, ep008 test 15)
RING = 31            # px at RevealLayer's resolution: the ring whose colours the fill matches
GUARD = 12           # px on a 1920-wide frame: how far round a card the wind may not push pixels
CORE = 3             # px at RevealLayer's resolution: only this strip along a card's outline may be see-through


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
    """I, B: HxWx3 uint8 (painting, backplate); hole: HxW 0/1. The hole gets the backplate's own detail, shifted in
    tone by the painting-minus-backplate difference carried in smoothly from the hole's edge (a seamless, Poisson-like
    blend): where the hole meets the painting the two agree, so no paler patch or seam shows as a card moves aside.
    ring is kept for the callers; the difference is read right at the edge."""
    If, Bf = I.astype(np.float32), B.astype(np.float32)
    h = (hole > 0).astype(np.uint8)
    if not h.any():
        return I.copy()
    H, W = h.shape
    f = max(1, int(round(max(H, W) / 480)))                    # the tone difference is smooth: worked out small
    sw, sh = max(8, W // f), max(8, H // f)
    D = If - Bf
    hs = cv2.resize(h.astype(np.float32), (sw, sh), interpolation=cv2.INTER_AREA) > 0
    hs = cv2.dilate(hs.astype(np.uint8), np.ones((3, 3), np.uint8))
    Ds = cv2.resize(D, (sw, sh), interpolation=cv2.INTER_AREA)
    fill = np.zeros_like(Ds)
    for c in range(3):
        fill[..., c] = cv2.inpaint(np.ascontiguousarray(Ds[..., c]), hs, 7, cv2.INPAINT_TELEA)
    sm = cv2.GaussianBlur(fill, (0, 0), 2)
    fill = np.where(hs[..., None] > 0, sm, fill)
    Du = cv2.resize(fill, (W, H), interpolation=cv2.INTER_LINEAR)
    fb = Bf + Du
    soft = cv2.GaussianBlur(h.astype(np.float32), (0, 0), 1.5)[..., None]
    soft[h.astype(bool)] = 1.0
    return np.clip(If * (1 - soft) + fb * soft, 0, 255).astype(np.uint8)


def refine(alpha, master, band=4, r=12):
    """A matte made at RevealLayer's 768 px, upscaled, is soft and a few px off the painted outline: its edge would carry
    a rim of whatever lies behind (a pale wall round a dark coat). In the uncertain strip along the edge each pixel is
    given to the thing or to what is behind it by its colour: nearer the thing's own colours close by, or the
    background's. Where the two are alike in colour the matte is left as it was."""
    M = master.astype(np.float32)
    a = alpha.astype(np.float32)
    fg, bg = (a > 0.9).astype(np.float32), (a < 0.1).astype(np.float32)
    k = (2 * r + 1, 2 * r + 1)
    nf, nb = cv2.boxFilter(fg, -1, k, normalize=False), cv2.boxFilter(bg, -1, k, normalize=False)
    Fm = cv2.boxFilter(M * fg[..., None], -1, k, normalize=False) / np.maximum(nf, 1)[..., None]
    Bm = cv2.boxFilter(M * bg[..., None], -1, k, normalize=False) / np.maximum(nb, 1)[..., None]
    unsure = cv2.dilate(((fg == 0) & (bg == 0)).astype(np.uint8), np.ones((2 * band + 1,) * 2, np.uint8)) > 0
    df, db = np.linalg.norm(M - Fm, axis=-1), np.linalg.norm(M - Bm, axis=-1)
    q = np.clip((db / (df + db + 1e-3) - 0.5) * 3 + 0.5, 0, 1)
    ok = unsure & (nf > 0) & (nb > 0) & (np.linalg.norm(Fm - Bm, axis=-1) > 30)
    out = np.where(ok, q, a)
    return cv2.GaussianBlur(out, (0, 0), 0.7)


def solidify(a, inset):
    """A card is opaque inside its outline. RevealLayer's matte can be grey in patches inside a figure (ep014 013: a
    third of George's matte was), and there the filled plate, painted from another picture, showed through him as
    smears. Everything the matte touches, holes in it filled, is made solid but for an inset px strip along the
    outline, where the refined edge stays as it was."""
    m = np.pad((a > 0.1).astype(np.uint8), 1)
    outside = m.copy()
    cv2.floodFill(outside, None, (0, 0), 2)
    filled = (outside != 2).astype(np.uint8)[1:-1, 1:-1]
    k = _odd(2 * inset + 1)
    core = cv2.erode(filled, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    return np.maximum(a, core.astype(np.float32))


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
        soft, a = a, solidify(refine(a, master), CORE * scale)
        rows = np.nonzero((a > 0.5).any(axis=1))[0]
        if not len(rows):
            continue
        base_y = float(rows[-1] + 1) / H
        ys, xs = np.nonzero(a > 0.5)
        reach = float(np.sqrt((xs - W / 2) ** 2 + (ys - H / 2) ** 2).max())     # the outline's farthest point
        cap = MAX_GAP * W / 1920 / (0.5 * DRIFT * W + PUSH * reach)
        factor = PLATE_FACTOR + min((1 - PLATE_FACTOR) * base_y ** 2, cap)
        cards.append({"k": k, "alpha": a, "base_y": base_y, "factor": factor})
        holes |= cv2.dilate((np.maximum(a, soft) > 20 / 255).astype(np.uint8), np.ones((_odd(HOLE_DILATE * scale),) * 2, np.uint8))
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


def guard(L):
    """HxW float 0..1: where no effect may displace a pixel. A card is a thing the reveal step cut out (a person, a
    cart), never grass or leaves, but the segmenter can take a man's trousers for grass (ep014 013: the grass's sway
    smeared George); the guard covers every card and GUARD px round it (displacement next to a card would drag its
    edge), feathered."""
    a = np.zeros_like(L["cards"][0]["alpha"])
    for c in L["cards"]:
        a = np.maximum(a, (c["alpha"] > 0.05).astype(np.float32))
    W = a.shape[1]
    r = max(1, int(round(GUARD * W / 1920)))
    g = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2))
    g = cv2.GaussianBlur(g, (0, 0), r / 4)
    return np.where(a > 0, 1.0, np.where(g > 0.02, g, 0.0)).astype(np.float32)


def camera(factor, e, pan_dir, width):
    """A layer's (zoom, sideways shift in px) at eased progress e (0..1): the push-in grows with e, the drift runs
    from -half to +half through the shot; both scale with the layer's factor."""
    return 1.0 + PUSH * e * factor, pan_dir * (e - 0.5) * DRIFT * width * factor
