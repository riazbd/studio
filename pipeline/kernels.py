"""Builds the Kaggle kernel for one step of one episode and pushes it. Each kernel carries the studio's code inside it
(a zip), reads its secrets from the private cozy-secrets dataset, and talks to Drive (where the sound library also lives).
CPU machines do the writing, voice, judging and the final film; the T4 GPU only paints pictures and renders shots."""
import base64
import io
import json
import os
import subprocess
import sys
import zipfile

from .config import KAGGLE_USER, ROOT, env

SLUGS = {"write": "cozy-write", "voice": "cozy-voice", "images": "cozy-episode-images", "vision": "cozy-vision",
         "engine": "cozy-engine", "final": "cozy-final", "shorts": "cozy-shorts"}
GPU = {"images", "engine"}
SPIKE = ["env.py", "scene_understand.py", "fake_check.py", "voice_check.py", "audio_engine.py", "produce_final.py",
         "lightmodel.py", "seasonmodel.py", "derive.py", "world.py", "rain2.py", "engine_fx.py", "glass.py", "beams.py", "fire.py", "layers.py", "engine_main.py"]


def code_zip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for f in (ROOT / "pipeline").glob("*.py"):
            z.write(f, f"pipeline/{f.name}")
        for n in SPIKE:
            z.write(ROOT / "spike" / n, f"spike/{n}")
        for rel in ("package.json", "package-lock.json", "tsconfig.json"):
            z.write(ROOT / "composer" / rel, f"composer/{rel}")
        for f in (ROOT / "composer" / "src").glob("*.ts*"):
            z.write(f, f"composer/src/{f.name}")
        for f in (ROOT / "assets" / "fonts").glob("*"):          # the thumbnail's fonts (OFL)
            z.write(f, f"assets/fonts/{f.name}")
    return base64.b64encode(b.getvalue()).decode()


BOOT = r'''
import base64, io, os, subprocess, sys, zipfile
zipfile.ZipFile(io.BytesIO(base64.b64decode(CODE_ZIP))).extractall("/tmp/code")
sys.path.insert(0, "/tmp/code/spike"); sys.path.insert(0, "/tmp/code")
if subprocess.run("which ffmpeg", shell=True, capture_output=True).returncode:
    subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg > /dev/null", shell=True)
'''

CPU_INSTALL = {"voice": "faster-whisper kokoro-onnx==0.6.1", "final": "", "write": "", "vision": "", "shorts": ""}


def _module(name):
    src = open(ROOT / "spike" / name, encoding="utf-8").read()
    if 'if __name__ == "__main__":' in src:
        src = src[:src.index('if __name__ == "__main__":')]
    return f"\n# ======== {name}\n" + "\n".join(l for l in src.splitlines() if "# local-import" not in l) + "\n"


IMAGES = r'''
import glob, json, time
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "transformers", "accelerate", "bitsandbytes"], check=False)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
from pipeline.config import env as _env
os.environ["HF_TOKEN"] = _env().get("HF_TOKEN", "")
import numpy as np, torch
from PIL import Image
from diffusers import Flux2KleinPipeline
from diffusers.quantizers import PipelineQuantizationConfig
from pipeline.runner import run, log
from pipeline.config import IMAGE_MODEL
STYLE = ("Hand-painted 2D anime film still, watercolor and gouache textures, soft painterly lighting, rich but gentle colors, "
         "cinematic composition, detailed background, no text, no lettering, no writing on any paper or sign, "
         "no steam, no smoke.")
SEEDS = {0: (1, 2, 3, 4), 1: (11, 12, 13, 14), 2: (21, 22, 23, 24)}    # four candidates a round: fewer flawed scenes

def qload():
    qc = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
        quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": torch.float16},
        components_to_quantize=["transformer", "text_encoder"])
    p = Flux2KleinPipeline.from_pretrained(ARGS.get("model") or IMAGE_MODEL, quantization_config=qc, torch_dtype=torch.float16)
    p.vae.to(torch.float32)
    _dec = p.vae.decode
    p.vae.decode = lambda z, *a, **k: _dec(z.to(torch.float32), *a, **k)
    p.enable_model_cpu_offload()
    return p

_REF_OK = [True]
def paint(pipe, prompt, seed, refs=()):
    kw = dict(prompt=prompt, width=1344, height=768, guidance_scale=1.0, num_inference_steps=4,
              generator=torch.Generator("cpu").manual_seed(seed))
    if refs and _REF_OK[0]:
        try:
            return pipe(image=[Image.open(r).convert("RGB") for r in refs], **kw).images[0]
        except Exception as e:                    # this diffusers build cannot condition on references
            _REF_OK[0] = False; log("reference conditioning unavailable:", repr(e)[:200])
    return pipe(**kw).images[0]

def body(ep, args):
    ep.pull("plan.json", "refs__")
    plan = json.load(open(ep.path("plan.json"), encoding="utf-8"))
    rnd = int(args.get("round", 0))
    only = set(args.get("scenes") or [])
    tag = args.get("tag", "")                     # a trial (another model): its own portraits and candidates, kept apart
    pipe = qload()
    refs = {}
    for c in plan.get("cast", []):                # one fixed portrait per character, painted once, used for every scene
        p = ep.path(f"{tag}refs/{c['name']}.png")
        if not os.path.exists(p):
            im = paint(pipe, f"Character reference portrait of {c['name']}: {c['look']}. Full body, standing still, facing the viewer, "
                             f"neutral expression, plain soft background. " + STYLE, 7)
            im.save(p); ep.push(f"{tag}refs/{c['name']}.png")
        refs[c["name"]] = p
    have = {n for n in __import__("pipeline.drive", fromlist=["ls"]).ls(ep.fid)}
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if only and name not in only:
            continue
        for seed in SEEDS[min(rnd, 2)]:
            rel = f"{tag}cands/{name}_s{seed}.png"
            if rel.replace("/", "__") in have:
                continue
            r = [refs[n] for n in s.get("characters", []) if n in refs][:3]
            im = paint(pipe, s["image"] + " " + STYLE, seed, r)
            a = np.asarray(im).astype(np.float32)
            if not (np.isfinite(a).all() and a.std() > 8):
                log(name, seed, "broken image"); continue
            im.save(ep.path(rel)); ep.push(rel)
        log(name, "painted")
    return {"round": rnd, "reference_conditioning": _REF_OK[0]}

run("images", EP, ARGS, fn=body)
'''

