"""Offline checks for the motion lock: what may never move, and which creatures breathe. CPU, no models.

Run: python tests/test_motion_lock.py
"""
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spike"))
import engine_main as em  # noqa: E402

OH, OW = em.OH, em.OW
NONE = np.zeros((OH, OW), np.float32)


def at(m, x, y):
    return float(m[int(y * OH), int(x * OW)])


# 1. only living creatures breathe
for label in ("thylacine mount", "taxidermy thylacine", "stuffed bear", "a deer head trophy"):
    assert not em.is_alive({"label": label, "can_move": True}), label
assert not em.is_alive({"label": "thylacine", "can_move": True, "alive": False})
assert not em.is_alive({"label": "cat", "can_move": False})
for label in ("sheep", "mountain goat", "dog"):
    assert em.is_alive({"label": label, "can_move": True}), label
print("PASS only living creatures breathe")

# 2. a thing the vision step says cannot move is locked
desc = {"regions": [{"label": "radiator", "material": "steam_source", "box": [0.1, 0.6, 0.3, 1.0], "can_move": False},
                    {"label": "iron stove", "material": "rigid", "box": [0.6, 0.6, 0.8, 0.9], "can_move": False}]}
lock = em.motion_lock(desc, torch.zeros(OH, OW), NONE, "cpu")
assert at(lock, 0.7, 0.75) > 0.99
assert at(lock, 0.2, 0.8) > 0.99, "a radiator called a steam source, which cannot move, is still a radiator"
print("PASS a can_move False thing is locked")

# 3. loose cloth inside a still body stays free; smoke and clouds are never locked as solid
desc = {"regions": [{"label": "man", "material": "rigid", "box": [0.2, 0.1, 0.6, 0.95], "can_move": False},
                    {"label": "coat", "material": "fabric", "box": [0.3, 0.4, 0.5, 0.9], "can_move": True},
                    {"label": "outside smoke", "material": "cloud", "box": [0.7, 0.0, 1.0, 0.5], "can_move": False}]}
lock = em.motion_lock(desc, torch.zeros(OH, OW), NONE, "cpu")
assert at(lock, 0.4, 0.65) < 0.01 and at(lock, 0.25, 0.2) > 0.99
assert at(lock, 0.85, 0.25) < 0.01
print("PASS loose cloth free inside a still body, clouds not locked")

# 3b. grass the vision step says can move stays free under a coarse "roots" box that cannot (ep009 scene 015)
desc = {"regions": [{"label": "riverbank grass", "material": "grass", "box": [0, 0.42, 1, 0.62], "can_move": True},
                    {"label": "exposed roots", "material": "tree_trunk", "box": [0, 0.48, 1, 1.0], "can_move": False}]}
lock = em.motion_lock(desc, torch.zeros(OH, OW), NONE, "cpu")
assert at(lock, 0.5, 0.55) < 0.01 and at(lock, 0.5, 0.85) > 0.99
print("PASS grass free under a coarse can't-move box")

# 3c. painted smoke with ink outlines still billows; a straight window bar through it never moves
import math  # noqa: E402
from world import Wind  # noqa: E402
img = np.full((OH, OW, 3), 200, np.uint8)
yy, xx = np.mgrid[0:OH, 0:OW]
blob = ((xx - 960) / 380.0) ** 2 + ((yy - 400) / 220.0) ** 2
img[blob < 1] = (150, 150, 155)                                   # a soft grey cloud of smoke
ring = (np.abs(np.sqrt(blob) - 1) < 0.012)
img[ring] = (40, 40, 40)                                          # its painted ink outline (curved)
img[:, 940:952] = (30, 30, 30)                                    # a window bar straight through it
sm = em.SmokeMass(img, [0.25, 0.1, 0.75, 0.75], Wind(0.0, 60, 0.3, 3, "cpu"), "cpu")
m = sm.mask.numpy()
assert sm.ok and m[400, 760] > 0.5, "the smoke inside its outline must billow"
assert m[400, 946] < 0.01 and m[200, 946] < 0.01, "a straight bar must never billow"
print("PASS smoke billows, a straight bar through it does not")

# 4. the segmenter's solid things are locked, with a short feather
solid = np.zeros((OH, OW), np.float32)
solid[400:700, 800:1100] = 1
lock = em.motion_lock({"regions": []}, torch.zeros(OH, OW), solid, "cpu")
assert float(lock[550, 950]) > 0.99 and float(lock[550, 1100 + 20]) < 0.01
print("PASS segmenter solids locked")

print("\nALL MOTION LOCK TESTS PASSED")
