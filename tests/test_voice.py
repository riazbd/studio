"""Offline checks for the narrator's timing: the pause the narrator really took between two scenes survives into the
film (no fixed gap replaces it), captions start where the words start, and slow takes are never sped up past x1.10.

Run: python tests/test_voice.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import final, voice

SR = voice.SR


def tone(sec):
    t = np.arange(int(sec * SR)) / SR
    return 0.5 * np.sin(2 * np.pi * 220 * t).astype(np.float32)


# a passage: "alpha" (1.0 s), the narrator's own 0.8 s pause, "beta" (1.0 s)
a = np.concatenate([tone(1.0), np.zeros(int(0.8 * SR), np.float32), tone(1.0)])
heard = [(0.0, 1.0, "alpha"), (1.8, 2.8, "beta")]
group = [{"id": 1, "text": "Alpha."}, {"id": 2, "text": "Beta."}]
clips = voice.split_take(a, heard, group)
c1, c2 = clips[0][0], clips[1][0]
assert abs(len(c1) + len(c2) - len(a)) <= 1, "nothing is cut away between scenes"


def silent(x):
    loud = np.nonzero(np.abs(x) > 0.004)[0]
    return (len(x) - 1 - loud[-1]) / SR, loud[0] / SR


tail1, _ = silent(c1)
_, head2 = silent(c2)
assert abs(tail1 + head2 - 0.8) < 0.02, (tail1, head2)
print("PASS the narrator's own pause between scenes is kept whole")

assert abs(clips[1][1][0]["start"] - head2) < 0.1, (clips[1][1], head2)
print("PASS captions start where the words start")

# in the film, scene 2's clip begins exactly where scene 1's clip ends: the pause is the narrator's, nothing added
vj = {"scene_001": {"wav": "w1", "seconds": round(len(c1) / SR + voice.TAIL, 2), "lead": voice.LEAD, "timing": []},
      "scene_002": {"wav": "w2", "seconds": round(len(c2) / SR + voice.TAIL, 2), "lead": voice.LEAD, "timing": []}}
plan = {"scenes": [{"id": 1}, {"id": 2}]}
import os, tempfile
d = tempfile.mkdtemp()
for n in ("scene_001", "scene_002"):
    open(os.path.join(d, n + ".mp4"), "w").close()
shots, narrs, total = final.timeline(plan, vj, d)
gap = narrs[1]["startAt"] - (narrs[0]["startAt"] + len(c1) / SR)
assert abs(gap) < 0.02, gap
print("PASS no fixed gap is added between scenes")

assert voice.MAX_SPEEDUP == 1.10
print("PASS slow takes are sped up at most x1.10")

# between two passages (two separate takes) a natural paragraph pause is added once
p = voice.pad_passage(tone(1.0))
assert abs(silent(p)[1] - voice.PASSAGE_PAUSE / 2) < 0.02 and abs(silent(p)[0] - voice.PASSAGE_PAUSE / 2) < 0.02
print("PASS each passage carries half a paragraph pause at each end")
# Gemini's narrator hears the direction, with the words to say marked off as the transcript (it used to get none)
from pipeline import gem
sent = {}


def fake_call(model, body, timeout=None):
    sent["body"] = body
    import base64
    return [{"inlineData": {"data": base64.b64encode(np.zeros(2400, "<i2").tobytes()).decode()}}]


gem._call = fake_call
gem.tts("The ship was empty.", direction="Tell it like a storyteller.", engine="gemini")
said = sent["body"]["contents"][0]["parts"][0]["text"]
assert "Tell it like a storyteller." in said and said.rstrip().endswith("TRANSCRIPT\nThe ship was empty."), said
gem.tts("The ship was empty.", engine="gemini")
assert sent["body"]["contents"][0]["parts"][0]["text"] == "The ship was empty."
print("PASS the narrator hears the direction; the words to say are marked as the transcript")
print("ALL VOICE TESTS PASSED")
