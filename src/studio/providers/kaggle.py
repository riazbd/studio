"""Drawings on Kaggle's free T4 when Cloudflare's daily neurons are spent (the owner, 16 Nov 2026: one film's drawings
are most of a day's allowance, so three films a week would wait). The same model as Cloudflare's, FLUX.2 [klein] 4B
(Apache-2.0), and the same style words, so the channel's look does not change with the machine.

A run is slow to start (a few minutes to install and load), so a film's missing drawings go in one run, and the film
waits (QuotaExhausted) while it draws: the engine tries again each tick, and the next try brings the pictures home. One
run at a time for the whole line; a run that fails is tried again, three times, then the film waits for tomorrow's
Cloudflare allowance as before.

On the T4 a picture is drawn at most 704x1248 (576x1024 with a reference) and enlarged to the size asked: 864x1536 ran
out of its 14.5 GB in attention. bf16, as fp16 gave NaN on these cards."""
import base64
import io
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

from studio.core import jsonio, runtime, settings
from studio.core.errors import QuotaExhausted

SLUG = "studio-line-draw"
TRIES = 3
SETTLE_S = 120  # just after a push the status may still be the last run's
STALE_S = 3 * 3600  # a run its film never came back for frees the line after this
JOB = "kaggle.json"  # in the film's assets folder: the run its drawings are in
REF_SIDE = 640  # a reference picture is sent this long on its long side: enough for a face, small for the T4
_LOCK = threading.Lock()

CODE = r'''
import json, os, subprocess, sys
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "transformers", "accelerate"], check=False)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=False)
import torch
from diffusers import Flux2KleinPipeline

ASKS = json.loads(r"""__ASKS__""")
import base64, io
from PIL import Image
REFS = {k: Image.open(io.BytesIO(base64.b64decode(v))).convert("RGB") for k, v in json.loads(r"""__REFS__""").items()}
pipe = Flux2KleinPipeline.from_pretrained("black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()  # 16 GB of weights on a 16 GB card: each part goes to the GPU only while it runs
MOST = 704 * 1248
MOST_WITH_REF = 576 * 1024  # a reference picture's tokens share the same attention
for a in ASKS:
    w, h = int(a["width"]), int(a["height"])
    refs = [REFS[r] for r in a.get("refs") or []]
    k = min(1.0, ((MOST_WITH_REF if refs else MOST) / (w * h)) ** 0.5)
    dw, dh = max(16, int(w * k) // 16 * 16), max(16, int(h * k) // 16 * 16)
    try:
        img = pipe(image=refs or None, prompt=a["prompt"], width=dw, height=dh, guidance_scale=1.0, num_inference_steps=4,
                   generator=torch.Generator(device="cuda").manual_seed(int(a.get("seed", 0)))).images[0]
    except Exception as e:  # one picture the model will not make costs only itself
        print("failed", a["name"], e, flush=True)
        continue
    if (dw, dh) != (w, h):
        img = img.resize((w, h), 1)  # Lanczos, to the size asked
    img.save(f"/kaggle/working/{a['name']}.png")
    torch.cuda.empty_cache()
    print("drawn", a["name"], flush=True)
'''


def ready() -> bool:
    c = runtime.cfg()
    return bool(c.kaggle_user and c.kaggle_token)


def _kernel(slug: str = SLUG) -> str:
    return f"{runtime.cfg().kaggle_user}/{slug}"


def _api():
    return settings.kaggle_client(runtime.cfg())


def _ref(path) -> str:
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((REF_SIDE, REF_SIDE))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


def push(asks: list[dict], refs: dict | None = None, slug: str = SLUG, code: str | None = None) -> None:
    """Starts a run drawing each ask {name, prompt, width, height, seed, refs?} to <name>.png in its output (or running
    code of its own). Kaggle answers a refusal (one GPU session at a time, the week's hours spent) without raising: a
    refused run is a wait, never a run started."""
    if code is None:
        code = CODE.replace("__ASKS__", json.dumps(asks)).replace("__REFS__", json.dumps({k: _ref(p) for k, p in (refs or {}).items()}))
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        (folder / "draw.py").write_text(code, encoding="utf-8")
        (folder / "kernel-metadata.json").write_text(json.dumps({
            "id": _kernel(slug), "title": slug, "code_file": "draw.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": True, "enable_tpu": False, "enable_internet": True, "keywords": ["gpu"],
            "dataset_sources": [], "kernel_sources": [], "competition_sources": [], "model_sources": [],
            "machine_shape": "NvidiaTeslaT4"}), encoding="utf-8")
        answer = _api().kernels_push(str(folder))
    refused = "no answer" if answer is None else getattr(answer, "error", None)
    if refused:
        raise QuotaExhausted(f"Kaggle would not start a run: {refused}"[:300])


