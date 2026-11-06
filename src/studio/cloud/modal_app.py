"""Work that needs more than the VPS: audio mastering with word timing, and music. Files live in the `sf-work` volume
under /work/<production>/ between calls; the model weights stay in `sf-models`. Those names predate this project, and
renaming them would mean downloading the weights again.

    PYTHONPATH=src modal deploy src/studio/cloud/modal_app.py
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import modal

APP = "studio"
GPU = "L40S"
ACE_COMMIT = "ca1e85fe9430179831e6bc6be790c332190a3866"
TORCH = "torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128"

app = modal.App(APP)
models = modal.Volume.from_name("sf-models", create_if_missing=True)
work = modal.Volume.from_name("sf-work", create_if_missing=True)
VOLS = {"/models": models, "/work": work}

voice_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "espeak-ng", "libsndfile1")
    .pip_install("soundfile", "numpy", "openai-whisper")
    .env({"HF_HOME": "/models/hf"})
    .add_local_python_source("studio")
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
    .add_local_python_source("studio")
)
def _vdir(vid: str) -> Path:
    p = Path("/work") / vid
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------------------------------------------ narration
@app.function(image=voice_image, volumes=VOLS, timeout=2700, memory=8192, cpu=4, scaledown_window=10)
def narrate(vid: str, files: list[str], gaps: list[float], text: str) -> dict:
    """The narrator's chunks (read by Gemini TTS, see providers.speech) joined with natural pauses, the broadcast chain
    finishes it, whisper gives word timings. Reads /work/<vid>/<files>, writes /work/<vid>/voice.wav + voice.json."""
    import numpy as np
    import soundfile as sf
    import whisper

    from studio.media import reading as V

    t0 = time.time()
    work.reload()
    d = _vdir(vid)
    parts, sr = [], None
    for f, gap in zip(files, gaps):
        a, rate = sf.read(d / f, dtype="float32")
        if a.ndim > 1:
            a = a.mean(axis=1)
        if sr not in (None, rate):
            raise ValueError(f"{f}: {rate} Hz, expected {sr}")
        sr = rate
        parts += [V.trim(a, sr), np.zeros(int(sr * gap), np.float32)]
    sf.write("/tmp/raw.wav", np.concatenate(parts), sr)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/raw.wav", "-af", V.CHAIN, "-ar", "48000", "-ac", "1",
                    str(d / "voice.wav")], check=True)
    voice, vsr = sf.read(d / "voice.wav", dtype="float32")
    words = [{"word": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3)}
             for seg in whisper.load_model("base.en", download_root="/models/whisper").transcribe(
                 str(d / "voice.wav"), word_timestamps=True, initial_prompt=text[:800])["segments"]
             for w in seg["words"]]
    meta = {"words": words, "seconds": round(len(voice) / vsr, 3)}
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


@app.function(image=voice_image, volumes=VOLS, timeout=600)
def cleanup(vid: str) -> None:
    import shutil
    work.reload()
    shutil.rmtree(Path("/work") / vid, ignore_errors=True)
    work.commit()
