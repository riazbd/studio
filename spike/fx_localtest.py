import math, time, numpy as np, cv2
src = open("kaggle_fx/fx.py", encoding="utf-8").read()
part = src[src.index("def periodic_noise"):src.index("# ---------------------------------------------------------------- per-scene analysis")]
part += src[src.index("# ---------------------------------------------------------------- effects"):src.index("# ---------------------------------------------------------------- render")]
g = {"np": np, "cv2": cv2, "math": math, "OW": 1920, "OH": 1080, "S": 1.5, "FPS": 30, "RW": 2880, "RH": 1620}
exec(part, g)
RH, RW = 1620, 2880
yy = np.linspace(0, 1, RH, dtype=np.float32)[:, None] * np.ones((1, RW), np.float32)
A = {"sky": (yy < 0.4).astype(np.float32), "water": ((yy > 0.6) & (yy < 0.7)).astype(np.float32), "depth": yy.copy(),
     "light": np.zeros((RH, RW), np.float32), "window": np.ones((RH, RW), np.float32)}
cfg = {"cloud_shadows": {}, "godrays": {}, "fog": {}, "light_flicker": {}, "stars": {"shooting_at": 0.1}, "fireflies": {},
       "rain": {"haze": 0.05}, "lightning": {"times": [0.05]}, "snow": {}, "leaves": {}}
fx = g["FX"](cfg, A, 1)
aux = np.stack([cv2.resize(A[k], (1920, 1080)) for k in ["depth", "sky", "water", "light", "window"]])
cam = lambda x, y, p: (x / 1.5, y / 1.5)
t0 = time.time()
for i in range(12):
    fr = fx.apply(np.full((1080, 1920, 3), 0.4, np.float32), aux, i / 30, cam)
print("ok, per frame with ALL effects: %.0f ms" % ((time.time() - t0) / 12 * 1000), fr.shape, fr.dtype, float(fr.min()), float(fr.max()))
cv2.imwrite("out/fx_localtest.png", (fr[..., ::-1] * 255).astype(np.uint8))
