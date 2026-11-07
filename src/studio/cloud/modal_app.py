"""The fallback for audio work when Kaggle is out of quota: mastering with word timing. Files live in the `studio-work` volume
under /work/<production>/ between calls, and whisper's weights in `studio-models`.

    PYTHONPATH=src python -m modal deploy src/studio/cloud/modal_app.py
"""
import json
import subprocess
import time
from pathlib import Path

import modal

APP = "studio"

app = modal.App(APP)
models = modal.Volume.from_name("studio-models", create_if_missing=True)
work = modal.Volume.from_name("studio-work", create_if_missing=True)
VOLS = {"/models": models, "/work": work}

voice_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("soundfile", "numpy", "openai-whisper")
    .env({"HF_HOME": "/models/hf"})
    .add_local_python_source("studio")
)


def _vdir(vid: str) -> Path:
    p = Path("/work") / vid
    p.mkdir(parents=True, exist_ok=True)
    return p


@app.function(image=voice_image, volumes=VOLS, timeout=2700, memory=8192, cpu=4, scaledown_window=10)
def narrate(vid: str, files: list[str], gaps: list[float], text: str) -> dict:
    """The narrator's chunks (read by Gemini TTS, see providers.speech) joined with natural pauses, the broadcast chain
    finishes it, whisper gives word timings. Reads /work/<vid>/<files>, writes /work/<vid>/voice.wav + voice.json."""
    import numpy as np
    import soundfile as sf
    import whisper

    from studio.production import reading as V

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


@app.function(image=voice_image, volumes=VOLS, timeout=600)
def cleanup(vid: str) -> None:
    import shutil
    work.reload()
    shutil.rmtree(Path("/work") / vid, ignore_errors=True)
    work.commit()