ENGINE_MAIN = r'''
import re as _re
_FX = {}
def FLAME_EDIT(img, prompt, seed):
    """The painter redraws a flame's moment (FLUX.2 klein, the model that painted the picture), loaded on first use."""
    if _FX.get("fail"):
        raise RuntimeError("the image model could not be loaded")
    if "p" not in _FX:
        try:
            from diffusers import Flux2KleinPipeline
            from diffusers.quantizers import PipelineQuantizationConfig
            from pipeline.config import env as _env
            os.environ["HF_TOKEN"] = _env().get("HF_TOKEN", "")
            qc = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
                quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": torch.float16},
                components_to_quantize=["transformer", "text_encoder"])
            from pipeline.config import IMAGE_MODEL
            p_ = Flux2KleinPipeline.from_pretrained(IMAGE_MODEL, quantization_config=qc, torch_dtype=torch.float16)
            p_.vae.to(torch.float32)
            _dec = p_.vae.decode
            p_.vae.decode = lambda z, *a, **k: _dec(z.to(torch.float32), *a, **k)
            p_.enable_model_cpu_offload()
            _FX["p"] = p_
        except Exception as e:
            _FX["fail"] = True
            print("flame painter unavailable:", repr(e)[:300], flush=True)
            raise
    w, h = img.size
    return _FX["p"](image=[img], prompt=prompt, width=w, height=h, guidance_scale=1.0, num_inference_steps=4,
                    generator=torch.Generator("cpu").manual_seed(int(seed))).images[0]

from pipeline import drive as _drive
from pipeline.runner import run as _run
def _ffmpeg():
    import shutil, imageio_ffmpeg
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

def _body(ep, args):
    ep.pull("plan.json", "voice.json", "images__", "desc__")
    plan = json.load(open(ep.path("plan.json"), encoding="utf-8"))
    vj = json.load(open(ep.path("voice.json")))
    have = set(_drive.ls(ep.fid))
    done = 0
    only, tag = set(args.get("scenes") or []), args.get("tag", "")     # a trial render of a few shots, kept apart
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if only and name not in only:
            continue
        if not tag and f"render__{name}.mp4" in have and f"render__{name}_events.json" in have:
            continue
        dp = ep.path(f"desc/{name}.json")
        desc = json.load(open(dp)) if os.path.exists(dp) else {}
        if not desc.get("regions") and not desc.get("setting"):
            hint = s.get("image", "").lower()
            indoor = bool(_re.search(r"\b(inside|indoors?|kitchen|room|bedroom|interior|hallway|attic|cafe|shop|office)\b", hint))
            desc = {"setting": "indoor" if indoor else "outdoor", "camera_behind_glass": indoor, "regions": [], "light_sources": [],
                    "wind": {"direction": "none", "strength": 0}, "fallback": True}
        if s.get("setting") == "indoor" and desc.get("setting") != "indoor":
            desc = dict(desc, setting="indoor")            # the director said the camera is inside
        cfg = {"image": f"{name}.png", "image_path": ep.path(f"images/{name}.png"), "seconds": vj[name]["seconds"], "desc": desc,
               "prompt": s.get("image", ""),
               "intent": {"weather": s["weather"], "time": s["time"], "season": s.get("season") or None, "climate": plan.get("climate", "temperate")}}
        if args.get("layers_trial") and tag:            # multiplane trial: the cards, the backplate, a parallax clip
            layers_trial(name, cfg, analyse, dev, OUT, _ffmpeg(), fill=lambda im, hole: lama_fill(im, hole))
            for f in sorted(glob.glob(f"{OUT}/{name}_*")):
                _drive.put(f, ep.fid, f"{tag}{os.path.basename(f)}")
                os.remove(f)
            torch.cuda.empty_cache()
            done += 1
            continue
        render_shot(name, cfg, analyse, dev, OUT, _ffmpeg())
        _drive.put(f"{OUT}/{name}.mp4", ep.fid, f"{tag}render__{name}.mp4")
        _drive.put(f"{OUT}/{name}_events.json", ep.fid, f"{tag}render__{name}_events.json")
        for f in glob.glob(f"{OUT}/{name}*"):
            os.remove(f)
        torch.cuda.empty_cache()
        done += 1
    return {"rendered": done}

_run("engine", EP, ARGS, fn=_body)
'''


