import numpy as np
import pytest

cutter = pytest.importorskip("sf.cutter")


def test_grade_lut_is_gentle_and_monotonic():
    lut = cutter.grade_lut()
    assert lut.shape == (1, 256, 3) and lut.dtype == np.uint8
    ident = np.arange(256)
    for c in range(3):
        ch = lut[0, :, c].astype(int)
        assert np.all(np.diff(ch) >= 0)
        assert np.abs(ch - ident).max() <= 18
    # warm: highlights lean red over blue (BGR order)
    assert lut[0, 200, 2] >= lut[0, 200, 0]


def test_vignette_darkens_corners_only():
    v = cutter.vignette((1080, 1920))
    assert v.shape == (1920, 1080, 1)
    assert v[960, 540, 0] == pytest.approx(1.0, abs=0.01) and v[0, 0, 0] < 0.9
