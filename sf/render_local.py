"""Client side of the Modal app: every call is gated by the Modal ledger and billed by wall-clock time."""
import io
import time
from pathlib import Path

from PIL import Image

from sf import runtime
from sf import timeline as tl
from sf.style import style_env

APP = "story-factory"
# Modal rates: L40S $1.95/h, memory $0.008/GiB-h, CPU $0.0473/core-h. GPU functions ask for 32 GiB and use ~2 cores.
GPU_PER_S = 1.95 / 3600 + 32 * 0.008 / 3600 + 2 * 0.0473 / 3600
L40S_PER_S = GPU_PER_S
CPU_PER_S = 4 * 0.0473 / 3600 + 16 * 0.008 / 3600  # the cut: 4 cores + 16 GiB
STARTUP_S = 45  # container start plus the idle seconds before it scales down
WAN_RES = {"short": "480x832", "long": "832x480"}
OUT_SIZE = {"short": (1080, 1920), "long": (1920, 1080)}


class BudgetWait(RuntimeError):
    """Not enough Modal credit left this month (below the stop line): wait for the reset."""


def _fn(name: str):
    import modal
    return modal.Function.from_name(APP, name)


def _work():
    import modal
    return modal.Volume.from_name("sf-work", create_if_missing=True)


def call(fn_name: str, est_usd: float, rate: float, *args, **kw):
    led = runtime.ledger()
    if not led.can_modal(est_usd):
        raise BudgetWait(f"modal budget: ${led.modal_left():.2f} left this month, {fn_name} needs ~${est_usd:.2f}")
    led.spend_modal(est_usd, f"{fn_name} (estimate, booked before the call)")
    t0 = time.time()
    try:
        return _fn(fn_name).remote(*args, **kw)
    finally:
        led.spend_modal((time.time() - t0 + STARTUP_S) * rate - est_usd, f"{fn_name} (actual - estimate)")


# ---------- estimates (seconds of GPU time, measured in the spikes) ----------

def est_motion(tasks: list[dict], stills: int = 0) -> float:
    s = 150 + sum(10 + 28 * t["video_length"] / 41 for t in tasks) + 1.5 * stills
    return s * L40S_PER_S


def est_narrate(text: str) -> float:
    """Kokoro on 4 CPU cores: about real time for the voice, plus whisper and the model load."""
    return (120 + 0.6 * len(text.split())) * CPU_PER_S


def est_music(duration: float) -> float:
    return (150 + 0.6 * duration) * L40S_PER_S


def est_keyframes(n: int) -> float:
    return (90 + 3 * n) * L40S_PER_S


def est_depth(n: int) -> float:
    return (60 + 0.5 * n) * GPU_PER_S


def est_cut(seconds: float, kind: str) -> float:
    return (60 + seconds * (1.5 if kind == "short" else 1.0)) * CPU_PER_S


# ---------- files in the work volume ----------

def upload_files(vid: str, files: dict[str, Path]) -> None:
    vol = _work()
    with vol.batch_upload(force=True) as batch:
        for rel, local in files.items():
            batch.put_file(str(local), f"/{vid}/{rel}")


def download(vid: str, name: str, dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as f:
        for chunk in _work().read_file(f"/{vid}/{name}"):
            f.write(chunk)
    return dest


def remove(vid: str, rel: str) -> None:
    try:
        _work().remove_file(f"/{vid}/{rel}")
    except Exception as e:  # already gone is fine
        print("remove:", e)


def cleanup(vid: str) -> None:
    try:
        _work().remove_file(f"/{vid}", recursive=True)
    except Exception as e:  # already gone is fine
        print("cleanup:", e)


# ---------- calls ----------

def _jpeg(path: Path) -> bytes:
    im = Image.open(path).convert("RGB")
    im.thumbnail((512, 512))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def keyframes(jobs: list[dict]) -> dict[str, bytes]:
    payload = [{k: v for k, v in j.items() if k != "refs"} | {"refs": [_jpeg(Path(r)) for r in j["refs"]]}
               for j in jobs]
    return call("keyframes_modal", est_keyframes(len(jobs)), L40S_PER_S, payload)["images"]


def motion_tasks(beats: list[dict], windows: list[float], kind: str) -> list[dict]:
    return [{"model_type": "i2v_2_2_Enhanced_Lightning_v2", "prompt": f"{b['motion']}, {style_env(kind)}",
             "image_prompt_type": "S", "image_start": f"{b['id']}.png", "resolution": WAN_RES[kind],
             "video_length": tl.motion_frames(w), "num_inference_steps": 4, "guidance_scale": 1.0, "seed": 7,
             "output_filename": b["id"], "temporal_upsampling": "rife2"} for b, w in zip(beats, windows)]


def motion(vid: str, tasks: list[dict], kind: str, stills: list[str], upscaler: str = "general") -> dict:
    return call("motion", est_motion(tasks, len(stills)), L40S_PER_S, vid, tasks, upscaler=upscaler,
                size=OUT_SIZE[kind], stills=stills)


def depth(vid: str, keys: list[str]) -> dict:
    return call("depth", est_depth(len(keys)), GPU_PER_S, vid, keys)


def narrate(vid: str, text: str, breaks: list[int] = ()) -> dict:
    return call("narrate", est_narrate(text), CPU_PER_S, vid, text, list(breaks))


def music(vid: str, caption: str, duration: float, name: str, seed: int = 42) -> dict:
    return call("music", est_music(duration), L40S_PER_S, vid, caption, duration, seed=seed, name=name)


def cut(vid: str, plan: dict, kind: str, seconds: float, opts: dict | None = None) -> dict:
    return call("cut", est_cut(seconds, kind), CPU_PER_S, vid, plan, kind, opts or {})
