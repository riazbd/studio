"""Painted light shafts, located by the vision model (region material "light_shaft"); inside each box the shaft
is the extra brightness over the local surroundings, in low-saturation (scattering) light."""
import cv2
import numpy as np


def beam_mask(master_u8, desc):
    H, W = master_u8.shape[:2]
    boxes = [r["box"] for r in (desc or {}).get("regions", []) if r.get("material") == "light_shaft" and len(r.get("box", [])) == 4]
    if not boxes:
        return None
    lum = cv2.cvtColor(master_u8, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    sat = cv2.cvtColor(master_u8, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32) / 255
    excess = cv2.GaussianBlur(lum, (0, 0), 6) - cv2.GaussianBlur(lum, (0, 0), 45)
    shaft = np.clip((excess + 0.01) / 0.06, 0, 1) * np.clip((0.5 - cv2.GaussianBlur(sat, (0, 0), 8)) / 0.3, 0, 1)
    region = np.zeros((H, W), np.float32)
    for x0, y0, x1, y1 in boxes:
        region[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = 1
    region = cv2.GaussianBlur(region, (0, 0), 25)
    # motes show against the darker air in the shaft, a little less over bright sky
    return np.clip(cv2.GaussianBlur(shaft, (0, 0), 5) * region * (0.4 + 0.6 * (1 - lum)), 0, 1)
