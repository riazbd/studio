"""Offline checks for the multiplane layers the engine builds from RevealLayer's output: crop space maps back onto the
painting exactly, the holes behind cut-out things are filled with backplate colour-matched to their surroundings, the
painting itself is never changed outside the holes, and nearer things (lower in the frame) move more.

Run: python tests/test_multiplane.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spike"))
import multiplane as mp  # noqa: E402

# 1. RevealLayer's crop for a 1344x768 painting at 768 px, and back
meta = mp.crop_meta(1344, 768, 768)
assert (meta["cw"], meta["ch"], meta["tw"], meta["th"], meta["ox"], meta["oy"]) == (768, 439, 768, 432, 0, 3), meta
crop = np.zeros((432, 768), np.uint8)
crop[100:200, 300:400] = 255
back = mp.uncrop(crop, meta, 1344, 768)
ys, xs = np.nonzero(back > 127)
assert abs(ys.min() - 103 * 768 / 439) < 3 and abs(ys.max() - 202 * 768 / 439) < 3, (ys.min(), ys.max())
assert abs(xs.min() - 300 * 1344 / 768) < 3 and abs(xs.max() - 399 * 1344 / 768) < 3, (xs.min(), xs.max())
print("PASS crop space maps back onto the painting")

# 2. the hole is filled with backplate matched to the ring round it; outside the hole the painting is untouched
I = np.full((200, 300, 3), 100, np.uint8)
I[80:120, 130:170] = (200, 30, 30)                    # the cut-out thing
B = np.full((200, 300, 3), 160, np.uint8)             # the backplate is brighter than the painting
hole = np.zeros((200, 300), np.uint8)
hole[75:125, 125:175] = 1
out = mp.fill_plate(I, B, hole)
assert abs(int(out[100, 150, 0]) - 100) <= 3, out[100, 150]
far = np.ones((200, 300), bool)
far[60:140, 110:190] = False
assert np.array_equal(out[far], I[far])
print("PASS holes filled with colour-matched backplate; the rest is the painting itself")

# 3. layers from files: the plate equals the master outside holes; a card lower in the frame moves more
d = tempfile.mkdtemp()
W, H = 1344, 768
master = np.full((H, W, 3), 90, np.uint8)
master[500:700, 200:400] = (220, 200, 40)     # near thing
master[200:300, 900:1000] = (40, 60, 220)     # far thing
m = dict(mp.crop_meta(W, H, 768), W=W, H=H, keep=[2, 3])
a_near = np.zeros((432, 768), np.uint8); a_far = np.zeros((432, 768), np.uint8)
s = 768 / 1344
a_near[int(500 * s) - 3:int(700 * s) - 3, int(200 * s):int(400 * s)] = 255
a_far[int(200 * s) - 3:int(300 * s) - 3, int(900 * s):int(1000 * s)] = 255
cv2.imwrite(os.path.join(d, "scene_001_a2.png"), a_near)
cv2.imwrite(os.path.join(d, "scene_001_a3.png"), a_far)
cv2.imwrite(os.path.join(d, "scene_001_bp.png"), np.full((432, 768, 3), 95, np.uint8))
json.dump(m, open(os.path.join(d, "scene_001_meta.json"), "w"))
L = mp.load(d, "scene_001", master)
assert L is not None and len(L["cards"]) == 2
outside = np.ones((H, W), bool)
outside[470:730, 170:430] = False; outside[170:330, 870:1030] = False
assert np.array_equal(L["plate"][outside], master[outside])
fs = [c["factor"] for c in L["cards"]]
assert fs == sorted(fs) and L["cards"][-1]["base_y"] > L["cards"][0]["base_y"], L["cards"]
assert all(mp.PLATE_FACTOR < f <= 1.0 for f in fs)
print("PASS the plate is the painting outside the holes; nearer cards move more")

# 4. no layers kept (or no files) -> None: the engine renders the painting as one plane
json.dump(dict(m, keep=[]), open(os.path.join(d, "scene_002_meta.json"), "w"))
assert mp.load(d, "scene_002", master) is None and mp.load(d, "scene_404", master) is None
print("PASS a scene with no kept layer stays one plane")

# 5. the camera: a layer's push-in and drift scale with its factor; at the middle of the move there is no drift
z0, p0 = mp.camera(0.5, 1.0, 1, 1920)
z1, p1 = mp.camera(1.0, 1.0, 1, 1920)
assert z1 > z0 > 1.0 and abs(p1) > abs(p0) > 0
assert mp.camera(1.0, 0.5, 1, 1920)[1] == 0
assert abs((z1 - 1) - mp.PUSH) < 1e-9 and abs(abs(p1) - mp.DRIFT * 1920 / 2) < 1e-6
# 6. the fill meets the painting without a seam even where the background's tone changes round the hole (ep008 041: a
#    paler patch of sky round the boat's masts; 022: blotches by the girl's feet showed as the cards moved)
I = np.zeros((200, 300, 3), np.uint8)
I[..., :] = np.linspace(60, 180, 300).astype(np.uint8)[None, :, None]     # a background darker left, lighter right
B = np.full((200, 300, 3), 150, np.uint8)                                  # a flat backplate
hole = np.zeros((200, 300), np.uint8)
hole[60:140, 90:210] = 1
out = mp.fill_plate(I, B, hole).astype(int)
edge = cv2.dilate(hole, np.ones((3, 3), np.uint8)) - cv2.erode(hole, np.ones((5, 5), np.uint8))
seam = np.abs(out - I.astype(int))[edge.astype(bool)].max()
assert seam <= 8, seam
print("PASS the fill meets the painting without a seam")

# 7. a card's edge follows the painting's own line (a soft matte, upscaled, would carry a rim of the wall behind)
M = np.full((120, 160, 3), 220, np.uint8)
M[:, 80:] = 40                                                             # a dark coat against a pale wall at x = 80
soft = np.zeros((120, 160), np.float32)
soft[:, 74:] = 1
soft = cv2.GaussianBlur(soft, (0, 0), 4)                                   # the matte's edge: soft, and 6 px early
a = mp.refine(soft, M)
row = a[60]
assert row[70] < 0.1 and row[76] < 0.2 and row[84] > 0.9, row[66:90].round(2)
assert ((row > 0.1) & (row < 0.9)).sum() <= 4, row[66:90].round(2)
print("PASS a card's edge follows the painting's own line")
# 8. a card never slides more than MAX_GAP against the plate, anywhere on its outline, at either end of the shot
for c in L["cards"]:
    ys, xs = np.nonzero(c["alpha"] > 0.5)
    for e in (0.0, 1.0):
        zp, pp = mp.camera(mp.PLATE_FACTOR, e, 1, W)
        zc, pc = mp.camera(c["factor"], e, 1, W)
        dx = (xs - W / 2) * (zc - zp) + (pc - pp)
        dy = (ys - H / 2) * (zc - zp)
        gap = np.sqrt(dx ** 2 + dy ** 2).max()
        assert gap <= mp.MAX_GAP * W / 1920 + 0.5, (c["k"], e, gap)
print("PASS a card never slides more than", mp.MAX_GAP, "px against the plate")
# 9. a card is opaque inside its outline: RevealLayer's matte can be grey in patches inside a figure (ep014 013: a
#    third of George's matte was half-transparent), and the filled plate, painted from another picture, showed through
#    his shirt and trousers as smears
master = np.full((H, W, 3), 90, np.uint8)
master[200:700, 500:700] = (200, 180, 160)                                 # a standing figure
a_fig = np.zeros((432, 768), np.uint8)
y0, y1, x0, x1 = int(200 * s) - 3, int(700 * s) - 3, int(500 * s), int(700 * s)
a_fig[y0:y1, x0:x1] = 255
a_fig[y0 + 40:y0 + 120, x0 + 20:x0 + 60] = 100                              # a grey patch on the chest
a_fig[y0 + 150:y0 + 200, x0 + 50:x0 + 90] = 0                               # a hole in the trousers
a_fig[y0 + 60:y0 + 130, x1 - 15:x1] = 120                                   # grey where an arm meets the outline
cv2.imwrite(os.path.join(d, "scene_003_a2.png"), a_fig)
json.dump(dict(m, keep=[2]), open(os.path.join(d, "scene_003_meta.json"), "w"))
L = mp.load(d, "scene_003", master)
a = L["cards"][0]["alpha"]
inner = np.zeros((H, W), bool)
inner[200 + 8:700 - 8, 500 + 8:700 - 8] = True
assert a[inner].min() >= 0.98, a[inner].min()
assert a[:, :480].max() < 0.1 and a[:, 720:].max() < 0.1
print("PASS a card is opaque inside its outline")
# 10. nothing cut out as a card is moved by the wind: the segmenter can take a man's trousers for grass (ep014 013),
#     and the grass's sway then smeared him; the guard covers every card and a few px round it, and nothing else
g = mp.guard(L)
assert g.shape == (H, W) and g[inner].min() >= 0.99
assert g[195, 600] > 0.9 and g[450, 495] > 0.9                             # just past the outline
assert g[:, :470].max() == 0 and g[:, 730:].max() == 0 and g[:150].max() == 0
print("PASS nothing cut out as a card is moved by the wind")
print("ALL MULTIPLANE TESTS PASSED")
