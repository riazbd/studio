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

# Gemini's take can open with a 10 ms pop and close with 150 ms of near-full-scale noise after the last word (ep014:
# at every passage edge, heard as a click-click at a scene change); both are cut away, a real last word is not
rng = np.random.default_rng(1)
gap = lambda s: np.zeros(int(s * SR), np.float32)
pop = np.array([0.516, 0.494, -0.44, 0.004, 0.46, 0.488, 0.769, 0.228], np.float32)     # ep014's, sample for sample
hiss = rng.uniform(-0.006, 0.006, int(0.04 * SR)).astype(np.float32)                  # the room tone after it
crackle = np.clip(rng.normal(0, 0.42, int(0.15 * SR)), -0.9, 0.9).astype(np.float32)        # rms/peak 0.47, as heard
word = tone(0.3)
raw = np.concatenate([gap(0.35), pop, gap(0.003), hiss, gap(0.02), tone(2.0), gap(0.2), word, gap(0.22), crackle, gap(0.05)])
out = voice._trim(raw)
cut = lambda x: np.abs(x).max()
assert len(out) < len(raw) - int(0.3 * SR), len(out) / SR
assert cut(out[:int(0.06 * SR)]) < 0.55, "the opening pop is gone"
assert cut(out[-int(0.12 * SR):]) < 0.05, "the closing crackle is gone"
assert abs(len(out) / SR - (0.05 + 2.0 + 0.2 + 0.3 + 0.15)) < 0.03, len(out) / SR      # the short last word stays
assert abs(out[0]) < 0.01 and abs(out[-1]) < 0.01, "both ends fade from and to silence"
print("PASS a take's opening pop and closing crackle are cut away; a short last word stays")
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

# Gemini can send its audio as a WAV file rather than raw samples: its header ("RIFF....WAVEfmt ") was played as
# sound, a pop at the start of every passage (ep014); only the samples of the data chunk are the voice
import base64
import io
import wave
pcm = (tone(0.5) * 32767).astype("<i2")
buf = io.BytesIO()
with wave.open(buf, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm.tobytes())
blob = buf.getvalue() + b"LIST" + (64).to_bytes(4, "little") + bytes(range(64))       # a trailing metadata chunk
gem._call = lambda model, body, timeout=None: [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(blob).decode()}}]
got = gem.tts("x", engine="gemini")
assert len(got) == len(pcm) and np.allclose(got, pcm / 32768, atol=1e-6), (len(got), len(pcm))
gem._call = lambda model, body, timeout=None: [{"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000",
                                                                "data": base64.b64encode(pcm.tobytes()).decode()}}]
assert len(gem.tts("x", engine="gemini")) == len(pcm)
print("PASS audio sent as a WAV file is read from its data chunk; raw samples as before")
print("ALL VOICE TESTS PASSED")
