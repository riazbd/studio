"""Narrate every scene of an episode with the chosen voice (directed, line by line). The narration decides how
long each shot lasts. Usage: python produce_voice.py <episode_dir>"""
import json
import os
import sys
import wave

import numpy as np

from directed_voice import SR, speak
from env import load

PERSONA = ("You are a warm, intimate storyteller telling a dark, quiet, true-feeling story to one listener late at night. "
           "Never theatrical or announcer-like; human, restrained, with natural breaths.")
LEAD, TAIL, MIN_SHOT = 0.8, 1.2, 8.0


def recover_timing(wav, lines):
    """Line timings of an existing narration: the lines were joined with silent pauses, so find the silences."""
    with wave.open(wav) as w:
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    env = np.convolve(np.abs(y), np.ones(480) / 480, "same") > 0.003
    gaps, i, n = [], 0, len(env)
    while i < n:
        if not env[i]:
            j = i
            while j < n and not env[j]:
                j += 1
            if (j - i) / SR >= 0.45 and i > 0 and j < n:
                gaps.append((i, j))
            i = j
        else:
            i += 1
    gaps = sorted(gaps, key=lambda g: g[1] - g[0], reverse=True)[:len(lines) - 1]
    cuts = sorted(gaps)
    starts = [0] + [g[1] for g in cuts]
    ends = [g[0] for g in cuts] + [n]
    if len(starts) != len(lines):                                       # fall back: share time by text length
        total = sum(len(l["text"]) for l in lines); t = 0.0; marks = []
        for l in lines:
            d = n / SR * len(l["text"]) / total
            marks.append({"start": round(t, 2), "end": round(t + d, 2), "text": l["text"]}); t += d
        return y, marks
    return y, [{"start": round(a / SR, 2), "end": round(b / SR, 2), "text": l["text"]} for a, b, l in zip(starts, ends, lines)]


def main(ep):
    plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
    vdir = os.path.join(ep, "voice")
    os.makedirs(vdir, exist_ok=True)
    keys = load()["GEMINI_KEYS"]
    voice = plan.get("voice", "Sulafat")
    out = {}
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        wav = os.path.join(vdir, name + ".wav")
        if os.path.exists(wav):                                         # resume: already narrated
            y, marks = recover_timing(wav, s["lines"])
            dur = len(y) / SR
            out[name] = {"wav": f"voice/{name}.wav", "seconds": round(max(MIN_SHOT, LEAD + dur + TAIL), 2), "lead": LEAD, "timing": marks}
            continue
        parts, marks, t = [], [], 0.0
        for ln in s["lines"]:
            a = speak(ln["text"], ln["how"], voice, keys)
            marks.append({"start": round(t, 2), "end": round(t + len(a) / SR, 2), "text": ln["text"]})
            parts += [a, np.zeros(int(ln["pause"] * SR), np.float32)]
            t += len(a) / SR + ln["pause"]
        y = np.concatenate(parts)
        peak = np.abs(y).max()
        y = y / max(peak, 1e-6) * 0.9
        with wave.open(wav, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((y * 32767).astype("<i2").tobytes())
        dur = len(y) / SR
        out[name] = {"wav": f"voice/{name}.wav", "seconds": round(max(MIN_SHOT, LEAD + dur + TAIL), 2), "lead": LEAD, "timing": marks}
        print(f"{name}: {dur:5.1f}s narration -> shot {out[name]['seconds']}s", flush=True)
    json.dump(out, open(os.path.join(ep, "voice.json"), "w"), indent=1)
    print("total", round(sum(v["seconds"] for v in out.values()) / 60, 1), "min")


if __name__ == "__main__":
    main(sys.argv[1])
