"""Drawings on Kaggle's free GPU with the same model as Cloudflare's, FLUX.2 [klein] 4B (Apache-2.0), so they look
alike (16 Nov 2026: the owner chose Kaggle over Modal when Cloudflare's free neurons for the day were gone).

The asks are written into a private kernel, which runs on a T4 in bf16 (fp16 gave NaN on these cards in the old Kaggle
jobs), drawn at most 704x1248 and enlarged to the size asked (a T4 runs out of memory above), and saves PNGs to its output; this waits for it and brings them back. Run it under the Kaggle client:

    KAGGLE_API_TOKEN=... uv run --with kaggle --with six python scripts/kaggle_draw.py   (or import draw())
"""
import json
import tempfile
import time
from pathlib import Path

KERNEL = "mdnuruddinriaz/studio-draw"
POLL_S = 30
PATIENCE_S = 3600

CODE = r'''
import json, os, subprocess, sys
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "transformers", "accelerate"], check=False)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
import torch
from diffusers import Flux2KleinPipeline

ASKS = json.loads(r"""__ASKS__""")
pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()  # 16 GB of weights on a 16 GB card: each part goes to the GPU only while it runs
MOST = 704 * 1248  # pixels a T4 holds: 864x1536 ran out of its 14.5 GB in attention (16 Nov 2026)
for a in ASKS:
    w, h = int(a["width"]), int(a["height"])
    k = min(1.0, (MOST / (w * h)) ** 0.5)
    dw, dh = max(16, int(w * k) // 16 * 16), max(16, int(h * k) // 16 * 16)
    img = pipe(prompt=a["prompt"], width=dw, height=dh, guidance_scale=1.0, num_inference_steps=4,
               generator=torch.Generator(device="cuda").manual_seed(int(a.get("seed", 0)))).images[0]
    if (dw, dh) != (w, h):
        img = img.resize((w, h), 1)  # Lanczos, to the size asked
    img.save(f"/kaggle/working/{a['name']}.png")
    torch.cuda.empty_cache()
    print("drawn", a["name"], flush=True)
'''


def _api():
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    return api


def draw(asks: list[dict], out: Path) -> list[Path]:
    """Each ask {name, prompt, width, height, seed} drawn on Kaggle to out/<name>.png."""
    out.mkdir(parents=True, exist_ok=True)
    api = _api()
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        (folder / "draw.py").write_text(CODE.replace("__ASKS__", json.dumps(asks)), encoding="utf-8")
        (folder / "kernel-metadata.json").write_text(json.dumps({
            "id": KERNEL, "title": KERNEL.split("/")[1], "code_file": "draw.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": True, "enable_tpu": False, "enable_internet": True, "keywords": ["gpu"],
            "dataset_sources": [], "kernel_sources": [], "competition_sources": [], "model_sources": [],
            "machine_shape": "NvidiaTeslaT4"}), encoding="utf-8")
        api.kernels_push(str(folder))
    started = time.time()
    while True:
        time.sleep(POLL_S)
        status = str(getattr(api.kernels_status(KERNEL), "status", "")).lower()
        print("kaggle:", status, flush=True)
        if "complete" in status or "error" in status or "cancel" in status:
            break
        if time.time() - started > PATIENCE_S:
            raise TimeoutError(f"{KERNEL} still {status} after {PATIENCE_S} s")
    api.kernels_output(KERNEL, str(out))
    got = [out / f"{a['name']}.png" for a in asks]
    missing = [p.name for p in got if not p.exists()]
    if missing:
        raise RuntimeError(f"{KERNEL} ended {status} without {missing}; see its log in {out}")
    return got
