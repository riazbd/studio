"""Local test: render a few seconds of Rain2 (+ WindowDrops) on an exported scene. Usage: python rain_local.py <scene> <secs> [frames...]"""
import sys, time, subprocess, numpy as np, cv2, json
from rain2 import Rain2, WindowDrops
from glass import glass_mask
scene, secs = sys.argv[1], float(sys.argv[2])
d = np.load(f"out/export/{scene}_analysis.npz")
base = d["master"].astype(np.float32) / 255
cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
ground = np.clip(d["grass"] + (1 - d["sky"]) * (np.arange(1080)[:, None] > 650), 0, 1) * d["keep"]
drops = None
if cfg.get("window"):
    g = glass_mask(d["master"], d["window"], d["depth"])
    cfg["_gate"] = g
    ground = np.zeros_like(ground)
    drops = WindowDrops(g, 3)
rain = Rain2(cfg, d["depth"], d["sky"], ground, d["water"] * d["keep"], seed=5)
out = f"out/rain_{scene}.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", "30", "-i", "-",
                      "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
t0 = time.time(); n = int(secs * 30)
for i in range(n):
    t = i / 30
    fr = base.copy()
    fr = rain.apply(fr, t)
    if drops is not None:
        fr = drops.apply(fr, t)
    u8 = (fr * 255).round().astype(np.uint8)
    p.stdin.write(u8.tobytes())
    if i in (45, n - 1):
        cv2.imwrite(f"out/rain_{scene}_f{i}.png", cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))
p.stdin.close(); p.wait()
print(f"{scene}: {n} frames, {(time.time() - t0) / n * 1000:.0f} ms/frame -> {out}")
