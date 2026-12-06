"""Offline check for the flame redraw's gate: a drawing is judged by the ring right round the flame (is the flame still
in its lamp?), not by far corners of the crop the painter also retouched (a face nearby), which never reach the film.
ep012 lost the flame in 16 scenes because every drawing was dropped for changes far from the flame.

Run: python tests/test_fire.py
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spike"))
import fire  # noqa: E402

H, W = 600, 900
rng = np.random.default_rng(0)
import cv2  # noqa: E402
master = np.clip(cv2.GaussianBlur((rng.random((H, W, 3)) * 255).astype(np.float32), (0, 0), 5) * 3 - 250, 0, 255).astype(np.uint8)
# a painting's texture: soft brush-scale shapes, not pixel noise (which no resize keeps)
master[280:320, 440:460] = (255, 190, 60)                 # a small painted flame
region = np.zeros((H, W), np.float32)
region[280:320, 440:460] = 1


def edit_far_changes(img, prompt, seed):
    """A painter that redraws the flame and relights its surroundings with the new flame's glow (brightest next to
    the flame, fading out): every edge where it was, the colours unevenly warmer, which no single gain undoes."""
    a = np.asarray(img).astype(np.float32).copy()
    h, w = a.shape[:2]
    cy, cx = h // 2, w // 2
    yy, xx = np.mgrid[0:h, 0:w]
    glow = np.exp(-(((yy - cy) / (0.35 * h)) ** 2 + ((xx - cx) / (0.35 * w)) ** 2))[..., None]
    a = a * (1 + 0.9 * glow * np.array([1.0, 0.75, 0.3])) + 50 * glow
    a[cy - 60:cy + 60, cx - 30:cx + 30] = (255, 230, 120) if seed % 2 else (250, 150, 40)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


fb = fire.make_flipbook(master, region, None, edit_far_changes, calm=False, n=6, seed=1, log=print)
assert fb is not None, "drawings that keep the flame in place must be kept, whatever the far corners do"
print("PASS a drawing is judged near the flame, not by far retouches")


def edit_shifted(img, prompt, seed):
    """A painter that slid the whole picture: the flame would float off its lamp."""
    a = np.asarray(img)
    return Image.fromarray(np.roll(a, 120, axis=1))


assert fire.make_flipbook(master, region, None, edit_shifted, calm=False, n=6, seed=1, log=print) is None
print("PASS a drawing that moved the picture round the flame is still dropped")
print("ALL FIRE TESTS PASSED")
