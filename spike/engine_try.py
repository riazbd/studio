import json, sys, numpy as np, torch
from PIL import Image
from engine_main import render_shot
scene, intent, desc = sys.argv[1], json.loads(sys.argv[2]), json.loads(sys.argv[3])
def fake_analyse(path, clean):
    d = np.load(f"out/export/{scene}_analysis.npz")
    A = {k: d[k] for k in ("grass", "tree", "sky", "water", "keep", "window", "light", "depth")}
    return Image.fromarray(d["master"]), d["sky_layer"], A, {}, None
render_shot(f"try_{scene}", {"image_path": "", "intent": intent, "desc": desc, "seconds": float(sys.argv[4])}, fake_analyse, "cpu", "out", "ffmpeg")