def script(step, ep, args):
    pre = f"STEP = {step!r}\nEP = {ep!r}\nARGS = {json.loads(json.dumps(args))!r}\nCODE_ZIP = {code_zip()!r}\n" + BOOT
    if step == "images":
        return pre + IMAGES
    if step == "engine":
        fx = open(ROOT / "spike" / "kaggle_fx" / "fx.py", encoding="utf-8").read()
        # the flame painter (FLUX.2 klein) needs the newest diffusers; installed before the engine's models load
        pre += ("subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-U', 'diffusers', 'transformers', 'accelerate', 'bitsandbytes'], check=False)" + chr(10) +
                "subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', '-q', 'torchao'], check=False)" + chr(10))
        header = fx[:fx.index("# ---------------------------------------------------------------- effects")]
        mods = "".join(_module(m) for m in ("lightmodel.py", "seasonmodel.py", "derive.py", "world.py", "rain2.py", "engine_fx.py",
                                             "glass.py", "beams.py", "fire.py", "layers.py", "engine_main.py"))
        return pre + header + mods + ENGINE_MAIN
    pip = CPU_INSTALL.get(step, "")
    inst = ""
    if pip:
        # Kaggle's Python is new; an old pip tries to build packages that already have wheels. Refresh pip first,
        # then show why an install failed instead of dying later with "module not found".
        inst = ("subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-U', 'pip', 'setuptools', 'wheel'], check=False)\n"
                f"_r = subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', *{pip.split()!r}], capture_output=True, text=True)\n"
                "_r.returncode and print('pip install failed:', (_r.stdout or '')[-2000:], (_r.stderr or '')[-4000:], flush=True)\n")
    return pre + inst + "from pipeline.runner import run\nrun(STEP, EP, ARGS)\n"


def build(step, ep, args, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    src = script(step, ep, args)
    import ast
    ast.parse(src)
    open(os.path.join(out_dir, "run.py"), "w", encoding="utf-8").write(src)
    slug = SLUGS[step]
    ds = [f"{KAGGLE_USER}/cozy-secrets"]            # sounds come from Drive (Studio/assets) in the final step
    meta = {"id": f"{KAGGLE_USER}/{slug}", "title": slug, "code_file": "run.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": step in GPU, "enable_internet": True, "dataset_sources": ds,
            "kernel_sources": [], "competition_sources": []}
    if step in GPU:
        meta["machine_shape"] = "NvidiaTeslaT4"
    json.dump(meta, open(os.path.join(out_dir, "kernel-metadata.json"), "w"), indent=1)
    return out_dir


def kaggle(*a, capture=True):
    e = env()
    import tempfile
    cfg = os.path.join(tempfile.gettempdir(), "studio_kaggle_cfg")
    os.makedirs(cfg, exist_ok=True)
    envv = dict(os.environ, KAGGLE_USERNAME=e["KAGGLE_USERNAME"], KAGGLE_API_TOKEN=e["KAGGLE_API_TOKEN"],
                KAGGLE_CONFIG_DIR=cfg, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, "-m", "kaggle.cli", *a], env=envv, capture_output=capture, text=True,
                          encoding="utf-8", errors="replace", timeout=600)


def push(step, ep, args, work):
    d = build(step, ep, args, os.path.join(work, SLUGS[step]))
    r = kaggle("kernels", "push", "-p", d)
    out = (r.stdout or "") + (r.stderr or "")
    if r.returncode or "error" in out.lower() and "successfully" not in out.lower():
        raise RuntimeError("kaggle push failed: " + out[-500:])
    import shutil
    shutil.rmtree(d, ignore_errors=True)
    return out.strip()


def status(step):
    r = kaggle("kernels", "status", f"{KAGGLE_USER}/{SLUGS[step]}")
    s = ((r.stdout or "") + (r.stderr or "")).lower()
    for k in ("complete", "error", "cancel", "running", "queued"):
        if k in s:
            return k
    return "unknown"
