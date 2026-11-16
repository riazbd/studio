"""Music of our own for the reels (the owner, 16 Nov 2026: soft piano, a flute, a wordless vocal hook). Made with
ACE-Step 1.5 (MIT, code and weights; its output may be used commercially) on Kaggle's free T4, so no track is a
library's and no Facebook claim can take a reel's money. Each sample is ~40 s; the owner chooses by ear:

    uv run python scripts/kaggle_music.py <out dir>
"""
import json
import sys
import tempfile
import time
from pathlib import Path

SLUG = "studio-music"
POLL_S = 30
PATIENCE_S = 6 * 3600  # a T4 can sit hours in Kaggle's queue
SECONDS = 40
HUM = "[intro]\n\n[verse]\nooh ooh ooh\nooh aah\n\n[chorus]\naah aah ooh\nooh ooh aah\n\n[outro]\nooh"
SAMPLES = {  # name: (caption, lyrics, seed)
    "1_piano_flute_female_ooh": ("slow melancholic ambient, soft felt piano, a distant wooden flute melody, breathy wordless female "
                                 "vocalise humming ooh, intimate, reflective, cinematic, 70 bpm, A minor", HUM, 7),
    "2_piano_bansuri_male_hum": ("quiet contemplative, soft grand piano, bamboo flute, low warm wordless male humming, sparse, "
                                 "deep and grave, late night, 66 bpm, D minor", HUM, 8),
    "3_piano_choir_aah": ("emotional cinematic, gentle piano motif, soft wordless choir aahs, airy flute, slow build, hopeful "
                          "ending, 72 bpm, E minor", HUM, 9),
    "4_piano_flute_only": ("soft solo piano and a lonely flute melody, melancholic, reflective, minimal, rain at night, 68 bpm, "
                           "A minor", "[Instrumental]", 10),
    "5_celesta_female_vocalise": ("dreamy lullaby, celesta and soft piano, ethereal wordless female vocalise, faint flute, tender "
                                  "and sad, 64 bpm, F major", HUM, 11),
}

GEN = r'''
import inspect, json, sys
import acestep.gpu_config as gpu_config
# ACE-Step runs a pre-Ampere card (the T4) in float16, which gave NaN latents for every sample with a voice, and reads no
# setting to change it (ACESTEP_DTYPE is only named in its error hint). bfloat16 runs on the T4, as FLUX did: say so.
gpu_config.cuda_supports_bfloat16 = lambda *a, **k: True
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music

def fit(fn, **k):  # only the arguments this version takes
    names = inspect.signature(fn).parameters
    print(fn.__name__, list(names), flush=True)
    return fn(**{a: v for a, v in k.items() if a in names})

ROOT = "/kaggle/working/ACE-Step-1.5"
dit, lm = AceStepHandler(), LLMHandler()
fit(dit.initialize_service, project_root=ROOT, config_path="acestep-v15-turbo", device="cuda", offload_to_cpu=True)
fit(lm.initialize, checkpoint_dir=ROOT + "/checkpoints", lm_model_path="acestep-5Hz-lm-1.7B", backend="pt", device="cuda",
    offload_to_cpu=True)
for name, (caption, lyrics, seed) in json.loads(sys.argv[1]).items():
    params = GenerationParams(task_type="text2music", caption=caption, lyrics=lyrics, instrumental=lyrics == "[Instrumental]",
                              duration=__SECONDS__, seed=seed, inference_steps=8, shift=3.0, vocal_language="en")
    config = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[seed], audio_format="wav")
    r = generate_music(dit, lm, params, config, save_dir="/kaggle/working/raw/" + name)
    if r.success:
        import shutil
        shutil.copy(r.audios[0]["path"], f"/kaggle/working/{name}.wav")
        print("made", name, flush=True)
    else:
        print("failed", name, r.error, flush=True)
'''

CODE = r'''
import subprocess, sys
def sh(c):
    print("$", c, flush=True)
    subprocess.run(c, shell=True, check=True)
sh("pip install -q uv")
sh("cd /kaggle/working && git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git")
sh("cd /kaggle/working/ACE-Step-1.5 && uv sync -q")
open("/kaggle/working/ACE-Step-1.5/gen.py", "w").write(r"""__GEN__""")
open("/kaggle/working/asks.json", "w").write(r"""__ASKS__""")
sh("cd /kaggle/working/ACE-Step-1.5 && uv run python gen.py \"$(cat /kaggle/working/asks.json)\" 2>&1 | grep -v -i 'it/s' | tail -200")
sh("rm -rf /kaggle/working/ACE-Step-1.5 /kaggle/working/raw")
'''


def main(out: Path) -> None:
    from studio.core.errors import QuotaExhausted
    from studio.providers import kaggle
    out.mkdir(parents=True, exist_ok=True)
    asks = {n: v for n, v in SAMPLES.items() if not (out / f"{n}.wav").exists()}
    if asks:
        code = CODE.replace("__GEN__", GEN.replace("__SECONDS__", str(SECONDS))).replace("__ASKS__", json.dumps(asks))
        while True:  # one GPU session at a time: wait for the one running to end
            try:
                kaggle.push([], slug=SLUG, code=code)
                break
            except QuotaExhausted as e:
                print(e, flush=True)
                time.sleep(120)
        started = time.time()
        while True:
            time.sleep(POLL_S)
            status = kaggle.status(SLUG)
            if status != "running" and time.time() - started > kaggle.SETTLE_S:
                break
            if time.time() - started > PATIENCE_S:
                raise TimeoutError(f"{SLUG} still {status} after {PATIENCE_S} s")
        print("kaggle:", status, flush=True)
        with tempfile.TemporaryDirectory() as d:
            kaggle._api().kernels_output(kaggle._kernel(SLUG), d)
            for f in Path(d).iterdir():
                if f.suffix in (".wav", ".log"):
                    f.replace(out / f.name)
    print("have:", sorted(p.name for p in out.glob("*.wav")), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
