"""Final assembly with FFmpeg (fast on a 4-core PC): shots crossfade into each other; the sound is mixed in numpy:
narration per scene + each shot's real-recording ambience (mixed by that shot's physics) + a music bed that steps back
while the storyteller speaks; captions and the title are burned in with libass.
Usage: python produce_final.py <episode_dir> [render_subdir]"""
import glob
import json
import os
import random
import subprocess
import sys
import wave

import numpy as np

from audio_engine import SR, Library, _decode, mix_real, write_wav

here = os.path.dirname(os.path.abspath(__file__))
SFX = os.path.join(here, "..", "assets", "sfx")
MUSIC = os.path.join(here, "..", "assets", "music")
XF = 1.5                                   # crossfade seconds
FPS = 30


def load_wav_mono(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        if w.getnchannels() == 2:
            a = a.reshape(-1, 2).mean(1)
    if sr != SR:                                                       # narration is 24 kHz
        a = np.interp(np.arange(int(len(a) * SR / sr)) / SR, np.arange(len(a)) / sr, a).astype(np.float32)
    return a


def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def captions(narrs, title, total):
    import re
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Georgia,46,&H00F0FAFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,2.2,1.5,2,160,160,70,1
Style: Title,Georgia,84,&H00ECF6FB,&H00FFFFFF,&H00000000,&H64000000,0,1,0,0,100,100,2,0,1,2.5,3,5,100,100,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = [f"Dialogue: 1,{ass_time(1.0)},{ass_time(6.0)},Title,,0,0,0,,{{\\fad(1200,1200)}}{title}"]
    for n in narrs:
        for ln in n["timing"]:
            parts = re.findall(r"[^.!?]+[.!?]*[\"”’']?\s*", ln["text"]) or [ln["text"]]
            tot = sum(len(p) for p in parts)
            t = n["startAt"] + ln["start"]
            for p in parts:
                d = (ln["end"] - ln["start"]) * len(p) / tot
                txt = p.strip().replace("\n", " ")
                if txt:
                    ev.append(f"Dialogue: 0,{ass_time(t)},{ass_time(min(total, t + d))},Cap,,0,0,0,,{{\\fad(250,200)}}{txt}")
                t += d
    return head + "\n".join(ev) + "\n"


def main(ep, rsub="render"):
    plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
    voice = json.load(open(os.path.join(ep, "voice.json")))
    R = os.path.join(ep, rsub)
    work = os.path.join(ep, "final_work")
    os.makedirs(work, exist_ok=True)
    lib = Library(SFX)
    shots, narrs, t = [], [], 0.0
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if not os.path.exists(os.path.join(R, f"{name}.mp4")):
            print("missing", name); continue
        v = voice[name]
        dur = v["seconds"]                                             # the narration decides the shot length
        shots.append({"name": name, "start": t, "dur": dur})
        narrs.append({"name": name, "startAt": t + v["lead"], "timing": v["timing"], "wav": os.path.join(ep, v["wav"])})
        t += dur - XF
    total = t + XF
    n = int(total * SR)
    print(f"{len(shots)} shots, {total / 60:.1f} min", flush=True)

    # ---- sound: narration, ambience (crossfading with the shots), music ducked under the voice
    if not (os.path.exists(os.path.join(work, "mix.wav")) and "--remix" not in sys.argv):
        make_sound(ep, work, R, lib, shots, narrs, n)
    track = "see mix"

    ass = os.path.join(work, "captions.ass")
    open(ass, "w", encoding="utf-8").write(captions(narrs, plan["title"], total))
    encode(ep, work, R, shots, total)
    print("final:", os.path.join(ep, "final.mp4"), f"{total / 60:.1f} min")


# ---------------------------------------------------------------- loudness (ITU-R BS.1770 K-weighting at 48 kHz)
def _kweight(x):
    from scipy.signal import lfilter
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    return lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], y, axis=0)


