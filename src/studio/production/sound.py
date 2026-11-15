"""The film's sound beyond the voice (research, 9 Nov 2026). Music under every chapter, chosen by mood and never the
same track twice in one film, pushed down whenever the narrator speaks; quiet effects on what arrives on screen; the
whole mixed to YouTube's loudness (-14 LUFS, true peak -1 dB). The first film had a voice and nothing else.

The music is the channel's own library (YouTube Audio Library, no attribution needed), tagged once by ear. The effects
are synthesised here, so no licence can ever be claimed on them."""
import base64
import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from studio.core import jsonio, runtime
from studio.core.errors import QuotaExhausted
from studio.providers import llm

RATE = 48000
MOODS = ("tense", "dark", "calm", "hopeful", "upbeat")
NEAR = {"tense": ("dark",), "dark": ("tense", "calm"), "calm": ("hopeful", "dark"), "hopeful": ("upbeat", "calm"),
        "upbeat": ("hopeful", "calm")}  # a mood the library lacks gives way to the nearest in feeling: hopeful never falls to dark
ARC = {"first": ("tense", "dark", "calm"), "middle": ("dark", "calm", "tense", "hopeful"), "last": ("hopeful", "calm", "dark")}
VOICE = -16.0  # LUFS the narration is set to before mixing
BED = -31.0  # LUFS of the music before it ducks: 15 dB under the voice, about 21 dB under while the voice speaks
DUCK = "sidechaincompress=threshold=0.05:ratio=6:attack=15:release=450:knee=4"
FADE = 1.5  # seconds of crossfade between two chapters' music
MIN_BED = 12.0  # a chapter shorter than this keeps the music already playing
LOUDNESS = {"I": -14.0, "TP": -1.0, "LRA": 11.0}
TAG = """You are the music supervisor of a documentary YouTube channel. Listen to this excerpt.
Return JSON: {"mood": one of "tense", "dark", "calm", "hopeful", "upbeat"; "energy": 1 (still) to 5 (driving);
"fits": true only if it could sit quietly under a serious documentary narration: no singing, nothing comic, cartoonish,
cute or made for dancing}"""


def _ff() -> str:
    import imageio_ffmpeg  # only the machines that render have it
    return imageio_ffmpeg.get_ffmpeg_exe()


def library(slug: str) -> Path:
    return runtime.cfg().data_dir / "music" / slug


