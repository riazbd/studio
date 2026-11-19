"""Build and push the effects kernel. Usage: python build_fx.py [scene=image.png ...]  (default: *_s1.png)"""
import json, os, subprocess, sys

PRESETS = {
    "night_fireflies": {"wind": 0.5, "sky_speed": 0.4, "pan": 1,
        "fx": {"fireflies": {"n": 160, "strength": 1.4}, "stars": {"n": 160, "shooting_at": 5.5}, "light_flicker": {"amount": 0.08},
               "fog": {"strength": 0.05, "color": [0.35, 0.45, 0.65]}}},
    "sunshower": {"wind": 1.0, "pan": -1, "image": "sunshower2_s1.png",
        "fx": {"rain": {"n": 900, "angle": 8, "alpha": 0.35, "color": [1.0, 0.97, 0.9], "length": 30, "ripple_rate": 3},
               "godrays": {"strength": 0.05, "origin": [0.85, -0.2]}, "cloud_shadows": {"strength": 0.15}}},
    "storm": {"wind": 2.6, "sky_speed": 3.0, "pan": 1, "image": "storm_clean.png",
        "fx": {"rain": {"n": 2200, "angle": 18, "alpha": 0.45, "speed": 1800, "length": 40, "haze": 0.08, "ripple_rate": 3},
               "lightning": {"count": 4}, "light_flicker": {"amount": 0.1},
               "fog": {"strength": 0.08, "color": [0.55, 0.6, 0.68]}}},
    "snow": {"wind": 0.3, "sky_speed": 0.3, "pan": -1, "image": "snow2_s1.png",
        "fx": {"snow": {"n": 1000, "wind": 12}, "light_flicker": {"amount": 0.06},
               "fog": {"strength": 0.06, "color": [0.75, 0.8, 0.9]}}},
    "autumn": {"wind": 1.1, "pan": 1,
        "fx": {"leaves": {"n": 45, "wind": 45}, "godrays": {"strength": 0.12, "origin": [0.5, 0.15]},
               "cloud_shadows": {"strength": 0.1}}},
    "interior_rain": {"wind": 0.5, "sky_speed": 0.0, "pan": -1, "image": "interior2_s1.png",
        "fx": {"rain": {"n": 700, "angle": 5, "alpha": 0.3, "only_window": True, "length": 24, "ripple_rate": 0},
               "light_flicker": {"amount": 0.04}}},
}

picks = dict(a.split("=", 1) for a in sys.argv[1:])
only = picks.pop("only", "").split(",") if "only" in picks else list(PRESETS)
config = {}
for name, preset in ((k, v) for k, v in PRESETS.items() if k in only):
    config[name] = dict(preset, image=picks.get(name, preset.get("image", f"{name}_s1.png")))
    if os.environ.get("EXPORT_ONLY"):
        config[name].update(export=True, export_only=True)

here = os.path.dirname(os.path.abspath(__file__))
build = os.path.join(here, "kaggle_fx_build")
os.makedirs(build, exist_ok=True)
src = open(os.path.join(here, "kaggle_fx", "fx.py"), encoding="utf-8").read()
open(os.path.join(build, "fx_run.py"), "w", encoding="utf-8").write(f"FX_CONFIG_JSON = {json.dumps(json.dumps(config))}\n" + src)
json.dump({"id": "mdnuruddinriaz/cozy-fx-test", "title": "cozy-fx-test", "code_file": "fx_run.py", "language": "python",
           "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
           "dataset_sources": ["mdnuruddinriaz/cozy-extra-images"], "kernel_sources": ["mdnuruddinriaz/cozy-scenes-9b", "mdnuruddinriaz/cozy-storm-9b"], "competition_sources": [],
           "machine_shape": "NvidiaTeslaT4"}, open(os.path.join(build, "kernel-metadata.json"), "w"), indent=1)
print(json.dumps({k: v["image"] for k, v in config.items()}))
sys.exit(subprocess.run([sys.executable, os.path.join(here, "kg.py"), "kernels", "push", "-p", build]).returncode)
