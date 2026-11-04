"""All GPU and heavy work, on Modal. Videos live in the `sf-work` volume under /work/<vid>/ between steps.

    modal deploy sf/modal_app.py              # the VPS calls the deployed functions by name
    modal run sf/modal_app.py::smoke          # Hachiko spike plan end to end (reuses spike clips except 2)
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import modal

APP = "story-factory"
GPU = "L40S"
WAN2GP_COMMIT = "6479db36bdc2619a904a852bba9c2d78e1a83f82"
ACE_COMMIT = "ca1e85fe9430179831e6bc6be790c332190a3866"
TORCH = "torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128"
NARRATOR = "A deep, low, resonant male film narrator, cinematic and emotional, measured pace with dramatic pauses."
UPSCALERS = {  # Real-ESRGAN compact SRVGG nets (BSD-3): file, number of body convs
    "general": ("realesr-general-x4v3.pth", 32),
    "anime": ("realesr-animevideov3.pth", 16),
}

app = modal.App(APP)
models = modal.Volume.from_name("sf-models", create_if_missing=True)
work = modal.Volume.from_name("sf-work", create_if_missing=True)
VOLS = {"/models": models, "/work": work}

wan_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0", "wget")
    .run_commands(f"pip install -q {TORCH}")
    .run_commands(f"git init -q /app && cd /app && git remote add origin https://github.com/deepbeepmeep/Wan2GP"
                  f" && git fetch -q --depth 1 origin {WAN2GP_COMMIT} && git checkout -q FETCH_HEAD")
    # one package per call so one that fails to build can't block the rest; pip evaluates platform markers itself
    .run_commands("cd /app && sed 's/#.*//' requirements.txt | grep -vE '^\\s*(--|$)'"
                  " | while read -r r; do pip install -q --extra-index-url https://aiinfra.pkgs.visualstudio.com/"
                  "PublicPackages/_packaging/ort-cuda-13-nightly/pypi/simple/ \"$r\" > /dev/null 2>&1"
                  " || echo \"pip FAILED: $r\"; done")
    .run_commands(f"pip install -q --no-deps {TORCH}")
    .run_commands("cd /app && python -c 'import rembg, diffusers, transformers, gradio, librosa, cv2; print(\"ok\")'")
    .pip_install("opencv-python-headless", "pillow", "numpy")
    .env({"HF_HOME": "/models/hf", "PYTHONUNBUFFERED": "1"})
    .add_local_python_source("sf")
)
klein_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git")
    .run_commands(f"pip install -q {TORCH}")
    .pip_install("git+https://github.com/huggingface/diffusers.git", "transformers", "accelerate", "sentencepiece",
                 "protobuf", "pillow")
    .env({"HF_HOME": "/models/hf"})
    .add_local_python_source("sf")
)
qwen_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "sox", "libsndfile1")
    .run_commands("pip install -q torch==2.10.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128")
    .pip_install("qwen-tts", "soundfile", "numpy", "openai-whisper")
    .env({"HF_HOME": "/models/hf"})
    .add_local_python_source("sf")
)
_ACE_DEPS = r"""
import subprocess, sys, tomllib
from packaging.requirements import Requirement
pins = []
for dep in tomllib.load(open('/ace/pyproject.toml', 'rb'))['project']['dependencies']:
    req = Requirement(dep)
    if (req.marker and not req.marker.evaluate()) or 'vllm' in req.name or req.name in ('torch', 'torchvision', 'torchaudio'):
        continue
    if req.specifier:
        pins.append(f'{req.name}{req.specifier}')
    if subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', f'{req.name}{req.specifier}']).returncode:
        print('pip FAILED', dep)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', *pins, 'diffusers==0.37.0'])
