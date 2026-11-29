"""The narrator. The story is read in passages of ~250 words (a few scenes each), so the voice keeps one steady
performance instead of changing style every sentence. Every take is listened back to by a speech recogniser:
  - any spoken direction (a leaked instruction) is cut out, or the take is said again;
  - missing words -> said again;
  - too slow -> sped up to a natural audiobook pace (pitch kept);
then the take is split at the exact word boundaries into one clip per scene, with sentence timings for captions.
Progress is saved after every passage, so a quota wait loses nothing."""
import difflib
import json
import os
import re
import subprocess
import wave

import numpy as np

from . import gem

SR = 24000
PACE_MIN, PACE_TARGET = 2.45, 2.65      # words per second: 147 / 159 wpm
LEAD, TAIL = 0.5, 1.2                   # silence before / after a scene's narration inside its shot
MIN_SHOT = 7.0
DIRECTION = ("Read the passage below aloud as a gifted audiobook narrator telling a gripping story: a full, warm, clear "
             "voice at a natural, engaged pace, with real feeling, never whispering, never breathy, never dragging. "
             "The feeling of this passage: {feel}. Read only the passage.")


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))


def _words(audio):
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
    from voice_check import words
    return words(audio, SR)


def _trim(a, thr=0.004):
    idx = np.nonzero(np.abs(a) > thr)[0]
    return a if not len(idx) else a[max(0, idx[0] - int(0.05 * SR)): idx[-1] + int(0.15 * SR)]


def _atempo(a, f):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={f:.4f}", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       input=a.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def write_wav(path, a):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768


def _align(heard, script_words):
    """script word index -> index into heard, for the words that matched."""
    sm = difflib.SequenceMatcher(a=[h[2] for h in heard], b=[_norm(w) for w in script_words], autojunk=False)
    m = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            m[blk.b + k] = blk.a + k
    return m


def take(text, feel, log=print, engine="kokoro"):
    """One clean, well-paced reading of text -> (audio, heard words)."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
    from voice_check import check, cut
    direction = DIRECTION.format(feel=feel)
    want = [w for w in text.split() if _norm(w)]
    for attempt in range(4):
        a = _trim(gem.tts(text, direction=direction, engine=engine))
        leaks, got = check(a, text, direction, SR)
        if leaks:
            a = cut(a, leaks, SR)
            leaks, got = check(a, text, direction, SR)
        if leaks or got < 0.9:
            log(f"   take {attempt + 1} rejected: {'spoken direction' if leaks else f'only {got:.0%} of the words'}")
            continue
        heard = _words(a)
        m = _align(heard, want)
        if len(m) < 2:
            continue
        first, last = heard[min(m.values())], heard[max(m.values())]
        wps = len(m) / max(1.0, last[1] - first[0])
        if wps < PACE_MIN:
            f = min(1.22, PACE_TARGET / wps)
            a = _atempo(a, f)
            heard = _words(a)
            log(f"   pace {wps * 60:.0f} wpm -> x{f:.2f}")
        return a, heard
    raise RuntimeError("no clean take after 4 tries: " + text[:80])


def passages(scenes, max_words=260):
    out, cur, n = [], [], 0
    for s in scenes:
        w = len(s["text"].split())
        if cur and n + w > max_words:
            out.append(cur); cur, n = [], 0
        cur.append(s); n += w
    if cur:
        out.append(cur)
    return out


def _sentences(text):
    return [p.strip() for p in re.findall(r"[^.!?…]+[.!?…]*[\"”’']?\s*", text) if p.strip()] or [text]


def split_take(a, heard, group):
    """Cut a passage's audio into one clip per scene at the silence between scenes; sentence timings per clip."""
    words, owner = [], []
    for si, s in enumerate(group):
        for w in s["text"].split():
            if _norm(w):
                words.append(w); owner.append(si)
    m = _align(heard, words)
    env = np.convolve(np.abs(a), np.ones(240) / 240, "same")
    bounds = [0]
    for si in range(1, len(group)):
        js = [j for j in range(len(words)) if owner[j] == si - 1 and j in m]
        jn = [j for j in range(len(words)) if owner[j] == si and j in m]
        if not js or not jn:
            n_prev = sum(1 for o in owner if o < si)
            bounds.append(int(len(a) * n_prev / len(words))); continue
        t0, t1 = heard[m[max(js)]][1], heard[m[min(jn)]][0]
        i0, i1 = int(t0 * SR), max(int(t0 * SR) + 1, int(t1 * SR))
        bounds.append(i0 + int(np.argmin(env[i0:i1 + 1])) if i1 > i0 else i0)
    bounds.append(len(a))
    clips = []
    for si, s in enumerate(group):
        b0, b1 = bounds[si], bounds[si + 1]
        clip = _trim(a[b0:b1])
        off = b0 / SR + (np.argmax(np.abs(a[b0:b1]) > 0.004) / SR - 0.05 if len(a[b0:b1]) else 0)
        timing, j = [], [k for k in range(len(words)) if owner[k] == si]
        pos = 0
        for snt in _sentences(s["text"]):
            n = len([w for w in snt.split() if _norm(w)])
            idx = [k for k in j[pos:pos + n] if k in m]
            pos += n
            if idx:
                st, en = heard[m[idx[0]]][0] - off, heard[m[idx[-1]]][1] - off
            else:
                st = timing[-1]["end"] if timing else 0.0; en = st + 0.4 * n
            timing.append({"start": round(max(0.0, st), 2), "end": round(min(len(clip) / SR, max(st + 0.3, en)), 2), "text": snt})
        clips.append((clip, timing))
    return clips