def status(slug: str = SLUG) -> str:
    """running, complete or failed."""
    s = str(getattr(_api().kernels_status(_kernel(slug)), "status", "")).lower()
    if "complete" in s:
        return "complete"
    return "failed" if ("error" in s or "cancel" in s) else "running"


def fetch(out: Path, names: list[str], slug: str = SLUG) -> list[str]:
    """Brings the run's pictures named here into out; the names that came."""
    with tempfile.TemporaryDirectory() as d:
        _api().kernels_output(_kernel(slug), d)
        came = [n for n in dict.fromkeys(names) if (Path(d) / f"{n}.png").exists()]  # two shots may ask one picture
        for n in came:
            shutil.move(str(Path(d) / f"{n}.png"), str(Path(out) / f"{n}.png"))
    return came


def draw(asks: list[dict], out: Path, refs: dict | None = None, slug: str = SLUG, poll_s: int = 30, patience_s: int = 3600) -> list[Path]:
    """Draws and waits (the sheets in scripts/): each ask to out/<name>.png."""
    out.mkdir(parents=True, exist_ok=True)
    push(asks, refs, slug)
    started = time.time()
    while True:
        time.sleep(poll_s)
        st = status(slug)
        print("kaggle:", st, flush=True)
        if st != "running" and time.time() - started > SETTLE_S:
            break
        if time.time() - started > patience_s:
            raise TimeoutError(f"{slug} still running after {patience_s} s")
    fetch(out, [a["name"] for a in asks], slug)
    got = [out / f"{a['name']}.png" for a in asks]
    missing = [p.name for p in got if not p.exists()]
    if missing:
        raise RuntimeError(f"{slug} ended {st} without {missing}")
    return got


def make(folder: Path, asks: list[dict]) -> None:
    """Returns once every ask {name, prompt, width, height, seed} is folder/<name>.png. Until then it raises QuotaExhausted:
    the film waits while Kaggle draws, and the engine's next try collects the pictures."""
    folder = Path(folder)
    want = list({a["name"]: a for a in asks if not (folder / f"{a['name']}.png").exists()}.values())  # one picture asked twice is drawn once
    if not want:
        return
    if not ready():
        raise QuotaExhausted("cloudflare daily neuron budget exhausted")
    line = runtime.cfg().data_dir / "kaggle_line.json"
    with _LOCK:
        job = jsonio.read(folder / JOB, {}) or {}
        if job.get("pushed"):
            if time.time() - job["pushed"] < SETTLE_S:
                raise QuotaExhausted(f"Kaggle is drawing {len(job['asks'])} pictures for this film")
            st = status()
            if st == "running":
                raise QuotaExhausted(f"Kaggle is drawing {len(job['asks'])} pictures for this film")
            names = [a["name"] for a in job["asks"]]
            came = fetch(folder, names) if st == "complete" else []
            if len(came) < len(names):
                job["failed"] = job.get("failed", 0) + 1
            job["pushed"] = None
            jsonio.write(folder / JOB, job)
            line.unlink(missing_ok=True)
            want = [a for a in asks if not (folder / f"{a['name']}.png").exists()]
            if not want:
                return
        if job.get("failed", 0) >= TRIES:
            raise QuotaExhausted(f"cloudflare's neurons are spent and Kaggle failed {TRIES} times: waiting for tomorrow's allowance")
        other = jsonio.read(line, {}) or {}
        if other.get("folder") not in (None, str(folder)) and time.time() - other.get("at", 0) < STALE_S:
            raise QuotaExhausted("Kaggle is drawing for another film")
        push(want)
        jsonio.write(folder / JOB, {"asks": want, "pushed": time.time(), "failed": job.get("failed", 0)})
        jsonio.write(line, {"folder": str(folder), "at": time.time()})
    raise QuotaExhausted(f"sent {len(want)} drawings to Kaggle")
