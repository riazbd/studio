"""Episode plan + narration lengths -> the engine's shot list (image, story intent, duration).
The engine reads each image itself (Gemini, else the local vision model). Usage: python produce_shots.py <episode_dir>"""
import json
import os
import sys

ep = sys.argv[1]
plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
voice = json.load(open(os.path.join(ep, "voice.json")))
shots = {}
for s in plan["scenes"]:
    name = f"scene_{s['id']:03d}"
    shots[name] = {"image": f"{name}.png", "seconds": voice[name]["seconds"], "desc": None, "hint": s["image"],
                   "intent": {"weather": s["weather"], "time": s["time"], "season": s.get("season") or None, "climate": plan.get("climate", "temperate")}}
json.dump(shots, open(os.path.join(ep, "shots.json"), "w"), indent=1)
print(len(shots), "shots,", round(sum(v["seconds"] for v in shots.values()) / 60, 1), "min")