"""
music_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git", "ffmpeg", "libsndfile1")
    .run_commands(f"pip install -q {TORCH}", "pip install -q packaging")
    .run_commands(f"git init -q /ace && cd /ace && git remote add origin https://github.com/ace-step/ACE-Step-1.5"
                  f" && git fetch -q --depth 1 origin {ACE_COMMIT} && git checkout -q FETCH_HEAD")
    # base64: a multi-line script inside RUN breaks Modal's Dockerfile parser
    .run_commands("python -c \"import base64; exec(base64.b64decode('"
                  + __import__("base64").b64encode(_ACE_DEPS.encode()).decode() + "'))\"",
                  "pip install -q --no-deps -e /ace")
    .env({"HF_HOME": "/models/hf"})
    .add_local_python_source("sf")
)
cut_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "wget", "curl", "libgl1", "libglib2.0-0", "libsndfile1")
    .pip_install("numpy", "opencv-python-headless", "pillow", "scipy", "soundfile")
    .run_commands("mkdir -p /fonts && wget -q -O /fonts/Poppins-SemiBold.ttf "
                  "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-SemiBold.ttf"
                  " && wget -q -O /fonts/Poppins-Bold.ttf https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf"
                  " && wget -q -O /fonts/Cinzel.ttf 'https://github.com/google/fonts/raw/main/ofl/cinzel/Cinzel%5Bwght%5D.ttf'")
    .add_local_file(str(Path(__file__).resolve().parent.parent / "brand" / "logo_800x800.png"), "/brand/logo.png")
    .add_local_python_source("sf")
)


def _vdir(vid: str) -> Path:
    p = Path("/work") / vid
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------------------------------------------ keyframes
@app.function(image=klein_image, gpu=GPU, volumes=VOLS, timeout=3600, memory=32768, scaledown_window=10)
def keyframes_modal(jobs: list[dict]) -> dict:
    """FLUX.2 klein 4B (Apache-2.0), the same model as on Cloudflare, with the cast references as input images.
    jobs: {id, prompt, seed, w, h, refs: [jpeg bytes]} -> {"images": {id: jpeg bytes}, "total_s"}"""
    import io

    import torch
    from diffusers import Flux2KleinPipeline
    from PIL import Image

    t0 = time.time()
    pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.bfloat16).to("cuda")
    models.commit()
    out = {}
    for j in jobs:
        refs = [Image.open(io.BytesIO(r)).convert("RGB") for r in j.get("refs", [])]
        kw = {"image": refs} if refs else {}
        img = pipe(prompt=j["prompt"], width=j["w"], height=j["h"], guidance_scale=1.0, num_inference_steps=4,
                   generator=torch.Generator("cuda").manual_seed(j["seed"]), **kw).images[0]
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=95)
        out[j["id"]] = buf.getvalue()
    return {"images": out, "total_s": round(time.time() - t0)}


# ------------------------------------------------------------------------------------------------ depth
@app.function(image=klein_image, gpu=GPU, volumes=VOLS, timeout=1800, memory=16384, scaledown_window=10)
def depth(vid: str, keys: list[str]) -> dict:
    """Depth Anything V2 Small (Apache-2.0) per keyframe -> /work/<vid>/depth/<beat>.png (uint16, 65535 = near),
    for the cut's 2.5D parallax moves on still beats."""
    import numpy as np
    import torch
    from PIL import Image
    from transformers import pipeline

    t0 = time.time()
    work.reload()
    d = _vdir(vid)
    (d / "depth").mkdir(exist_ok=True)
    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0)
    models.commit()
    done = []
    for k in keys:
        out, src = d / "depth" / f"{Path(k).stem}.png", d / "keys" / k
        if not out.exists() and src.exists():
            img = Image.open(src).convert("RGB")
            pd = pipe(img)["predicted_depth"].float()
            pd = pd.reshape(1, 1, *pd.shape[-2:])
            pd = torch.nn.functional.interpolate(pd, size=(img.height, img.width), mode="bicubic")[0, 0]
            arr = pd.cpu().numpy()
            arr = (arr - arr.min()) / max(1e-6, float(arr.max() - arr.min()))
            Image.fromarray((arr * 65535).astype(np.uint16)).save(out)
        if out.exists():
            done.append(Path(k).stem)
    work.commit()
    return {"done": done, "total_s": round(time.time() - t0)}


# ------------------------------------------------------------------------------------------------ motion
def _esrgan(kind: str):
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class SRVGG(nn.Module):
        def __init__(self, feat=64, convs=32, scale=4):
            super().__init__()
            body = [nn.Conv2d(3, feat, 3, 1, 1), nn.PReLU(num_parameters=feat)]
            for _ in range(convs):
                body += [nn.Conv2d(feat, feat, 3, 1, 1), nn.PReLU(num_parameters=feat)]
            body.append(nn.Conv2d(feat, 3 * scale * scale, 3, 1, 1))
            self.body, self.up, self.scale = nn.ModuleList(body), nn.PixelShuffle(scale), scale

        def forward(self, x):
            out = x
            for layer in self.body:
                out = layer(out)
            return self.up(out) + F.interpolate(x, scale_factor=self.scale, mode="nearest")

    name, convs = UPSCALERS[kind]
    path = f"/models/{name}"
    if not os.path.exists(path):
        subprocess.run(["wget", "-q", "-O", path,
                        f"https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/{name}"], check=True)
        models.commit()
    net = SRVGG(convs=convs)
    sd = torch.load(path, map_location="cpu")
    net.load_state_dict(sd.get("params", sd))
    return net.half().cuda().eval()


