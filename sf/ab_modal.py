"""Quality A/B renders (spec section 5), as a separate Modal app so production deploys stay lean.

    modal run sf/ab_modal.py::motion_ab      # upscaler (general vs anime) and Wan 480p vs 720p on 3 Hachiko beats
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import modal

from sf.modal_app import VOLS, _esrgan, _sr, models, wan_image, work

app = modal.App("story-factory-ab")


def _wan(tasks: list[dict], out_dir: str) -> float:
    t0 = time.time()
    Path("/tmp/ab_tasks.json").write_text(json.dumps(tasks))
    subprocess.run([sys.executable, "wgp.py", "--process", "/tmp/ab_tasks.json", "--output-dir", out_dir, "--attention",
                    "sdpa", "--profile", "3", "--verbose", "1"], cwd="/app", check=False)
    return time.time() - t0


def _frames(path: str, picks=(0.2, 0.55, 0.9)) -> list:
    import cv2
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    out = []
    for p in picks:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * p))
        ok, f = cap.read()
        if ok:
            out.append(f)
    return out


@app.function(image=wan_image, gpu="L40S", volumes=VOLS, timeout=3 * 3600, memory=32768)
def motion_ab(vid: str, tasks: list[dict]) -> dict:
    import cv2

    work.reload()
    os.makedirs("/models/ckpts", exist_ok=True)
    if not os.path.islink("/app/ckpts"):
        shutil.rmtree("/app/ckpts", ignore_errors=True)
        os.symlink("/models/ckpts", "/app/ckpts")
    d = Path("/work") / vid
    for t in tasks:
        t["image_start"] = str(d / "keys" / t["image_start"])
    t480 = [dict(t, resolution="480x832") for t in tasks]
    t720 = [dict(t, resolution="720x1280", output_filename=t["output_filename"] + "_720") for t in tasks]
    times = {"wan480_s": _wan(t480, "/tmp/g480")}
    times["wan720_s"] = _wan(t720, "/tmp/g720")
    models.commit()
    nets = {k: _esrgan(k) for k in ("general", "anime")}
    out, clips = {}, {}
    for t in tasks:
        name = t["output_filename"]
        raw480 = max(glob.glob(f"/tmp/g480/**/{name}*.mp4", recursive=True), key=os.path.getsize)
        raw720 = max(glob.glob(f"/tmp/g720/**/{name}_720*.mp4", recursive=True), key=os.path.getsize)
        variants = {}
        for k, net in nets.items():
            variants[f"480+{k}"] = [_sr(net, f, (1080, 1920)) for f in _frames(raw480)]
            variants[f"720+{k}"] = [_sr(net, f, (1080, 1920)) for f in _frames(raw720)]
        variants["720+lanczos"] = [cv2.resize(f, (1080, 1920), interpolation=cv2.INTER_LANCZOS4) for f in _frames(raw720)]
        out[name] = {v: [cv2.imencode(".png", f)[1].tobytes() for f in fs] for v, fs in variants.items()}
        clips[name] = {"480": Path(raw480).read_bytes(), "720": Path(raw720).read_bytes()}
    return {"frames": out, "clips": clips, **{k: round(v) for k, v in times.items()}}


@app.local_entrypoint()
def motion_ab_stage(beats: str = "b02,b05,b14"):
    from sf.render_local import motion_tasks, upload_files

    spike = Path(__file__).resolve().parents[2] / "spike"
    plan = json.loads((spike / "plan_v3.json").read_text(encoding="utf-8"))
    picks = json.loads((spike / "out3" / "picks.json").read_text())
    chosen = [b for b in plan["beats"] if b["id"] in beats.split(",")]
    vid = "ab-motion"
    upload_files(vid, {f"keys/{b['id']}.png": spike / "out3" / "keys" / picks[b["id"]] for b in chosen})
    tasks = motion_tasks(chosen, [3.0] * len(chosen), "short")
    res = motion_ab.remote(vid, tasks)
    out = Path(__file__).resolve().parents[1] / "data" / "ab" / "motion"
    out.mkdir(parents=True, exist_ok=True)
    for name, variants in res["frames"].items():
        for v, frames in variants.items():
            for k, png in enumerate(frames):
                (out / f"{name}_{v.replace('+', '_')}_{k}.png").write_bytes(png)
        for r, data in res["clips"][name].items():
            (out / f"{name}_raw{r}.mp4").write_bytes(data)
    print(json.dumps({k: v for k, v in res.items() if k.endswith("_s")}), "clips", len(tasks))
