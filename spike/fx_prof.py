import time, numpy as np
exec(open("fx_localtest.py", encoding="utf-8").read().split("fx = g[")[0])
for k in cfg:
    fx = g["FX"]({k: cfg[k]}, A, 1)
    t0 = time.time()
    for i in range(6):
        fx.apply(np.full((1080, 1920, 3), 0.4, np.float32), aux, i / 30, cam)
    print(f"{k:14s} {(time.time() - t0) / 6 * 1000:6.0f} ms")