def measure(path: Path) -> dict:
    """Integrated loudness and length of a sound file."""
    err = subprocess.run([_ff(), "-hide_banner", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    stats = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    return {"seconds": int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0, "lufs": float(stats["input_i"]),
            "tp": float(stats["input_tp"]), "lra": float(stats["input_lra"]), "thresh": float(stats["input_thresh"])}


def _listen(clip: bytes) -> dict:
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mpeg", "data": base64.b64encode(clip).decode()}}, {"text": TAG}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    def read(text):
        got = json.loads(text)
        return got if isinstance(got, dict) and got.get("mood") in MOODS else None
    got = llm.generate(body, read)
    if got:
        return {"mood": got["mood"], "energy": int(got.get("energy") or 3), "fits": got.get("fits") is True}
    raise QuotaExhausted("no model could listen to the music; trying later")


def tag(folder: Path) -> dict:
    """Each track's mood, energy and fit, heard once from 45 s of its middle, with its loudness; kept in tags.json."""
    path = folder / "tags.json"
    tags = jsonio.read(path, {})
    for mp3 in sorted(folder.glob("*.mp3")):
        if mp3.name in tags:
            continue
        m = measure(mp3)
        clip = subprocess.run([_ff(), "-loglevel", "error", "-ss", str(min(30.0, m["seconds"] / 4)), "-t", "45", "-i", str(mp3), "-ac", "1", "-b:a", "96k", "-f", "mp3", "-"],
                              capture_output=True, check=True).stdout
        tags[mp3.name] = {**_listen(clip), "seconds": round(m["seconds"], 1), "lufs": m["lufs"]}
        jsonio.write(path, tags)
    return tags


def beds(chapters: list[dict], seconds: float, tags: dict, used: dict, moods=()) -> list[dict]:
    """The music under each chapter: the mood the film's director chose for it (moods, by chapter in order), else tense
    or dark to open, darker or calmer through the middle, hopeful to close; the least used fitting track for its mood,
    never one already in this film while another is left."""
    pool = {f: t for f, t in tags.items() if t.get("fits")}
    if not pool:
        return []
    starts, which = [0.0], [0]
    for n, c in sorted(enumerate(chapters), key=lambda x: x[1]["start"])[1:]:
        if c["start"] - starts[-1] >= MIN_BED and seconds - c["start"] >= MIN_BED:
            starts.append(float(c["start"]))
            which.append(n)
    out, taken = [], set()
    for i, start in enumerate(starts):
        role = "first" if i == 0 else "last" if i == len(starts) - 1 else "middle"
        k = (i - 1) % 2  # the middle chapters take turns: dark, then calm
        want = ARC[role] if role != "middle" else ARC["middle"][k:] + ARC["middle"][:k]
        chosen = moods[which[i]] if which[i] < len(moods) and moods[which[i]] in MOODS else None
        if chosen:  # the director's mood, then the moods nearest it in feeling, and only then the film's arc
            near = (chosen,) + NEAR[chosen]
            want = near + tuple(m for m in want if m not in near)
        free = [f for f in pool if f not in taken] or list(pool)
        best = min(free, key=lambda f: (want.index(pool[f]["mood"]) if pool[f]["mood"] in want else len(want), used.get(f, 0), f))
        taken.add(best)
        out.append({"file": best, "start": start, "end": starts[i + 1] if i + 1 < len(starts) else seconds})
    return out


# Effects, made once per mix from noise and tones. Levels are peaks in dBFS against a voice at -16 LUFS.
def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-np.maximum(0, t - attack) / decay)


def _swept(n: int, lo: float, hi: float, seed: int) -> np.ndarray:
    """Noise through a low-pass whose corner sweeps lo -> hi -> lo (Hz): the sound of air moving past."""
    x = np.random.default_rng(seed).standard_normal(n)
    corner = lo + (hi - lo) * np.sin(np.linspace(0, np.pi, n)) ** 2
    a = 1 - np.exp(-2 * np.pi * corner / RATE)
    y, acc = np.empty(n), 0.0
    for i in range(n):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def _norm(x: np.ndarray, peak_db: float) -> np.ndarray:
    return (x / (np.max(np.abs(x)) or 1) * 10 ** (peak_db / 20)).astype(np.float32)


def kit() -> dict:
    t = lambda d: np.arange(int(d * RATE)) / RATE
    n = lambda d: int(d * RATE)
    pop_t = t(.09)
    pop = np.sin(2 * np.pi * np.cumsum(np.linspace(1250, 700, len(pop_t))) / RATE) * _env(len(pop_t), .002, .025)
    tick_t = t(.018)
    tick = np.sin(2 * np.pi * 2300 * tick_t) * _env(len(tick_t), .0005, .004)
    thock_t = t(.18)
    thock = np.sin(2 * np.pi * np.cumsum(np.linspace(190, 110, len(thock_t))) / RATE) * _env(len(thock_t), .003, .05)
    thock[:n(.01)] += np.random.default_rng(3).standard_normal(n(.01)) * .3
    swish = np.diff(_swept(n(.36), 1500, 7000, 5), prepend=0) * np.sin(np.linspace(0, np.pi, n(.36))) ** 2
    whoosh = _swept(n(.75), 250, 2600, 7) * np.sin(np.linspace(0, np.pi, n(.75))) ** 1.5
    swell_n = n(1.6)
    rise = np.linspace(0, 1, swell_n) ** 2.2
    swell = (_swept(swell_n, 120, 1800, 9) * .8 + np.sin(2 * np.pi * 55 * t(1.6)) * .5) * rise * np.concatenate([np.ones(swell_n - n(.12)), np.linspace(1, 0, n(.12))])
    return {"pop": _norm(pop, -27), "tick": _norm(tick, -33), "thock": _norm(thock, -25), "swish": _norm(swish, -30),
            "whoosh": _norm(whoosh, -29), "swell": _norm(swell, -27)}


def cues(shots: list[dict]) -> list[tuple[float, str]]:
    """What sounds when: a soft pop as a label lands, ticks while a number counts up, a knock as each bar rises, paper as
    a headline arrives, air as a map flies, a swell into each new chapter. Hard cuts stay silent."""
    out = []
    for s in shots:
        if s.get("dissolve"):
            out.append((s["start"] - 1.25, "swell"))
        if s.get("kind") == "map":
            out.append((s["start"] + .05, "whoosh"))
        out += [(t if n == "swell" else max(t, 0.0), n) for t, n in _drawn(s)]  # a scene at 0 s still sounds
        for o in s.get("overlays") or []:
            at = o.get("at", s["start"])
            if o.get("type") == "label":
                out.append((at, "pop"))
            elif o.get("type") == "counter" or (o.get("type") == "chart" and len(o.get("bars") or []) < 2):
                out += [(at + .1 + .9 * (k / 8) ** 1.6, "tick") for k in range(8)]
            elif o.get("type") == "chart":
                out += [(at + k, "thock") for k in range(len(o.get("bars") or []))]
            elif o.get("type") == "headline":
                out.append((at, "swish"))
    return sorted((round(t, 3), name) for t, name in out if t >= 0)


LEAD = 0.35  # seconds a drawn scene's clock runs ahead (reel.html): its sounds move with it


def _drawn(s: dict) -> list[tuple[float, str]]:
    """The drawn scenes of visuals v3, timed as the page draws them (reel.html): ticks while a number counts, a knock
    as each bar or row lands, a pop as each event or actor appears, air as money flows, a swell into a chapter title."""
    k, t0 = s.get("kind"), s["start"] - LEAD
    when = lambda x, default: x["at"] - LEAD if isinstance(x, dict) and isinstance(x.get("at"), (int, float)) else default  # each element's own time
    if k == "counter":
        go = when(s, t0 + .3)
        return [(go + 1.1 * (i / 8) ** 1.6, "tick") for i in range(8)] if abs(s.get("value") or 0) >= 10 else [(go - .15, "pop")]
    if k == "bars":
        return [(when(b, t0 + .4 + i * .55), "thock") for i, b in enumerate(s.get("bars") or [])]
    if k == "ranking":
        return [(when(b, t0 + .4 + i * .45), "thock") for i, b in enumerate(s.get("items") or [])]
    if k == "timeline":
        return [(e.get("at", s["start"] + .6 + i * .9) - LEAD, "pop") for i, e in enumerate(s.get("events") or [])]
    if k == "icons":
        return [(when(a, t0 + .1 + i * .3), "pop") for i, a in enumerate(s.get("actors") or [])]
    if k == "flow":
        return [(when(s, t0 + 1.15) - .35, "whoosh")]  # the amount arrives at its time; the air leads it
    if k == "versus":
        return [(when(x, t0 + .3 + i * .7), "thock") for i, x in enumerate((s.get("left") or {}, s.get("right") or {}))]
    if k == "line":
        return [(t0 + .4, "swish")]
    if k == "document":
        return [(t0, "swish")]
    if k == "title" and not s.get("dissolve"):
        return [(t0 - 1.25, "swell")]
    return []


def effects(shots: list[dict], seconds: float) -> tuple[np.ndarray, int]:
    sounds, track = kit(), np.zeros(int(seconds * RATE) + RATE, dtype=np.float32)
    rng = np.random.default_rng(11)
    events = cues(shots)
    for at, name in events:
        x = sounds[name] * np.float32(10 ** (rng.uniform(-1.5, 1.5) / 20))
        i = int(at * RATE)
        track[i:i + len(x)] += x[:max(0, len(track) - i)]
    return track[:int(seconds * RATE)], len(events)


def _write(path: Path, x: np.ndarray) -> None:
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def mix(wd: Path, voice: Path, plan: dict, slug: str, seconds: float) -> dict:
    """Writes audio/mix.wav: the voice, its music and its effects, at YouTube's loudness. Returns what went in."""
    audio = wd / "audio"
    folder = library(slug)
    try:  # a track added to the library is heard once, when a film first needs music (nothing ever called this: 14 Nov 2026)
        tags = tag(folder)
    except QuotaExhausted:  # the tracks heard so far will do; music never holds the film
        tags = jsonio.read(folder / "tags.json", {})
    used = jsonio.read(folder / "used.json", {})
    steer = jsonio.read(wd / "direction.json", {}) or {}
    moods = [c.get("music", "") for c in steer.get("chapters") or []]
    chosen = beds(plan.get("chapters") or [{"start": 0}], seconds, tags, used, moods)
    fx, n = effects(plan["shots"], seconds)
    _write(audio / "effects.wav", fx)
    gain = VOICE - measure(voice)["lufs"]
    args = [_ff(), "-y", "-loglevel", "error", "-i", str(voice), "-i", str(audio / "effects.wav")]
    graph = [f"[0:a]aresample={RATE},aformat=channel_layouts=stereo,volume={gain:.2f}dB,apad=whole_dur={seconds:.3f},atrim=0:{seconds:.3f},asplit=2[v][key]",
             f"[1:a]aformat=channel_layouts=stereo,apad=whole_dur={seconds:.3f}[fx]"]
    for j, b in enumerate(chosen):
        args += ["-stream_loop", "-1", "-i", str(folder / b["file"])]
        length = b["end"] - b["start"] + (FADE if j < len(chosen) - 1 else 0)
        graph.append(f"[{j + 2}:a]aresample={RATE},aformat=channel_layouts=stereo,volume={BED - tags[b['file']]['lufs']:.2f}dB,atrim=0:{length:.3f},asetpts=PTS-STARTPTS[b{j}]")
    if chosen:
        last = "b0"
        for j in range(1, len(chosen)):
            graph.append(f"[{last}][b{j}]acrossfade=d={FADE}:c1=tri:c2=tri[x{j}]")
            last = f"x{j}"
        graph += [f"[{last}]afade=t=in:d=2,afade=t=out:st={max(0.0, seconds - 3):.3f}:d=3[bed]", f"[bed][key]{DUCK}[duck]",
                  "[v][duck][fx]amix=inputs=3:normalize=0:duration=first[m]"]
    else:
        graph += ["[key]anullsink", "[v][fx]amix=inputs=2:normalize=0:duration=first[m]"]
    raw = audio / "mix_raw.wav"
    subprocess.run(args + ["-filter_complex", ";".join(graph), "-map", "[m]", "-c:a", "pcm_f32le", str(raw)], check=True)
    m = measure(raw)
    norm = (f"loudnorm=I={LOUDNESS['I']}:TP={LOUDNESS['TP']}:LRA={LOUDNESS['LRA']}:measured_I={m['lufs']}:measured_TP={m['tp']}:"
            f"measured_LRA={m['lra']}:measured_thresh={m['thresh']}:linear=true")
    out = audio / "mix.wav"
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-i", str(raw), "-af", f"{norm},aresample={RATE}", "-c:a", "pcm_s16le", str(out)], check=True)
    raw.unlink()
    for b in chosen:
        used[b["file"]] = used.get(b["file"], 0) + 1
    if chosen:
        jsonio.write(folder / "used.json", used)
    return {"music": [b["file"] for b in chosen], "effects": n}
