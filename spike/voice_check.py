"""Listen back to every narration take: a local speech recogniser (faster-whisper) transcribes it and lines it up
against the words that should have been spoken. Speech that is not in the script and sounds like the direction
(persona, delivery note, "read only the words...") is a leaked instruction: it is cut out, or the take is rejected.
Usage: python voice_check.py <episode_dir> [--fix]     (scan an episode; --fix cuts leaks out of the wavs)"""
import difflib
import re

import numpy as np

SR = 24000
_M = {}


def _model():
    if "m" not in _M:
        from faster_whisper import WhisperModel
        _M["m"] = WhisperModel("small.en", device="cpu", compute_type="int8")
    return _M["m"]


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))


def words(audio, sr=SR):
    a = audio if sr == 16000 else np.interp(np.arange(int(len(audio) * 16000 / sr)) / 16000,
                                             np.arange(len(audio)) / sr, audio).astype(np.float32)
    segs, _ = _model().transcribe(a, language="en", word_timestamps=True, beam_size=5, vad_filter=False,
                                  condition_on_previous_text=False)
    return [(w.start, w.end, _norm(w.word)) for s in segs for w in (s.words or []) if _norm(w.word)]


def check(audio, script, direction, sr=SR):
    """-> (spans of leaked speech in seconds, share of the script that was heard)."""
    heard = words(audio, sr)
    want = [_norm(w) for w in script.split() if _norm(w)]
    vocab = {_norm(w) for w in direction.split() if len(_norm(w)) > 2} - set(want)
    sm = difflib.SequenceMatcher(a=[h[2] for h in heard], b=want, autojunk=False)
    leaks, got = [], 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            got += i2 - i1
            continue
        if tag in ("insert",):
            continue
        run = heard[i1:i2]
        extra = (i2 - i1) - (j2 - j1)                                   # words spoken beyond the script
        hit = sum(h[2] in vocab for h in run)
        if extra >= 3 and hit >= max(2, 0.4 * len(run)):
            leaks.append((run[0][0], run[-1][1]))
    return leaks, got / max(1, len(want))


def cut(audio, spans, sr=SR):
    """Remove the leaked speech, snapping each cut to the quietest point nearby so no word is clipped."""
    env = np.convolve(np.abs(audio), np.ones(240) / 240, "same")
    keep = np.ones(len(audio), bool)
    for a, b in spans:
        i, j = int(a * sr), int(b * sr)
        w = int(0.25 * sr)
        lo = max(0, i - w); i = lo + int(np.argmin(env[lo:i + 1])) if i > lo else i
        hi = min(len(audio), j + w); j = j + int(np.argmin(env[j:hi])) if hi > j else j
        keep[i:j] = False
    out = audio[keep]
    return out


def clean_take(audio, script, direction, sr=SR):
    """-> (audio, ok). ok is False when the take is unusable even after cutting (then generate it again)."""
    leaks, got = check(audio, script, direction, sr)
    if leaks:
        audio = cut(audio, leaks, sr)
        leaks2, got = check(audio, script, direction, sr)
        if leaks2:
            return audio, False
    return audio, got >= 0.8


if __name__ == "__main__":
    import json, os, sys, wave
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from produce_voice import PERSONA, recover_timing
    ep = sys.argv[1]
    plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
    bad = []
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        wav = os.path.join(ep, "voice", name + ".wav")
        with wave.open(wav) as w:
            y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        script = " ".join(l["text"] for l in s["lines"])
        direction = PERSONA + " " + " ".join(l["how"] for l in s["lines"]) + " For this passage Read only the words after the colon, nothing else"
        leaks, got = check(y, script, direction)
        print(f"{name}: heard {got:.0%} of script, leaks {[(round(a, 1), round(b, 1)) for a, b in leaks]}", flush=True)
        if leaks:
            bad.append(name)
            if "--fix" in sys.argv:
                y2 = cut(y, leaks)
                with wave.open(wav, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                    w.writeframes((np.clip(y2, -1, 1) * 32767).astype("<i2").tobytes())
                print(f"   cut {len(y) / SR - len(y2) / SR:.1f}s", flush=True)
    print("leaky scenes:", bad)