def _sr(net, bgr, size):
    """One BGR uint8 frame x4 through ESRGAN, area-resized to size (w, h)."""
    import torch
    import torch.nn.functional as F

    x = torch.from_numpy(bgr[:, :, ::-1].copy()).permute(2, 0, 1)[None].cuda().half() / 255
    with torch.no_grad():
        y = F.interpolate(net(x).clamp(0, 1).float(), size=(size[1], size[0]), mode="area")
    return (y[0].permute(1, 2, 0).cpu().numpy()[:, :, ::-1] * 255).round().astype("uint8")


def _upscale_clip(net, src: str, dst: str, size) -> int:
    import cv2

    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 32
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
                            f"{size[0]}x{size[1]}", "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-crf", "14",
                            "-preset", "medium", "-pix_fmt", "yuv420p", dst], stdin=subprocess.PIPE)
    n = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        enc.stdin.write(_sr(net, f, size).tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    return n


@app.function(image=wan_image, gpu=GPU, volumes=VOLS, timeout=5400, memory=32768, scaledown_window=10)
def motion(vid: str, tasks: list[dict], profile: str = "3", upscaler: str = "general", size=(1080, 1920),
           stills: list[str] = ()) -> dict:
    """Wan 2.2 I2V Lightning via Wan2GP. Reads /work/<vid>/keys/<image_start>, writes clips/<beat>.mp4 at `size`,
    and ESRGAN-upscales `stills` (key names) to stills/<beat>.png at 1.25x size for pans."""
    import glob
    import shutil

    import cv2

    t0 = time.time()
    work.reload()
    d = _vdir(vid)
    os.makedirs("/models/ckpts", exist_ok=True)
    if not os.path.islink("/app/ckpts"):
        shutil.rmtree("/app/ckpts", ignore_errors=True)
        os.symlink("/models/ckpts", "/app/ckpts")  # model weights persist in the volume
    tail, code = [], 0
    from sf.resume import pending
    (d / "clips").mkdir(exist_ok=True)
    tasks = [{k: v for k, v in t.items() if k != "force"}  # Wan2GP only sees its own keys
             for t in pending(tasks, {p.stem for p in (d / "clips").glob("*.mp4")})]  # retries skip finished clips
    if tasks:
        for t in tasks:
            t["image_start"] = str(d / "keys" / t["image_start"])
        Path("/tmp/tasks.json").write_text(json.dumps(tasks, indent=1))
        cmd = [sys.executable, "wgp.py", "--process", "/tmp/tasks.json", "--output-dir", "/tmp/gen",
               "--attention", "sdpa", "--profile", profile, "--verbose", "1"]
        proc = subprocess.Popen(cmd, cwd="/app", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            print(line, end="")
            tail = (tail + [line.rstrip()])[-30:]
        code = proc.wait()
        models.commit()
    gen_s = time.time() - t0
    net = _esrgan(upscaler)
    (d / "clips").mkdir(exist_ok=True)
    (d / "stills").mkdir(exist_ok=True)
    done = []
    for t in tasks:
        name = t["output_filename"]
        vids = [v for v in glob.glob("/tmp/gen/**/*.mp4", recursive=True) if os.path.basename(v).startswith(name)]
        if vids:
            _upscale_clip(net, max(vids, key=os.path.getsize), str(d / "clips" / f"{name}.mp4"), size)
            done.append(name)
    big = (round(size[0] * 1.25), round(size[1] * 1.25))
    for key in stills:
        if (d / "stills" / f"{Path(key).stem}.png").exists():
            continue
        img = cv2.imread(str(d / "keys" / key))
        if img is not None:
            cv2.imwrite(str(d / "stills" / f"{Path(key).stem}.png"), _sr(net, img, big))
    work.commit()
    return {"done": done, "exit": code, "gen_s": round(gen_s), "total_s": round(time.time() - t0), "tail": tail}


# ------------------------------------------------------------------------------------------------ narration
@app.function(image=qwen_image, gpu=GPU, volumes=VOLS, timeout=2700, memory=32768, scaledown_window=10)
def narrate(vid: str, text: str) -> dict:
    """The channel narrator (Qwen3-TTS clone of one fixed reference) reads each sentence with 0.28 s gaps; whisper
    gives word timings. Writes /work/<vid>/voice.wav + voice.json."""
    import re

    import numpy as np
    import soundfile as sf
    import torch
    import whisper
    from qwen_tts import Qwen3TTSModel

    t0 = time.time()
    work.reload()
    d = _vdir(vid)
    ref_wav, ref_txt = Path("/models/narrator/ref.wav"), Path("/models/narrator/ref.txt")
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    if not ref_wav.exists():  # first run ever: design the narrator once; the voice is the brand
        torch.manual_seed(1234)
        design = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cuda:0",
                                               dtype=torch.bfloat16, attn_implementation="sdpa")
        wavs, sr = design.generate_voice_design(text=sentences[0], language="English", instruct=NARRATOR)
        ref_wav.parent.mkdir(parents=True, exist_ok=True)
        sf.write(ref_wav, wavs[0], sr)
        ref_txt.write_text(sentences[0])
        del design
        torch.cuda.empty_cache()
    base = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16,
                                         attn_implementation="sdpa")
    models.commit()
    ref, rsr = sf.read(ref_wav, dtype="float32")
    prompt = base.create_voice_clone_prompt(ref_audio=(ref, rsr), ref_text=ref_txt.read_text().strip(),
                                            x_vector_only_mode=False)
    parts, sr = [], 24000
    for i, s in enumerate(sentences):
        torch.manual_seed(1000 + i)
        w, sr = base.generate_voice_clone(text=s, language="English", voice_clone_prompt=prompt)
        a = np.asarray(w[0], np.float32)
        if len(a) / sr > 2.5 + len(s.split()) * 0.9:  # runaway generation: retry once with another seed
            torch.manual_seed(5000 + i)
            w, sr = base.generate_voice_clone(text=s, language="English", voice_clone_prompt=prompt)
            a = np.asarray(w[0], np.float32)
        parts += [a, np.zeros(int(sr * 0.28), np.float32)]
    voice = np.concatenate(parts)
    sf.write(d / "voice.wav", voice, sr)
    words = [{"word": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)}
             for seg in whisper.load_model("base.en", download_root="/models/whisper").transcribe(
                 str(d / "voice.wav"), word_timestamps=True, initial_prompt=text[:800])["segments"]
             for w in seg["words"]]
    meta = {"words": words, "seconds": round(len(voice) / sr, 3)}
    (d / "voice.json").write_text(json.dumps(meta))
    work.commit()
    models.commit()
    return {**meta, "total_s": round(time.time() - t0)}