def _engine(vj, log):
    """One narrator for the whole episode: Gemini's voice, the only one that sounds like a real storyteller. When its
    daily allowance is spent the episode waits for the next one (a robotic narrator loses the audience); Kokoro reads
    only if Gemini's voice is broken outright. Once chosen, an episode keeps its narrator."""
    used = {v.get("engine", "kokoro") for v in vj.values()}
    if used:
        return used.pop()
    try:
        gem.tts("Hello.", engine="gemini")
        return "gemini"
    except (gem.StepTimeout, gem.QuotaWait):
        raise
    except Exception as e:
        log(f"Gemini's narrator is not available ({type(e).__name__}: {str(e)[:120]}); Kokoro reads this episode")
        return "kokoro"


def narrate(plan, work, save=None, log=print):
    """-> voice.json. work: the episode folder; save(rel_paths) is called after each passage (Drive)."""
    vj_path = os.path.join(work, "voice.json")
    vj = json.load(open(vj_path)) if os.path.exists(vj_path) else {}
    from .story import spoken
    plan = dict(plan, scenes=[dict(s, text=spoken(s["text"])) for s in plan["scenes"]])   # no asterisks read aloud
    engine = _engine(vj, log)
    log("narrator:", engine)
    groups = passages(plan["scenes"], 450 if engine == "gemini" else 260)   # Gemini keeps a long take steady
    for gi, group in enumerate(groups):
        names = [f"scene_{s['id']:03d}" for s in group]
        if all(n in vj and os.path.exists(os.path.join(work, vj[n]["wav"])) for n in names):
            continue
        feel = "; ".join(dict.fromkeys(s["delivery"] for s in group))
        text = "\n\n".join(s["text"] for s in group)
        log(f"passage {gi + 1}/{len(groups)} ({len(text.split())} words): {feel[:80]}")
        a, heard = take(text, feel, log, engine)
        a = a / max(1e-6, np.abs(a).max()) * 0.9
        rels = []
        for name, (clip, timing) in zip(names, split_take(a, heard, group)):
            rel = f"voice/{name}.wav"
            write_wav(os.path.join(work, rel), clip)
            dur = len(clip) / SR
            vj[name] = {"wav": rel, "seconds": round(max(MIN_SHOT, LEAD + dur + TAIL), 2), "lead": LEAD,
                        "timing": timing, "engine": engine}
            rels.append(rel)
        json.dump(vj, open(vj_path, "w"), indent=1)
        if save:
            save(rels + ["voice.json"])
    return vj
