"""Final assembly of an episode: real-recording ambience per shot (mixed by that shot's physics), narration per scene,
music bed, captions, title -> Remotion render.
Usage: python produce_compose.py <episode_dir> <engine_output_dir>"""
import glob
import json
import os
import random
import shutil
import subprocess
import sys

from audio_engine import Library, mix_real, write_wav

here = os.path.dirname(os.path.abspath(__file__))
COMPOSER = os.path.join(here, "..", "composer")
SFX = os.path.join(here, "..", "assets", "sfx")
MUSIC = os.path.join(here, "..", "assets", "music")
CROSSFADE = 1.5


def main(ep, eng):
    plan = json.load(open(os.path.join(ep, "plan.json"), encoding="utf-8"))
    voice = json.load(open(os.path.join(ep, "voice.json")))
    tag = os.path.basename(os.path.normpath(ep))
    pub = os.path.join(COMPOSER, "public", tag)
    os.makedirs(os.path.join(pub, "voice"), exist_ok=True)
    lib = Library(SFX)
    shots, narrs, t = [], [], 0.0
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        video = os.path.join(eng, f"{name}.mp4")
        if not os.path.exists(video):
            print("missing shot", name); continue
        ev = json.load(open(os.path.join(eng, f"{name}_events.json")))
        amb = os.path.join(pub, f"{name}_amb.wav")
        write_wav(amb, mix_real(ev, ev["seconds"], lib, seed=s["id"]))
        out = os.path.join(pub, f"{name}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", amb, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
        v = voice[name]
        shutil.copy(os.path.join(ep, v["wav"]), os.path.join(pub, "voice", f"{name}.wav"))
        shots.append({"src": f"{tag}/{name}.mp4", "seconds": ev["seconds"]})
        narrs.append({"src": f"{tag}/voice/{name}.wav", "startAt": round(t + v["lead"], 2), "timing": v["timing"]})
        t += ev["seconds"] - CROSSFADE
        print(f"{name}: ambience from {sorted(set(k for k in ('precip', 'lightning', 'sea', 'has_trees', 'has_water') if ev.get(k)))}", flush=True)
    mood = "sad" if os.path.isdir(os.path.join(MUSIC, "sad")) else "calm"
    tracks = sorted(glob.glob(os.path.join(MUSIC, mood, "*.mp3")))
    track = random.Random(tag).choice(tracks)
    shutil.copy(track, os.path.join(pub, "music.mp3"))
    props = {"fps": 30, "title": plan["title"], "crossfade": CROSSFADE, "shots": shots, "narration": None, "narrations": narrs,
             "music": {"src": f"{tag}/music.mp3", "volume": 0.22}}
    pp = os.path.join(COMPOSER, f"props_{tag}.json")
    json.dump(props, open(pp, "w"), indent=1)
    final = os.path.join(ep, "final.mp4")
    print("rendering", len(shots), "shots,", round(t / 60, 1), "min; music:", os.path.basename(track), flush=True)
    subprocess.run(["npx.cmd" if os.name == "nt" else "npx", "remotion", "render", "src/index.ts", "Story", os.path.abspath(final),
                    f"--props={os.path.abspath(pp)}", "--concurrency=4"], cwd=COMPOSER, check=True)
    print("final:", final)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
