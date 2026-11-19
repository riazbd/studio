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


def make_sound(ep, work, R, lib, shots, narrs, n):
    narr = np.zeros(n, np.float32)
    talking = np.zeros(n, np.float32)
    for nr in narrs:
        a = load_wav_mono(nr["wav"])
        i = int(nr["startAt"] * SR)
        L = min(len(a), n - i)
        narr[i:i + L] += a[:L]
        for ln in nr["timing"]:
            talking[int((nr["startAt"] + ln["start"] - 0.3) * SR): int((nr["startAt"] + ln["end"] + 0.4) * SR)] = 1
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
    m = m / (np.sqrt((m ** 2).mean()) + 1e-9) * 0.1
    reps = int(np.ceil(n / len(m))) + 1
    xf = int(2 * SR)
    music = m.copy()
    while len(music) < n:                                              # loop the track with a 2 s crossfade
        r = np.linspace(0, 1, xf)[:, None]
        music[-xf:] = music[-xf:] * np.sqrt(1 - r) + m[:xf] * np.sqrt(r)
        music = np.concatenate([music, m[xf:]])
    music = music[:n]
    k = int(0.6 * SR)
    duck = np.convolve(talking, np.ones(k) / k, "same")                # smooth: the music breathes in the pauses
    gain = 0.22 * (1 - 0.55 * duck)
    edge = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (4 * SR))
    mix = narr[:, None] * 0.95 + amb * 0.55 + music * (gain * edge)[:, None]
    mix = mix / max(1.0, np.abs(mix).max() / 0.97)
    write_wav(os.path.join(work, "mix.wav"), mix)
    print("music:", os.path.basename(track), flush=True)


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
