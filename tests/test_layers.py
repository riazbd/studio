"""Offline checks for the multiplane layer split: synthetic pictures, a stub painter, CPU only.

Run: python tests/test_layers.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spike"))
import layers as L  # noqa: E402

H, W = 270, 480
STUB = np.array([0, 255, 0], np.uint8)


def stub_fill(img, hole):
    out = img.copy()
    out[hole > 0] = STUB
    return out


def three_band():
    """Sky on top, a grey hill in the middle, a red figure in front."""
    img = np.zeros((H, W, 3), np.uint8)
    img[:90] = (120, 170, 230)
    img[90:] = (110, 110, 110)
    img[150:250, 200:260] = (200, 40, 40)
    depth = np.zeros((H, W), np.float32)
    depth[90:] = np.linspace(0.3, 0.6, H - 90)[:, None]
    figures = np.zeros((H, W), np.float32)
    figures[150:250, 200:260] = 1
    depth[150:250, 200:260] = 0.9
    sky = np.zeros((H, W), np.float32)
    sky[:90] = 1
    return img, depth, figures, sky


def test_recompose_exact():
    img, depth, figures, sky = three_band()
    back, layers = L.split_layers(img, depth, figures, sky, stub_fill)
    mean, mx = L.recompose_error(img, back, layers)
    assert mean < 1.5 / 255 and mx < 8 / 255, (mean, mx)


def test_flat_picture_one_layer():
    img = np.full((H, W, 3), 140, np.uint8)
    back, layers = L.split_layers(img, np.full((H, W), 0.5, np.float32), np.zeros((H, W), np.float32),
                                  np.zeros((H, W), np.float32), stub_fill)
    assert layers == [] and np.array_equal(back, img)
    assert L.recompose_error(img, back, layers)[0] == 0


def test_edge_figure_backplate_filled():
    img, depth, figures, sky = three_band()
    figures[:] = 0
    figures[120:260, 420:] = 1                       # a figure cut by the right edge
    depth[120:260, 420:] = 0.95
    img[120:260, 420:] = (30, 30, 200)
    back, layers = L.split_layers(img, depth, figures, sky, stub_fill)
    assert (back[120:260, 420:] == STUB).all()       # everything under the figure was given to the painter


def test_offsets_clamped_to_margin():
    img = np.full((H, W, 3), 200, np.uint8)
    near = L.Layer(rgba=np.dstack([img, np.full((H, W), 255, np.uint8)]), depth=0.9, name="near")
    out = L.compose(np.zeros_like(img), [near], [(100.0, 0.0)])
    assert out.min() > 0                              # no black or transparent column revealed


def test_layers_back_to_front():
    img, depth, figures, sky = three_band()
    _, layers = L.split_layers(img, depth, figures, sky, stub_fill)
    ds = [l.depth for l in layers]
    assert ds == sorted(ds) and len(layers) >= 2, ds


for t in (test_recompose_exact, test_flat_picture_one_layer, test_edge_figure_backplate_filled,
          test_offsets_clamped_to_margin, test_layers_back_to_front):
    t()
    print("PASS", t.__name__)
print("\nALL LAYER TESTS PASSED")
