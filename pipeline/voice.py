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
LEAD, TAIL = 0.0, 1.0                   # a scene's clip starts its shot; the tail is the 1 s crossfade, so the next
                                        # clip starts exactly where this one ends: the pause between scenes is the
                                        # narrator's own, never a fixed gap
PASSAGE_PAUSE = 0.7                     # between two separate takes: one paragraph pause, half at each end
MAX_SPEEDUP = 1.10                      # past this, sped-up speech starts to sound machine-made
MIN_SHOT = 7.0
DIRECTION = ("You are a storyteller telling a friend a true story you can hardly believe yourself, late at night. Speak "
             "it, don't read it: a full, warm, clear voice, conversational and alive, with real feeling. Lean into the "
             "strange details, let a pause land before a reveal, speed up a little when it gets tense, slow down "
             "for what hurts. Never whisper, never breathy, never a flat announcer. The feeling of this passage: "
             "{feel}. Say only the passage.")


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))


def _words(audio):
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
    from voice_check import words
    return words(audio, SR)


JUNK_MAX = 0.25     # s: a burst at a take's edge this short, cut off from the words by a pause, is not a word


def _junk(x):
    """Gemini's take can open with a pop and close with 150-180 ms of near-full-scale noise after the last word
    (ep014: heard as a click-click at every passage edge). A burst that short is junk if it is a mere click (under
    30 ms) or noise: its level stays near its peak (rms/peak 0.47 measured) where a voice's swings (0.38 at most)."""
    if len(x) < 0.03 * SR:
        return True
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) / max(1e-9, np.abs(x).max())) > 0.42


def _trim(a, thr=0.004):
    """The words of a take, with 50 ms before and 150 ms after, without the pops and crackle at its edges, and
    faded in and out over 5 ms so it starts and ends on silence."""
    f = int(0.01 * SR)
    n = len(a) // f
    peaks = np.abs(a[:n * f]).reshape(n, f).max(1) if n else np.zeros(0)
    idx = np.nonzero(peaks > 0.02)[0]                      # bursts and words; room tone between them is quiet
    lo, hi = 0, len(a)
    if len(idx):
        segs, s0 = [], idx[0]                              # runs of loud 10 ms frames; 40 ms of quiet splits them
        for i, j in zip(idx[:-1], idx[1:]):
            if j - i > 4:
                segs.append((s0, i + 1))
                s0 = j
        segs.append((s0, idx[-1] + 1))

        def edge_junk(sg):
            return len(segs) > 1 and (sg[1] - sg[0]) * f <= JUNK_MAX * SR and _junk(a[sg[0] * f:sg[1] * f])
        while edge_junk(segs[0]):
            lo = segs.pop(0)[1] * f + f
        while edge_junk(segs[-1]):
            hi = segs.pop()[0] * f - f
    loud = np.nonzero(np.abs(a[lo:hi]) > thr)[0]
    if not len(loud):
        return a
    b0 = max(lo, lo + loud[0] - int(0.05 * SR))
    b1 = min(hi, lo + loud[-1] + int(0.15 * SR))
    out = a[b0:b1].astype(np.float32).copy()
    k = min(int(0.005 * SR), len(out) // 2)
    if k:
        out[:k] *= np.linspace(0, 1, k)
        out[-k:] *= np.linspace(1, 0, k)
    return out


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
            f = min(MAX_SPEEDUP, PACE_TARGET / wps)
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


def pad_passage(a):
    """A take, trimmed, with half a paragraph pause at each end: two passages meet with one natural pause."""
    loud = np.nonzero(np.abs(a) > 0.004)[0]
    if len(loud):
        a = a[loud[0]: loud[-1] + 1]
    pad = np.zeros(int(PASSAGE_PAUSE / 2 * SR), np.float32)
    return np.concatenate([pad, a.astype(np.float32), pad])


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
        q = np.nonzero(env[i0:i1 + 1] < 0.004)[0]          # the quiet part of the pause, cut in its middle
        bounds.append(i0 + int((q[0] + q[-1]) / 2) if len(q) else (i0 + i1) // 2)
    bounds.append(len(a))
    clips = []
    for si, s in enumerate(group):
        b0, b1 = bounds[si], bounds[si + 1]
        clip = a[b0:b1]                                   # untrimmed: each side keeps its half of the pause
        off = b0 / SR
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
        a = pad_passage(a / max(1e-6, np.abs(a).max()) * 0.9)
        heard = _words(a)                                  # word times in the padded take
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