# ------------------------------------------------------------------------------------------------ music
@app.function(image=music_image, gpu=GPU, volumes=VOLS, timeout=1800, memory=32768, scaledown_window=10)
def music(vid: str, caption: str, duration: float, seed: int = 42, name: str = "music_0") -> dict:
    """ACE-Step 1.5 (MIT) instrumental -> /work/<vid>/<name>.flac"""
    t0 = time.time()
    work.reload()
    d = _vdir(vid)
    if (d / f"{name}.flac").exists():  # a retried step skips finished tracks
        return {"name": name, "total_s": 0, "skipped": True}
    os.makedirs("/models/ace_ckpts", exist_ok=True)
    if not os.path.islink("/ace/checkpoints"):
        subprocess.run(["rm", "-rf", "/ace/checkpoints"])
        os.symlink("/models/ace_ckpts", "/ace/checkpoints")
    sys.path.insert(0, "/ace")
    os.chdir("/ace")
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    print(dit.initialize_service(project_root="/ace", config_path="acestep-v15-turbo", device="cuda"))
    lm = LLMHandler()
    print(lm.initialize(checkpoint_dir="/ace/checkpoints", lm_model_path="acestep-5Hz-lm-0.6B", backend="pt",
                        device="cuda"))
    models.commit()
    params = GenerationParams(task_type="text2music", caption=caption, instrumental=True, duration=min(600, duration),
                              seed=seed, inference_steps=8, shift=3.0)
    res = generate_music(dit, lm, params, GenerationConfig(batch_size=1, audio_format="flac", use_random_seed=False),
                         save_dir="/tmp/music")
    if not getattr(res, "success", False):
        raise RuntimeError(str(getattr(res, "error", "music failed"))[:500])
    Path(d / f"{name}.flac").write_bytes(Path(res.audios[0]["path"]).read_bytes())
    work.commit()
    return {"name": name, "total_s": round(time.time() - t0)}


# ------------------------------------------------------------------------------------------------ cut
@app.function(image=cut_image, volumes=VOLS, timeout=5400, memory=16384, cpu=4, scaledown_window=10)
def cut(vid: str, plan: dict, kind: str, opts: dict | None = None) -> dict:
    """Assemble /work/<vid>/final.mp4 from clips/, stills/ (or keys/), voice.wav + voice.json, music_*.flac."""
    from sf import cutter
    t0 = time.time()
    work.reload()
    res = cutter.assemble(_vdir(vid), plan, kind, opts or {})
    work.commit()
    return {**res, "total_s": round(time.time() - t0)}


