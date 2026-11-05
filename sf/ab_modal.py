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

from sf.modal_app import VOLS, _esrgan, _sr, models, qwen_image, wan_image, work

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


ANISORA = {
    "model": {
        "name": "AniSora V3.2 14B (Kijai fp8) + Lightning 4-step",
        "architecture": "i2v_2_2",
        "description": "Bilibili Index-AniSora V3.2 (Apache-2.0), an anime finetune of Wan 2.2 I2V, with the lightx2v "
                       "4-step LoRA so it costs the same as the Enhanced Lightning baseline.",
        "URLs": ["https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main/I2V/AniSora/"
                 "Wan2_2-I2V_AniSoraV3_2_HIGH_14B_fp8_e4m3fn_scaled_KJ.safetensors"],
        "URLs2": ["https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main/I2V/AniSora/"
                  "Wan2_2-I2V_AniSoraV3_2_LOW_14B_fp8_e4m3fn_scaled_KJ.safetensors"],
        "loras": ["https://huggingface.co/lightx2v/Wan2.2-Lightning/resolve/main/"
                  "Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/high_noise_model.safetensors",
                  "https://huggingface.co/lightx2v/Wan2.2-Lightning/resolve/main/"
                  "Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/low_noise_model.safetensors"],
        "loras_multipliers": ["1;0", "0;1"],
        "group": "wan2_2",
    },
    "guidance_phases": 2, "switch_threshold": 900, "guidance_scale": 1, "guidance2_scale": 1, "flow_shift": 5,
    "num_inference_steps": 4,
}


@app.function(image=wan_image, gpu="L40S", volumes=VOLS, timeout=3 * 3600, memory=32768)
def anisora_ab(vid: str, tasks: list[dict], which: tuple = ("base", "anisora")) -> dict:
    """Same keyframes and prompts through Enhanced Lightning (baseline) and AniSora V3.2 + Lightning LoRA."""
    work.reload()
    for link, target in (("/app/ckpts", "/models/ckpts"), ("/app/loras", "/models/loras")):
        os.makedirs(target, exist_ok=True)
        if not os.path.islink(link):
            shutil.rmtree(link, ignore_errors=True)
            os.symlink(target, link)
    os.makedirs("/app/finetunes", exist_ok=True)
    Path("/app/finetunes/i2v_2_2_anisora_v32.json").write_text(json.dumps(ANISORA, indent=1))
    d = Path("/work") / vid
    for t in tasks:
        t["image_start"] = str(d / "keys" / t["image_start"])
    times = {}
    for name, model in (("base", "i2v_2_2_Enhanced_Lightning_v2"), ("anisora", "i2v_2_2_anisora_v32")):
        if name not in which:
            continue
        run = [dict(t, model_type=model, output_filename=f"{t['output_filename']}_{name}") for t in tasks]
        times[f"{name}_s"] = _wan(run, f"/tmp/g_{name}")
        models.commit()
    (d / "ab").mkdir(parents=True, exist_ok=True)
    done = []
    for f in glob.glob("/tmp/g_*/**/*.mp4", recursive=True):
        shutil.copy(f, d / "ab" / os.path.basename(f))
        done.append(os.path.basename(f))
    work.commit()
    return {"times": times, "clips": sorted(done)}


tts_ab_image = (modal.Image.debian_slim(python_version="3.11")
                .apt_install("ffmpeg", "espeak-ng", "git")
                .pip_install("chatterbox-tts", "kokoro>=0.9.4", "misaki[en]", "soundfile", "numpy")
                .env({"HF_HOME": "/models/hf"}))


def _paragraphs(text: str, max_words: int = 55) -> list[str]:
    """Sentence groups of up to max_words, so the model reads with paragraph-level intonation."""
    import re
    out, cur = [], []
    for s in [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]:
        if cur and len(" ".join(cur + [s]).split()) > max_words:
            out.append(" ".join(cur))
            cur = []
        cur.append(s)
    return out + ([" ".join(cur)] if cur else [])


@app.function(image=tts_ab_image, gpu="L40S", volumes=VOLS, timeout=1800)
def voices_open(text: str) -> dict:
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    out = {}
    kp = KPipeline(lang_code="b")  # British English voices
    for voice in ("bm_george",):
        a = np.concatenate([np.asarray(r.audio) for r in kp(text, voice=voice, speed=0.92)])
        sf.write(f"/tmp/kokoro_{voice}.wav", a, 24000)
        out[f"kokoro_{voice}"] = Path(f"/tmp/kokoro_{voice}.wav").read_bytes()
    ka = KPipeline(lang_code="a")
    a = np.concatenate([np.asarray(r.audio) for r in ka(text, voice="am_michael", speed=0.92)])
    sf.write("/tmp/kokoro_am_michael.wav", a, 24000)
    out["kokoro_am_michael"] = Path("/tmp/kokoro_am_michael.wav").read_bytes()
    from chatterbox.tts import ChatterboxTTS
    model = ChatterboxTTS.from_pretrained(device="cuda")
    models.commit()
    parts = []
    for i, p in enumerate(_paragraphs(text, 40)):
        wav = model.generate(p, audio_prompt_path="/tmp/kokoro_bm_george.wav", exaggeration=0.5, cfg_weight=0.45)
        parts += [wav.squeeze(0).cpu().numpy(), np.zeros(int(model.sr * 0.55), np.float32)]
    sf.write("/tmp/chatterbox.wav", np.concatenate(parts), model.sr)
    out["chatterbox_george"] = Path("/tmp/chatterbox.wav").read_bytes()
    return out


@app.function(image=qwen_image, gpu="L40S", volumes=VOLS, timeout=1800)
def voices_qwen(text: str) -> dict:
    """The current narrator, read sentence by sentence (as in production) and by paragraph."""
    import re

    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    ref_wav, ref_txt = Path("/models/narrator/ref.wav"), Path("/models/narrator/ref.txt")
    base = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cuda:0", dtype=torch.bfloat16,
                                         attn_implementation="sdpa")
    ref, rsr = sf.read(ref_wav, dtype="float32")
    prompt = base.create_voice_clone_prompt(ref_audio=(ref, rsr), ref_text=ref_txt.read_text().strip(),
                                            x_vector_only_mode=False)
    out = {}
    for tag, chunks, gap in (("qwen_sentences", [s for s in re.split(r"(?<=[.!?])\s+", text) if s], 0.28),
                             ("qwen_paragraphs", _paragraphs(text), 0.6)):
        parts, sr = [], 24000
        for i, c in enumerate(chunks):
            torch.manual_seed(1000 + i)
            w, sr = base.generate_voice_clone(text=c, language="English", voice_clone_prompt=prompt)
            parts += [np.asarray(w[0], np.float32), np.zeros(int(sr * gap), np.float32)]
        sf.write(f"/tmp/{tag}.wav", np.concatenate(parts), sr)
        out[tag] = Path(f"/tmp/{tag}.wav").read_bytes()
    return out