def block_loudness(x, block=0.4):
    """Loudness (LUFS) of every 0.4 s block of a mono or stereo signal."""
    k = _kweight(np.asarray(x, np.float64))
    e = (k ** 2) if k.ndim == 1 else (k ** 2).sum(1)
    n = int(block * SR)
    m = len(e) // n
    if m == 0:
        return np.array([-70.0])
    return -0.691 + 10 * np.log10(e[:m * n].reshape(m, n).mean(1) + 1e-12)


def gated(lb):
    """Integrated loudness of blocks (absolute gate -70, relative gate -10 LU), as BS.1770 does."""
    lb = lb[lb > -70]
    if not len(lb):
        return -70.0
    g = 10 * np.log10(np.mean(10 ** (lb / 10)))
    lb = lb[lb > g - 10]
    return float(10 * np.log10(np.mean(10 ** (lb / 10)))) if len(lb) else g


# where the background sits against the storyteller (LU below the voice). A narrated film keeps its world well
# under the words: while he speaks the room and the weather are a bed, in the pauses they come up and breathe.
AMB_PAUSE, AMB_DUCK = -15.0, 6.0          # ambience: -15 LU in the pauses, a further 6 dB down under the words
MUSIC_PAUSE, MUSIC_DUCK = -18.0, 8.0      # music: -18 LU in the pauses, -26 under the words
AMB_CEILING = -7.0                        # no thunderclap or wave may ever come nearer than 7 LU to the voice


def _smooth(g, k):
    """Centred moving average in O(n) (a long np.convolve kernel costs n*k: minutes on a 20-minute film)."""
    k = max(1, int(k))
    c = np.concatenate([[0.0], np.cumsum(np.asarray(g, np.float64))])
    i = np.arange(len(g))
    lo, hi = np.clip(i - k // 2, 0, len(g)), np.clip(i - k // 2 + k, 0, len(g))
    return ((c[hi] - c[lo]) / k).astype(np.float32)


def make_sound(ep, work, R, lib, shots, narrs, n):
    narr = np.zeros(n, np.float32)
    talking = np.zeros(n, np.float32)
    for nr in narrs:
        a = load_wav_mono(nr["wav"])
        i = int(nr["startAt"] * SR)
        L = min(len(a), n - i)
        narr[i:i + L] += a[:L]
        for ln in nr["timing"]:
            talking[max(0, int((nr["startAt"] + ln["start"] - 0.3) * SR)): int((nr["startAt"] + ln["end"] + 0.4) * SR)] = 1
    amb = np.zeros((n, 2), np.float32)
    for k, sh in enumerate(shots):
        ev = json.load(open(os.path.join(R, f"{sh['name']}_events.json")))
        a = mix_real(ev, sh["dur"], lib, seed=k + 1)
        L = min(len(a), n - int(sh["start"] * SR))
        env = np.ones(L, np.float32)
        x = int(XF * SR)
        if k > 0:
            env[:x] = np.sqrt(np.linspace(0, 1, x))
        if k < len(shots) - 1:
            env[-x:] = np.sqrt(np.linspace(1, 0, x))
        i = int(sh["start"] * SR)
        amb[i:i + L] += a[:L] * env[:, None]
    mood = "sad" if glob.glob(os.path.join(MUSIC, "sad", "*.mp3")) else "calm"
    track = random.Random(os.path.basename(os.path.normpath(ep))).choice(sorted(glob.glob(os.path.join(MUSIC, mood, "*.mp3"))))
    m = _decode(track)
    xf = int(2 * SR)
    music = m.copy()
    while len(music) < n:                                              # loop the track with a 2 s crossfade
        r = np.linspace(0, 1, xf)[:, None]
        music[-xf:] = music[-xf:] * np.sqrt(1 - r) + m[:xf] * np.sqrt(r)
        music = np.concatenate([music, m[xf:]])
    music = music[:n]

    # 1. the voice's own loudness while it speaks is the reference for everything else
    blk = int(0.4 * SR)
    nb = n // blk
    voiced = talking[:nb * blk].reshape(nb, blk).mean(1) > 0.6
    vl = block_loudness(narr)[:nb]
    voice = gated(vl[voiced[:len(vl)]]) if voiced.any() else gated(vl)
    # 2. ambience: its loudest typical moments (90th percentile) sit AMB_PAUSE under the voice; quieter scenes
    #    stay as much quieter as they really are
    al = block_loudness(amb)
    live = al[al > -60]
    a_ref = float(np.percentile(live, 90)) if len(live) else -30.0
    amb = amb * 10 ** ((voice + AMB_PAUSE - a_ref) / 20)
    # a thunderclap or a breaking wave may rise above the bed, never up to the voice: a slow block limiter
    al = block_loudness(amb)
    over = np.maximum(0, al - (voice + AMB_CEILING))
    g = np.repeat(10 ** (-over / 20), blk)
    g = np.concatenate([g, np.full(n - len(g), g[-1] if len(g) else 1.0)])[:n]
    amb = amb * np.minimum(g, _smooth(g, int(0.3 * SR)))[:, None]
    # 3. music: AMB-style reference (its integrated loudness) MUSIC_PAUSE under the voice
    music = music * 10 ** ((voice + MUSIC_PAUSE - gated(block_loudness(music))) / 20)
    # 4. both step back under the words, and come up again in the pauses (0.6 s glide, no pumping)
    duck = _smooth(talking, int(0.6 * SR))
    amb_g = 10 ** (-AMB_DUCK * duck / 20)
    mus_g = 10 ** (-MUSIC_DUCK * duck / 20)
    edge = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (4 * SR))
    mix = narr[:, None] + amb * amb_g[:, None] + music * (mus_g * edge)[:, None]
    mix = mix / max(1.0, np.abs(mix).max() / 0.97)
    write_wav(os.path.join(work, "mix.wav"), mix)
    if os.environ.get("STUDIO_STEMS"):                                 # for checking the balance by ear or by meter
        for nm, x in (("voice", np.stack([narr, narr], 1)), ("ambience", amb * amb_g[:, None]), ("music", music * (mus_g * edge)[:, None])):
            write_wav(os.path.join(work, f"stem_{nm}.wav"), x)
    tell = lambda x, w: gated(block_loudness(x)[:nb][w[:nb]]) if w[:nb].any() else -70.0
    print(f"music: {os.path.basename(track)} | voice {voice:.1f} LUFS; under the words: ambience "
          f"{tell(amb * amb_g[:, None], voiced) - voice:+.1f} LU, music {tell(music * mus_g[:, None], voiced) - voice:+.1f} LU; "
          f"in the pauses: ambience {tell(amb, ~voiced) - voice:+.1f} LU", flush=True)