@app.function(image=cut_image, volumes=VOLS, timeout=3600, memory=4096, cpu=2)
def sfx_part(url: str, prefix: str) -> list[dict]:
    """One Sonniss bundle part: download, keep the story-friendly sounds as /models/sfx/lib/*.ogg (sf.sfx)."""
    from sf import sfx
    z = Path("/tmp/part.zip")
    if not sfx.download(url, z):
        raise RuntimeError(f"download failed: {url}")
    out = sfx.process_zip(z, Path("/models/sfx/lib"), prefix)
    models.commit()
    return out


@app.function(image=cut_image, volumes=VOLS, timeout=600)
def cleanup(vid: str) -> None:
    import shutil
    work.reload()
    shutil.rmtree(Path("/work") / vid, ignore_errors=True)
    work.commit()


@app.local_entrypoint()
def recut(vid: str = "smoke-hachiko", grade: bool = False, dissolve: float = 0.0, out_name: str = "final.mp4"):
    """Re-run only the cut of a smoke video already in the work volume."""
    from sf.render_local import download

    spike = Path(__file__).resolve().parents[2] / "spike"
    plan = json.loads((spike / "plan_v3.json").read_text(encoding="utf-8"))
    beats = [{**b, "framing": "medium", "animate": True, "chapter": 0} for b in plan["beats"]]
    t = time.time()
    res = cut.remote(vid, {"beats": beats, "kind": "short"}, "short", {"grade": grade, "dissolve": dissolve})
    print(f"cut {time.time() - t:.0f}s: {json.dumps({k: v for k, v in res.items() if k != 'path'})}")
    out = Path(__file__).resolve().parents[1] / "data" / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    download(vid, "final.mp4", out / out_name)
    print("wrote", out / out_name)


# ------------------------------------------------------------------------------------------------ smoke test
@app.local_entrypoint()
def smoke(new_motion: str = "b05,b13"):
    """Hachiko spike plan end to end through the deployed-style functions; only `new_motion` beats are re-rendered."""
    from sf import timeline as tl
    from sf.render_local import motion_tasks, upload_files, download
    from sf.script import tokens

    spike = Path(__file__).resolve().parents[2] / "spike"
    plan = json.loads((spike / "plan_v3.json").read_text(encoding="utf-8"))
    picks = json.loads((spike / "out3" / "picks.json").read_text())
    vid = "smoke-hachiko"
    beats = [{**b, "framing": "medium", "animate": True, "chapter": 0} for b in plan["beats"]]
    sc = {"title": plan["title"], "kind": "short", "narration": plan["narration"], "beats": beats,
          "cast": {k: {"desc": v, "label": plan["labels"][k]} for k, v in plan["cast"].items()}, "music": plan["music"]}
    reuse = [b["id"] for b in beats if b["id"] not in new_motion.split(",")]
    files = {f"keys/{b['id']}.png": spike / "out3" / "keys" / picks[b["id"]] for b in beats}
    files.update({f"clips/{bid}.mp4": spike / "out3" / "clips" / f"{bid}.mp4" for bid in reuse})
    files["music_0.flac"] = spike / "out3" / "music.flac"
    upload_files(vid, files)
    t = time.time()
    voice = narrate.remote(vid, plan["narration"])
    print(f"narrate {time.time() - t:.0f}s, {voice['seconds']}s of voice, {len(voice['words'])} words")
    windows = tl.beat_windows(voice["words"], [len(tokens(b["words"])) for b in beats], voice["seconds"] + 0.6,
                              [b["words"] for b in beats])
    todo = [(b, w) for b, w in zip(beats, windows) if b["id"] in new_motion.split(",")]
    tasks = motion_tasks([b for b, _ in todo], [e - s for _, (s, e) in todo], "short")
    t = time.time()
    m = motion.remote(vid, tasks, stills=[f"{b['id']}.png" for b in beats])
    print(f"motion {time.time() - t:.0f}s: {m['done']} exit {m['exit']}")
    t = time.time()
    res = cut.remote(vid, sc, "short")
    print(f"cut {time.time() - t:.0f}s: {json.dumps({k: v for k, v in res.items() if k != 'path'})}")
    out = Path(__file__).resolve().parents[1] / "data" / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    download(vid, "final.mp4", out / "final.mp4")
    print("wrote", out / "final.mp4")
