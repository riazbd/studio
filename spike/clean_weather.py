"""Find painted (static) rain streaks / snowflakes in a generated image, so they can be inpainted away.
Falling weather must come only from the effects layer; anything painted would sit frozen on screen."""
import cv2
import numpy as np


def _line_kernel(length, angle_deg):
    k = np.zeros((length, length), np.uint8)
    c = length // 2
    dx, dy = np.sin(np.radians(angle_deg)) * c, np.cos(np.radians(angle_deg)) * c
    cv2.line(k, (int(round(c - dx)), int(round(c - dy))), (int(round(c + dx)), int(round(c + dy))), 1, 1)
    return k


def rain_mask(rgb_u8, max_tilt=35, min_len=17, thresh=10, protect=None):
    """Bright, thin, long, unsaturated lines that all share the image's dominant rain angle -> painted rain.
    protect: optional uint8 mask (houses, windows) never to be touched."""
    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    thin = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    sat = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2HSV)[..., 1]
    angles = list(range(-max_tilt, max_tilt + 1, 5))
    resp = np.stack([cv2.morphologyEx(thin, cv2.MORPH_OPEN, _line_kernel(min_len, a)) for a in angles])
    upper = slice(0, gray.shape[0] // 2)                       # rain is clearest against the sky
    votes = [((r[upper] > thresh) & (sat[upper] < 80)).sum() for r in resp]
    k = int(np.argmax(votes))
    keep = [i for i, a in enumerate(angles) if abs(a - angles[k]) <= 10]
    m = ((resp[keep].max(0) > thresh) & (sat < 80)).astype(np.uint8)
    # drop long continuous lines (roof edges, poles, planks): painted rain strokes are short
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    ok = np.zeros(n, bool)
    w_, h_ = st[1:, cv2.CC_STAT_WIDTH].astype(np.float32), st[1:, cv2.CC_STAT_HEIGHT].astype(np.float32)
    short = np.maximum(w_, h_) < 0.12 * gray.shape[0]
    # long strokes are rain only if their slant matches the rain angle (planks and poles are vertical, roofs diagonal)
    slant_ok = np.abs(w_ / np.maximum(h_, 1) - abs(np.tan(np.radians(angles[k])))) < 0.18
    thin = st[1:, cv2.CC_STAT_AREA] / np.maximum(np.hypot(w_, h_), 1) < 4.5
    ok[1:] = short | (slant_ok & thin & (np.maximum(w_, h_) < 0.45 * gray.shape[0]))
    m = ok[lab].astype(np.uint8)
    if protect is not None:
        m[protect > 0] = 0
    return cv2.dilate(m, np.ones((3, 3), np.uint8)) * 255, angles[k]


def snow_mask(rgb_u8, max_r=4, thresh=14):
    """Small bright round dots on darker surroundings -> painted snowflakes (not used on night skies: stars)."""
    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
    dots = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * max_r + 3,) * 2))
    m = (dots > thresh).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros(n, bool)
    for i in range(1, n):
        w, h, area = st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT], st[i, cv2.CC_STAT_AREA]
        keep[i] = w <= 2 * max_r + 2 and h <= 2 * max_r + 2 and 0.5 < w / max(h, 1) < 2.0 and area >= 2
    return cv2.dilate(keep[lab].astype(np.uint8), np.ones((3, 3), np.uint8)) * 255


if __name__ == "__main__":
    import sys
    im = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    m = rain_mask(im)[0] if sys.argv[2] == "rain" else snow_mask(im)
    print("masked %.2f%%" % (100 * (m > 0).mean()))
    ov = im.copy(); ov[m > 0] = (255, 0, 0)
    cv2.imwrite(sys.argv[3], cv2.cvtColor(ov, cv2.COLOR_RGB2BGR))
