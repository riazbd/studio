"""Assemble + push the episode image kernel: 3 candidates per scene with FLUX.2 klein 9B, a judge (Gemini, else the
local vision model) rejects painted weather, text, broken anatomy; the best passing candidate is kept, failures are
regenerated once with new seeds.
Usage: python build_images.py <episode_dir> [--push]"""
import json
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
ep = sys.argv[1]
plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
STYLE = ("Hand-painted 2D anime film still, watercolor and gouache textures, soft painterly lighting, rich but gentle colors, "
         "cinematic composition, detailed background, no text.")
scenes = {f"scene_{s['id']:03d}": s["image"] for s in plan["scenes"]}


def module(name):
    src = open(os.path.join(here, name), encoding="utf-8").read()
    if 'if __name__ == "__main__":' in src:
        src = src[:src.index('if __name__ == "__main__":')]
    return "\n".join(l for l in src.splitlines() if "# local-import" not in l) + "\n"


head = r'''
import glob, json, os, subprocess, sys, time
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "transformers", "accelerate", "bitsandbytes"], check=False)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
os.environ["HF_TOKEN"] = open(glob.glob("/kaggle/input/**/hf_token.txt", recursive=True)[0]).read().strip()
import numpy as np, torch
from diffusers import Flux2KleinPipeline
from diffusers.quantizers import PipelineQuantizationConfig
OUT = "/kaggle/working"
T0 = time.time()
def log(*a): print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)
def load():
    p = glob.glob("/kaggle/input/**/gemini_keys.txt", recursive=True)
    return {"GEMINI_KEYS": [k.strip() for k in open(p[0]).read().split(",") if k.strip()] if p else []}
'''

body = module("vlm_local.py") + module("scene_understand.py")

main = r'''
SCENES = json.loads(SCENES_JSON); STYLE = STYLE_TXT
JUDGE = """You are a strict art director checking ONE illustration for an animated story video. The intended picture: "{want}".
Answer JSON only:
{{"painted_rain_or_snow_falling": true|false, "painted_lightning": true|false, "text_or_letters": true|false,
 "broken_anatomy": "none" or what is wrong (extra/missing fingers or limbs, malformed face, merged bodies),
 "paper_border": true|false, "matches_intent_1_10": n, "beauty_1_10": n}}"""

def qload():
    qc = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
        quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": torch.float16},
        components_to_quantize=["transformer", "text_encoder"])
    p = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-9B", quantization_config=qc, torch_dtype=torch.float16)
    p.vae.to(torch.float32)
    _dec = p.vae.decode
    p.vae.decode = lambda z, *a, **k: _dec(z.to(torch.float32), *a, **k)
    p.enable_model_cpu_offload()
    return p

def generate(jobs):
    pipe = qload()
    for name, seed in jobs:
        img = pipe(prompt=SCENES[name] + " " + STYLE, width=1344, height=768, guidance_scale=1.0, num_inference_steps=4,
                   generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        a = np.asarray(img).astype(np.float32)
        if not (np.isfinite(a).all() and a.std() > 8):
            log(name, seed, "broken image"); continue
        img.save(f"{OUT}/cand_{name}_s{seed}.png")
    del pipe; import gc; gc.collect(); torch.cuda.empty_cache()

def judge(names):
    res = {}
    for name in names:
        for c in sorted(glob.glob(f"{OUT}/cand_{name}_s*.png")):
            q = JUDGE.format(want=SCENES[name][:600])
            try:
                try:
                    r = ask_prompt(c, q); r["judge"] = "gemini"
                except Exception:
                    r = ask_local(c, q); r["judge"] = "local"
            except Exception as e:
                r = {"error": repr(e)[:200]}
            bad = r.get("painted_rain_or_snow_falling") or r.get("painted_lightning") or r.get("text_or_letters") or r.get("paper_border") \
                  or str(r.get("broken_anatomy", "none")).lower() not in ("none", "", "no", "null") or "error" in r
            r["pass"] = not bad
            r["score"] = float(r.get("matches_intent_1_10", 0) or 0) + float(r.get("beauty_1_10", 0) or 0)
            res[os.path.basename(c)] = r
    return res

log("scenes:", len(SCENES))
generate([(n, s) for n in SCENES for s in (1, 2, 3)])
log("generated round 1")
verdicts = judge(list(SCENES))
unload()
need = [n for n in SCENES if not any(v["pass"] for k, v in verdicts.items() if k.startswith(f"cand_{n}_"))]
log("no passing candidate:", need)
if need:
    generate([(n, s) for n in need for s in (11, 12, 13)])
    verdicts.update(judge(need)); unload()
chosen = {}
for n in SCENES:
    cands = [(k, v) for k, v in verdicts.items() if k.startswith(f"cand_{n}_")]
    ok = [c for c in cands if c[1]["pass"]] or cands                  # nothing passed: least bad, flagged
    if ok:
        k, v = max(ok, key=lambda c: c[1].get("score", 0))
        os.replace(f"{OUT}/{k}", f"{OUT}/{n}.png")
        chosen[n] = {"file": k, "pass": v["pass"], "score": v.get("score")}
for f in glob.glob(f"{OUT}/cand_*.png"):
    os.remove(f)
json.dump({"chosen": chosen, "verdicts": verdicts}, open(f"{OUT}/judge.json", "w"), indent=1)
log("done", sum(1 for c in chosen.values() if c["pass"]), "/", len(SCENES), "passed")
'''

script = f"SCENES_JSON = {json.dumps(json.dumps(scenes))}\nSTYLE_TXT = {json.dumps(STYLE)}\n" + head + body + main
build = os.path.join(here, "kaggle_episode_images")
os.makedirs(build, exist_ok=True)
open(os.path.join(build, "episode_images.py"), "w", encoding="utf-8").write(script)
import ast; ast.parse(script)
json.dump({"id": "mdnuruddinriaz/cozy-episode-images", "title": "cozy-episode-images", "code_file": "episode_images.py",
           "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
           "dataset_sources": ["mdnuruddinriaz/cozy-secrets"], "kernel_sources": [], "competition_sources": [],
           "machine_shape": "NvidiaTeslaT4"}, open(os.path.join(build, "kernel-metadata.json"), "w"), indent=1)
print("assembled", len(script.splitlines()), "lines;", len(scenes), "scenes")
if "--push" in sys.argv:
    sys.exit(subprocess.run([sys.executable, os.path.join(here, "kg.py"), "kernels", "push", "-p", build]).returncode)
