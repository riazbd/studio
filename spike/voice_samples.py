"""Short narration samples in several Kokoro voices, so the owner can pick one by ear."""
import numpy as np, soundfile as sf
from kokoro import KPipeline

TEXT = ("The rain started just after four. Mira didn't mind. "
        "She made a cup of tea she knew she would forget to drink, "
        "and sat by the window where the old cat was already asleep. "
        "Somewhere out there, her mother used to say, rain was the sky remembering something. "
        "Mira never asked what. Tonight, for the first time, she thought she knew.")
VOICES = {"a_heart_female_US": ("a", "af_heart"), "b_bella_female_US": ("a", "af_bella"),
          "c_emma_female_UK": ("b", "bf_emma"), "d_george_male_UK": ("b", "bm_george"), "e_michael_male_US": ("a", "am_michael")}
pipes = {}
for name, (lang, v) in VOICES.items():
    p = pipes.setdefault(lang, KPipeline(lang_code=lang))
    audio = np.concatenate([a for _, _, a in p(TEXT, voice=v, speed=0.9)])
    sf.write(f"../test-results/voices/{name}.wav", audio, 24000)
    print(name, f"{len(audio) / 24000:.1f}s")
