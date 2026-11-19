"""Directed narration: one voice (Sulafat), but every paragraph carries its own delivery note, the way a director
guides an actor, and the silence after it is chosen by its emotion. Stitched into one track.
Usage: python directed_voice.py <story.json> <out.wav>
story.json: {"persona": "...", "voice": "Sulafat", "lines": [{"text": "...", "how": "...", "pause": 1.2}, ...]}"""
import base64, json, sys, time, urllib.error, urllib.request, wave

import numpy as np

from env import load

MODELS = ["gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
SR = 24000


def tts(text, voice, keys):
    last = None
    for attempt in range(12):                                          # per-minute limits clear; wait them out
        for m in MODELS:
            for k in keys:
                body = {"contents": [{"parts": [{"text": text}]}],
                        "generationConfig": {"responseModalities": ["AUDIO"],
                                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
                req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                             data=json.dumps(body).encode(), headers={"x-goog-api-key": k, "Content-Type": "application/json"})
                try:
                    r = json.load(urllib.request.urlopen(req, timeout=180))
                    pcm = base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
                    return np.frombuffer(pcm, "<i2").astype(np.float32) / 32768
                except urllib.error.HTTPError as e:
                    last = f"{m} {e.code}"
                except Exception as e:
                    last = f"{m} {type(e).__name__}"
        time.sleep(90)
    raise RuntimeError("TTS failed: " + str(last))


def prompt_for(text, how):
    """The short 'Say <how>:' form the TTS models are trained on. Long persona preambles get read aloud."""
    return f"Say {how.strip().rstrip('.')}, like a quiet, intimate storyteller at night:\n{text}"


def speak(text, how, voice, keys, tries=4):
    """One directed line, listened back to: leaked direction is cut out, or the line is said again."""
    from voice_check import clean_take
    a = None
    for _ in range(tries):
        a = trim(tts(prompt_for(text, how), voice, keys))
        a, ok = clean_take(a, text, prompt_for("", how))
        if ok:
            return trim(a)
        print("   take rejected (direction leaked or words missing); saying it again", flush=True)
    raise RuntimeError("no clean take for: " + text[:60])


def trim(a, thr=0.004):
    """Cut the model's own leading/trailing silence so our chosen pauses are the only ones."""
    idx = np.nonzero(np.abs(a) > thr)[0]
    if not len(idx):
        return a
    return a[max(0, idx[0] - int(0.05 * SR)): idx[-1] + int(0.12 * SR)]


def render(story, out):
    keys = load()["GEMINI_KEYS"]
    parts, marks, t = [], [], 0.0
    for i, ln in enumerate(story["lines"]):
        a = speak(ln["text"], ln["how"], story.get("voice", "Sulafat"), keys)
        marks.append({"i": i, "start": round(t, 2), "end": round(t + len(a) / SR, 2), "text": ln["text"]})
        parts += [a, np.zeros(int(ln.get("pause", 0.8) * SR), np.float32)]
        t += len(a) / SR + ln.get("pause", 0.8)
        print(f"line {i + 1}/{len(story['lines'])}: {len(a) / SR:.1f}s  ({ln['how'][:50]})", flush=True)
    y = np.concatenate(parts)
    y = y / max(1e-6, np.abs(y).max()) * 0.9
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    json.dump(marks, open(out.replace(".wav", "_timing.json"), "w"), indent=1)    # for captions
    print("wrote", out, f"{len(y) / SR:.1f}s")


if __name__ == "__main__":
    render(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2])
