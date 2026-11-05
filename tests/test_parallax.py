import numpy as np

from sf import cutter
from sf import timeline as tl


def split_depth(h=40, w=80):
    d = np.zeros((h, w), np.float32)
    d[:, w // 2:] = 1.0  # right half near, left half far
    return d


def test_parallax_zero_at_t0_except_zoom():
    d = split_depth()
    mx, my = cutter.parallax_maps(d, 0.0, amp=0.03, direction=1)
    zx, zy = cutter.parallax_maps(np.zeros_like(d), 0.0, amp=0.03, direction=1)
    assert np.allclose(mx, zx) and np.allclose(my, zy)


def test_parallax_far_pixels_move_less():
    d = split_depth()
    base_x, _ = cutter.parallax_maps(np.zeros_like(d), 1.0, amp=0.03, direction=1)
    mx, _ = cutter.parallax_maps(d, 1.0, amp=0.03, direction=1)
    shift = np.abs(mx - base_x)
    assert shift[:, :30].max() < 1e-4 and shift[:, 50:].min() > 1.5   # 3% of 80 px = 2.4 px for near pixels


def test_parallax_direction_flips_shift():
    d = split_depth()
    a, _ = cutter.parallax_maps(d, 1.0, amp=0.03, direction=1)
    b, _ = cutter.parallax_maps(d, 1.0, amp=0.03, direction=-1)
    base, _ = cutter.parallax_maps(np.zeros_like(d), 1.0, amp=0.03, direction=1)
    assert np.sign((a - base)[:, 60]).mean() == -np.sign((b - base)[:, 60]).mean() != 0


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
