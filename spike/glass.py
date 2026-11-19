"""Glass region of a window: only the far scenery seen through the pane - not frames, sills, or things standing in front."""
import cv2
import numpy as np


def glass_mask(master_u8, window, depth):
    win = (window > 0.5).astype(np.uint8)
    if win.sum() < 1000:
        return np.zeros(window.shape, np.float32)
    d_in = depth[win > 0]
    far = depth < np.percentile(d_in, 60) + 0.02            # the outside is the farthest thing in the window area
    hsv = cv2.cvtColor(master_u8, cv2.COLOR_RGB2HSV)
    wood = (hsv[..., 0] < 25) & (hsv[..., 1] > 70) & (hsv[..., 2] < 200)   # brown frames / sills
    g = (win > 0) & far & ~wood
    g = cv2.morphologyEx(g.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(g)
    big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.004 * g.size]
    g = np.isin(lab, big).astype(np.uint8)
    g = cv2.erode(g, np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.2)
