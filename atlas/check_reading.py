"""Word-for-word check of every narration chunk: Gemini transcribes it, and every difference from the script is printed."""
import base64
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

import imageio_ffmpeg
import requests
import subprocess

from sf import llm, runtime

VO = Path("data/maps/sandhills/audio/vo")
c = runtime.cfg()
keys = [k for k in (c.gemini_key, c.gemini_key2) if k]


def small(p):
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-i", str(p), "-ac", "1", "-ar", "16000", "-f", "wav", "-"],
                          capture_output=True, check=True).stdout


def norm(s):
    return [t for t in (re.sub(r"[^a-z0-9]", "", w.lower()) for w in s.replace("-", " ").split()) if t]


for wav in sorted(VO.glob("*.wav")):
    want = (VO / (wav.name + ".txt")).read_text(encoding="utf-8")
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(small(wav)).decode()}},
                                    {"text": "Transcribe this narration word for word, exactly as spoken, including any repeated, added or wrong "
                                             "words. Write every number in words, as spoken, never in digits. Plain text only."}]}],
            "generationConfig": {"temperature": 0}}
    said = None
    for m in llm.GEMINI_MODELS:
        for k in keys:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  headers={"x-goog-api-key": k}, json=body, timeout=90)
            except requests.RequestException:
                continue
            if r.status_code == 200:
                said = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                break
        if said:
            break
    if not said:
        print(wav.name, "NO TRANSCRIPT", file=sys.stderr)
        continue
    a, b = norm(want), norm(said)
    ops = [o for o in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    print(wav.name, "words", len(a), "diffs", len(ops))
    for op, i1, i2, j1, j2 in ops:
        print("   ", op, "| script:", " ".join(a[max(0, i1 - 3):i2 + 2]), "| heard:", " ".join(b[max(0, j1 - 3):j2 + 2]))
