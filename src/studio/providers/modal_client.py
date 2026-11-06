"""Client side of the Modal app: every call is gated by the spend ledger and billed by wall-clock time."""
import time
from pathlib import Path

from studio.core import runtime
from studio.core.errors import BudgetWait

APP = "studio"
# Modal rates: L40S $1.95/h, memory $0.008/GiB-h, CPU $0.0473/core-h. GPU functions ask for 32 GiB and use ~2 cores.
GPU_PER_S = 1.95 / 3600 + 32 * 0.008 / 3600 + 2 * 0.0473 / 3600
CPU_PER_S = 4 * 0.0473 / 3600 + 16 * 0.008 / 3600
STARTUP_S = 45  # container start plus the idle seconds before it scales down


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


def est_narrate(text: str) -> float:
    """Joining the chunks and whisper's word timings on 4 CPU cores."""
    return (90 + 0.3 * len(text.split())) * CPU_PER_S


def est_music(duration: float) -> float:
    return (150 + 0.6 * duration) * GPU_PER_S


def upload_files(pid: str, files: dict[str, Path]) -> None:
    v = _work()
    with v.batch_upload(force=True) as b:
        for rel, p in files.items():
            b.put_file(str(p), f"/{pid}/{rel}")


def download(pid: str, name: str, dest: Path) -> Path:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        for chunk in _work().read_file(f"/{pid}/{name}"):
            f.write(chunk)
    return dest


def narrate(pid: str, files: list[str], gaps: list[float], text: str) -> dict:
    return call("narrate", est_narrate(text), CPU_PER_S, pid, list(files), list(gaps), text)


def music(pid: str, caption: str, duration: float, name: str, seed: int = 42) -> dict:
    return call("music", est_music(duration), GPU_PER_S, pid, caption, duration, seed=seed, name=name)


def cleanup(pid: str) -> None:
    _fn("cleanup").remote(pid)
