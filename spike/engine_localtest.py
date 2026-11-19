import sys, time, numpy as np, torch, cv2, math, json
from world import Wind, Water
from engine_fx import Rain, Particles, scene_light
from lightmodel import light_at
dev = "cpu"
scene, secs, mode = sys.argv[1], float(sys.argv[2]), sys.argv[3]
d = np.load(f"out/export/{scene}_analysis.npz")
T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float()
base = T(d["master"]).permute(2, 0, 1) / 255
depth, sky, keep = T(d["depth"]), T(d["sky"]), T(d["keep"])
H, W = 1080, 1920
wind = Wind(math.pi if mode == "storm" else 0.0, 266 if mode == "storm" else 30, 0.8 if mode == "storm" else 0.3, 3, dev)
L = light_at(-3 if mode == "storm" else -40)
fx = []
if mode == "storm":
    ground = (T(d["grass"]) > 0.3).float() * keep
    water = Water(T(d["water"]), wind, dev, depth=depth)
    rain = Rain(1.45, wind, depth, sky, torch.ones_like(depth), ground, water, dev, seed=1)
else:
    region = ((T(d["grass"]) > 0.3) | (T(d["tree"]) > 0.3)).float() * keep
    ff = Particles("fireflies", 140, depth, wind, dev, seed=2, region=region)
t0 = time.time(); n = int(secs * 30)
for i in range(n):
    t = i / 30
    vx, vy = wind.field(t)
    u = torch.nn.functional.interpolate(vx[None, None], size=(H, W), mode="bilinear", align_corners=False)[0, 0]
    fr = base.clone()
    if mode == "storm":
        fr = rain.apply(fr, t, 1 / 30, scene_light(fr, sky, L["ambient_rgb"]), u)
    else:
        ff.step(t, 1 / 30); fr = ff.render(fr, t, None)
    if i == n - 1:
        cv2.imwrite(f"out/engine_{scene}.png", cv2.cvtColor((fr.permute(1, 2, 0).numpy() * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
print(f"{scene} {mode}: {(time.time() - t0) / n * 1000:.0f} ms/frame cpu")
