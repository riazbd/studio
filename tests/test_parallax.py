import cv2
import numpy as np

from sf import cutter
from sf import timeline as tl


def test_a_painting_with_a_depth_map_moves_whole(tmp_path):
    # the depth warp folded pixels at every sharp edge: strips beside people, broken rails (film 1, 2026-11-07)
    w, h = 320, 180
    ramp = np.tile(np.linspace(0, 255, w, dtype=np.uint8)[None, :, None], (h, 1, 3))
    (tmp_path / "stills").mkdir()
    (tmp_path / "depth").mkdir()
    cv2.imwrite(str(tmp_path / "stills" / "b1.png"), ramp)
    edge = np.zeros((h, w), np.uint16)
    edge[:, w // 2:] = 65535
    cv2.imwrite(str(tmp_path / "depth" / "b1.png"), edge)
    for seed in (1, 2):
        src = cutter.BeatSource(tmp_path, {"id": "b1", "camera": "parallax", "animate": False}, (0.0, 4.0), (w, h), seed)
        row = src.frame(3.9).astype(float)[h // 2, :, 0]
        assert (np.diff(row) >= -2).all() and np.diff(row).max() < 6  # no fold back, no jump across the edge


def test_camera_pan_left_moves_left():
    path = tl.camera_path(4.0, "pan_left", fps=30)
    assert path[0][1] > path[-1][1] and all(abs(z - path[0][0]) < 1e-9 for z, _, _ in path)


def test_camera_push_in_and_pull_out():
    push, pull = tl.camera_path(3.0, "push_in", fps=30), tl.camera_path(3.0, "pull_out", fps=30)
    assert push[-1][0] > push[0][0] and pull[-1][0] < pull[0][0]
    assert tl.camera_path(3.0, "parallax", fps=30) is None


def test_static_camera_still_breathes():
    path = tl.camera_path(6.0, "static", fps=30)
    assert 0.01 <= path[-1][0] - path[0][0] <= 0.03  # never a frozen picture, never a visible move
