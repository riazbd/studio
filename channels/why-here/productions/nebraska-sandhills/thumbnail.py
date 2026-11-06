"""The thumbnail: the same map of people, with the hole lit and one question. Written to thumb.jpg."""
import os
import pickle
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio.core.settings import ROOT

WORK = Path(os.environ["STUDIO_WORK"])
C = WORK / "cache"
BOLD = str(ROOT / "assets" / "fonts" / "BarlowSemiCondensed-SemiBold.ttf")
W, H = 1280, 720
x0, y0, z = 440, 410, 0.52  # base pixels at the frame's corner, and scale
M = np.float32([[z, 0, -x0 * z], [0, z, -y0 * z]])


def layer(name, flags=cv2.IMREAD_COLOR):
    a = cv2.imdecode(np.fromfile(str(C / name), np.uint8), flags)
    return cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_AREA)


fr = layer("dark.jpg").astype(np.float32)
dots = (layer("dots.png", cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255)[..., None]
fr = fr * (1 - dots) + np.array((120, 205, 250), np.float32) * dots
hole = (layer("hole.png", cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255)[..., None]
fr = fr * (1 - hole * 0.14) + np.array((64, 183, 244), np.float32) * hole * 0.14
fr = np.clip(fr, 0, 255).astype(np.uint8)
with open(C / "vectors.pkl", "rb") as f:
    v = pickle.load(f)
for r in v["hills"]:
    p = np.round((r * z - np.array((x0 * z, y0 * z), np.float32)) * 16).astype(np.int32)
    cv2.polylines(fr, [p], True, (64, 183, 244), 6, cv2.LINE_AA, 4)

im = Image.fromarray(fr[..., ::-1])
d = ImageDraw.Draw(im)
font = ImageFont.truetype(BOLD, 128)
d.text((W / 2, 96), "WHY IS THIS EMPTY?", font=font, fill=(255, 255, 255), anchor="mm", stroke_width=9, stroke_fill=(16, 22, 34))
im.save(WORK / "thumb.jpg", quality=92)
print("thumb", (WORK / "thumb.jpg").stat().st_size)
