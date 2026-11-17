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
SECONDS = 45
AH = "\n".join(["[intro]", "", "[verse]", "Ah", "Ah, ah", "Aaaah", "", "[chorus]", "Ah, ah, ah", "Aaaaah", "", "[verse]", "Ah",
                "Aaaah", "", "[outro]"])
# Round 2, 17 Nov 2026. The owner turned the first five down: not sad, not slow, the voice like a pop song, no medieval
# "aaaa", no melody, no pathos. Built from what Gemini heard in the reels the owner likes (C minor, 60-75 bpm, rubato, a
# pure classical wordless "ah", cathedral reverb, strings drone, sparse piano or guitar). The model's LM no longer
# rewrites the caption (use_cot_caption): its rewrites had turned a lullaby into lo-fi R&B with drums.
LOOKS = {
    "a_medieval_lament": ("slow mournful medieval lament, solo soprano singing a wordless ah vocalise in a pure classical tone "
                          "with little vibrato, vast cathedral reverb, soft sustained strings drone, sparse distant piano notes, "
                          "a wooden flute answering the voice, rubato, no drums, no beat, grief and longing, ancient", 62, "C minor"),
    "b_chant_dorian": ("ancient sorrowful lament like a Gregorian chant, a lone female voice singing one long wordless aaah melody, "
                       "low cello drone, soft piano, breathy flute, very slow, no percussion, solemn and tragic, huge hall reverb",
                       58, "D minor"),
    "c_guitar_adagio": ("very sad cinematic adagio, slow fingerpicked acoustic guitar arpeggios, warm string pad, ethereal solo "
                        "soprano wordless ah vocalise in long legato phrases rising and falling, no drums, haunting and tender",
                        68, "C minor"),
    "d_piano_grief": ("lament for a lost loved one, solo piano playing a simple heartbreaking melody, a distant flute, a soft "
                      "wordless female choir aah swelling behind, slow, no beat, cathedral reverb, grief", 60, "A minor"),
}
SEEDS = (31, 32, 33)
NOT = "pop, pop vocals, r&b, lo-fi, drums, beat, percussion, upbeat, happy, rap, modern pop singer, electronic"
# Round 3, 17 Nov 2026: the owner liked a_medieval_lament_31 ("3 bhalo laglo, etar moto aro banao"). More of the same
# look in four keys, long enough for a whole reel, so one reel's music is not the next's.
CHOSEN = LOOKS["a_medieval_lament"][0]
SECONDS = 70
SAMPLES = {f"lament_{key.split()[0]}_{s}": (CHOSEN, AH, s, bpm, key)
           for key, bpm in (("C minor", 62), ("D minor", 60), ("A minor", 58), ("E minor", 64)) for s in (41, 42, 43)}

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
for name, (caption, lyrics, seed, bpm, key) in json.loads(sys.argv[1]).items():
    params = fit(GenerationParams, task_type="text2music", caption=caption, lyrics=lyrics, instrumental=lyrics == "[Instrumental]",
                 duration=__SECONDS__, seed=seed, inference_steps=8, shift=3.0, vocal_language="unknown", bpm=bpm, keyscale=key,
                 use_cot_caption=False, lm_negative_prompt=__NOT__)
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
        code = CODE.replace("__GEN__", GEN.replace("__SECONDS__", str(SECONDS)).replace("__NOT__", json.dumps(NOT))).replace("__ASKS__", json.dumps(asks))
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