def encode(ep, work, R, shots, total):
    # ---- picture: trim every shot to its length, crossfade the chain, fade from/to black, burn captions
    inputs, fl = [], []
    for k, sh in enumerate(shots):
        inputs += ["-i", os.path.join(R, f"{sh['name']}.mp4")]
        fl.append(f"[{k}:v]trim=0:{sh['dur']:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p,settb=AVTB[v{k}]")
    last = "[v0]"
    for k in range(1, len(shots)):
        off = shots[k]["start"]
        fl.append(f"{last}[v{k}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{k}]")
        last = f"[x{k}]"
    ass = os.path.join(work, "captions.ass")
    assp = os.path.abspath(ass).replace("\\", "/").replace(":", "\\:")
    fl.append(f"{last}fade=t=in:st=0:d=1.5,fade=t=out:st={total - 2.5:.2f}:d=2.5,subtitles='{assp}'[vout]")
    graph = os.path.join(work, "graph.txt")
    open(graph, "w", encoding="utf-8").write(";\n".join(fl))
    out = os.path.join(ep, "final.mp4")
    v = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split()
    new = len(v) > 2 and v[2][:1].isdigit() and int(v[2].split(".")[0].lstrip("n") or 0) >= 7
    fc = ["-/filter_complex", graph] if new else ["-filter_complex_script", graph]     # FFmpeg 7 renamed the option
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats", *inputs, "-i", os.path.join(work, "mix.wav"),
           *fc, "-map", "[vout]", "-map", f"{len(shots)}:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-t", f"{total:.2f}", out]
    print("encoding ...", flush=True)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "render")
