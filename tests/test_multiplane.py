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
print("ALL MULTIPLANE TESTS PASSED")
