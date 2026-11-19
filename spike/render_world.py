"""Local test renderer for the physical world on an exported scene (CPU torch).
Usage: python render_world.py <scene> <seconds> '<json scene physics>'"""
import json, math, subprocess, sys, time

import numpy as np
import torch
import torch.nn.functional as F

from lightmodel import light_at
from rain2 import LAYERS, _streak_texture
from world import Vegetation, Water, Wind

dev = "cuda" if torch.cuda.is_available() else "cpu"
scene, secs = sys.argv[1], float(sys.argv[2])
phys = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
d = np.load(f"out/export/{scene}_analysis.npz")
H, W, FPS = 1080, 1920, 30
T = lambda a: torch.from_numpy(np.ascontiguousarray(a)).float().to(dev)
base = T(d["master"]).permute(2, 0, 1)[None] / 255
skyL = T(d["sky_layer"]).permute(2, 0, 1)[None] / 255
depth, sky, water_m, keep = T(d["depth"]), T(d["sky"]), T(d["water"]) * T(d["keep"]), T(d["keep"])
grass, tree = T(d["grass"]) * keep, T(d["tree"]) * keep

# ---- the world, from the physical description
wind_dir = 0.0 if phys.get("wind_dir", "right") == "right" else math.pi
wind = Wind(wind_dir, phys.get("wind_speed", 80), phys.get("gustiness", 0.6), seed=3, dev=dev)
veg = Vegetation({} if phys.get("no_veg") else {"grass": grass, "leaves": tree}, wind, dev)
water = Water(water_m, wind, dev, depth=depth) if (float(water_m.max()) > 0.3 and not phys.get("no_water")) else None
L = light_at(phys.get("sun_elev", 10))
rain_rate = phys.get("rain", 0.0)            # 0 none .. 1 heavy

ys, xs = torch.meshgrid(torch.arange(H, device=dev).float(), torch.arange(W, device=dev).float(), indexing="ij")
layers = []
if rain_rate > 0:
    for i, (p, n, ln, wd, bl, op, sp) in enumerate(LAYERS):
        layers.append(dict(p=p, op=op, vfall=sp, tex=T(_streak_texture(H, W, int(n * rain_rate), ln, wd, bl, 50 + i))))
ground_pts = torch.nonzero((grass > 0.4) | (water_m > 0.5)).float()

def sample(img, sx, sy):
    g = torch.stack([sx / (W - 1) * 2 - 1, sy / (H - 1) * 2 - 1], -1)[None]
    return F.grid_sample(img, g, mode="bilinear", padding_mode="border", align_corners=True)

out = f"out/world_{scene}.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
rng = np.random.default_rng(1)
t0 = time.time(); n = int(secs * FPS)
with torch.no_grad():
    for i in range(n):
        t, dt = i / FPS, 1 / FPS
        veg.step(t, dt)
        vx, vy = wind.field(t)
        mean_u = float(vx.mean())
        # clouds ride the wind aloft (slower on screen: they are far)
        # far clouds move slowly on screen even in a gale; they also slowly reshape (gentle divergence-free flow)
        cloud_speed = max(3.0, min(14.0, abs(mean_u) * 0.04)) * (1 if mean_u >= 0 else -1)
        cvx, cvy = wind.field(t * 0.15)
        cdx = F.interpolate(cvx[None, None], size=(H, W), mode="bicubic", align_corners=False)[0, 0]
        cdy = F.interpolate(cvy[None, None], size=(H, W), mode="bicubic", align_corners=False)[0, 0]
        morph = 6.0 / max(abs(mean_u), 1.0)
        frame = sky[None, None] * sample(skyL, xs - cloud_speed * t - (cdx - mean_u) * morph, ys - cdy * morph) + (1 - sky[None, None]) * base
        dx, dy = veg.displacement(H, W, depth)
        sx, sy = xs - dx, ys - dy
        if water is not None:
            # raindrops hitting the water this frame
            for _ in range(int(rng.poisson(rain_rate * 220 * dt))):
                k = rng.integers(len(ground_pts))
                yy, xx = ground_pts[k].tolist()
                if water_m[int(yy), int(xx)] > 0.5:
                    water.drop(xx, yy, strength=0.8 + 0.6 * float(depth[int(yy), int(xx)]))
            water.step(t, dt)
            nx, ny = water.normals(H, W, t)
            sx, sy = sx + nx * 9, sy + ny * 9                       # slope bends the reflection a little
        frame = sample(frame, sx, sy)
        if water is not None:
            key = torch.tensor(L["key_rgb"], device=dev)[None, :, None, None]
            amb = torch.tensor(L["ambient_rgb"], device=dev)[None, :, None, None]
            glint = (-ny).clamp(min=0) * 2.5
            frame = frame + water.mask[None, None] * (glint[None, None] * (key + amb * 0.5) * 0.5 + (nx.abs() + ny.abs())[None, None] * 0.25 * amb)
        if layers:
            lum = (frame[0] * torch.tensor([0.299, 0.587, 0.114], device=dev)[:, None, None]).sum(0)
            sky_l = float(torch.quantile(lum[sky > 0.5][::50], 0.7)) if float((sky > 0.5).sum()) > 500 else float(lum.mean())
            amb_hue = torch.tensor(L["ambient_rgb"], device=dev); amb_hue = amb_hue / amb_hue.max()
            light = (min(1.0, sky_l * 1.08 + 0.05) * (0.75 + 0.25 * amb_hue))[None, :, None, None]
            for Lr in layers:
                # rain angle is physics: horizontal wind speed over fall speed, varying across the scene with the gusts
                u = F.interpolate(vx[None, None], size=(H, W), mode="bilinear", align_corners=False)[0, 0]
                slope = u * (0.55 + 0.45 * Lr["p"]) / Lr["vfall"]
                fall = Lr["vfall"] * t
                mx = xs - slope * ys - float(u.mean()) * (0.55 + 0.45 * Lr["p"]) * t
                my = ys - fall
                s = F.grid_sample(Lr["tex"][None, None], torch.stack([(mx % W) / (W - 1) * 2 - 1, (my % H) / (H - 1) * 2 - 1], -1)[None],
                                  align_corners=True)[0, 0]
                vis = ((Lr["p"] - depth) / 0.08 + 0.5).clamp(0, 1) if Lr["p"] < 0.9 else torch.ones_like(depth)
                a = (s * Lr["op"] * vis * min(1.3, rain_rate ** 0.5 * 1.15))[None, None]
                frame = frame + a * (light - frame)
        u8 = (frame[0].clamp(0, 1).permute(1, 2, 0) * 255).round().byte().cpu().numpy()
        p.stdin.write(u8.tobytes())
        if i in (n // 2, n - 1):
            import cv2; cv2.imwrite(f"out/world_{scene}_f{i}.png", cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))
p.stdin.close(); p.wait()
print(f"{scene}: {n} frames, {(time.time() - t0) / n * 1000:.0f} ms/frame on {dev} -> {out}")
