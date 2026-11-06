"""Renders a production's film.py: stills for checking, or the whole film in parallel segments plus the mix.

python -m studio.formats.map_film.render <channel>/<production> stills 12 60 200
python -m studio.formats.map_film.render <channel>/<production> film
"""
import importlib.util
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

from studio.core import channel as channels
from studio.core.production import ProductionStore
from studio.formats.map_film import kit

FF = imageio_ffmpeg.get_ffmpeg_exe()
SEGMENTS = 4


def load_film(source: Path):
    spec = importlib.util.spec_from_file_location("film", source / "film.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["film"] = mod
    spec.loader.exec_module(mod)
    return mod


def locate(ref: str) -> tuple[Path, Path]:
    slug, pid = ref.split("/", 1)
    store = ProductionStore(channels.get(slug))
    return store.source(pid), store.workdir(pid)


def segment(film, a: float, b: float, dest: Path) -> None:
    p = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{kit.W}x{kit.H}", "-r", str(kit.FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", str(dest)], stdin=subprocess.PIPE)
    n0, n1 = int(a * kit.FPS), int(b * kit.FPS)
    for k in range(n0, n1):
        p.stdin.write(kit.compose(film.SHOTS, film.SECONDS, k / kit.FPS).tobytes())
        if (k - n0) % 300 == 0:
            print(dest.name, k - n0, "/", n1 - n0, flush=True)
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"encoding {dest.name} failed")


def mix_filter(music: list[dict], times: dict[str, float], seconds: float, lead: float, tail_lift: float = 0.13) -> str:
    """Voice over cues that crossfade at the named narration points, lifting on the end screen."""
    end_voice = times["end_voice"]
    parts = [f"[1]adelay={int(lead * 1000)}|{int(lead * 1000)}[v]"]
    labels = ["[v]"]
    for i, m in enumerate(music):
        start = times[m["from"]] - 1 if m.get("from") else 0.0
        stop = times[music[i + 1]["from"]] - 1 if i + 1 < len(music) else seconds
        length = stop - start
        last = i == len(music) - 1
        chain = [f"[{i + 2}]atrim=0:{length + (0 if last else 3):.2f}", f"afade=t=in:d={2 if i == 0 else 3}",
                 f"afade=t=out:st={length - (3 if last else 0):.2f}:d=3"]
        gain = float(m.get("gain", 0.07))
        if last:
            chain.append(f"volume='if(lt(t,{end_voice - start:.2f}),{gain},{gain}+{tail_lift}*min(1,(t-{end_voice - start:.2f})/2))':eval=frame")
        else:
            chain.append(f"volume={gain}")
        if start > 0:
            chain.append(f"adelay={int(start * 1000)}|{int(start * 1000)}")
        label = f"[m{i}]"
        parts.append(",".join(chain) + label)
        labels.append(label)
    parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,"
                                   "loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[out]")
    return ";".join(parts)


def film_all(ref: str) -> Path:
    source, work = locate(ref)
    env = {**os.environ, "STUDIO_WORK": str(work)}
    film = load_film_in(work, source)
    out = work / "out"
    cuts = np.linspace(0, film.SECONDS, SEGMENTS + 1)
    segs = [out / f"seg{i}.mp4" for i in range(SEGMENTS)]
    procs = [subprocess.Popen([sys.executable, "-m", "studio.formats.map_film.render", ref, "segment", str(cuts[i]), str(cuts[i + 1]), str(segs[i])],
                              env=env) for i in range(SEGMENTS)]
    if any(p.wait() for p in procs):
        raise RuntimeError("a film segment failed")
    lst = out / "list.txt"
    lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs))
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out / "video.mp4")], check=True)
    with (source / "production.toml").open("rb") as f:
        music = tomllib.load(f)["music"]
    audio = work / "audio"
    inputs = [x for m in music for x in ("-i", str(audio / f"{m['name']}.flac"))]
    final = work / "final.mp4"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(out / "video.mp4"), "-i", str(audio / "voice.wav"), *inputs,
                    "-filter_complex", mix_filter(music, film.T, film.SECONDS, kit.LEAD), "-map", "0:v", "-map", "[out]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{film.SECONDS:.2f}", str(final)], check=True)
    return final


def load_film_in(work: Path, source: Path):
    kit.Paths.use(work)
    return load_film(source)


def main(argv: list[str]) -> int:
    ref, cmd = argv[0], argv[1]
    source, work = locate(ref)
    if cmd == "film":
        print("done", film_all(ref))
        return 0
    film = load_film_in(work, source)
    if cmd == "cues":
        print(json.dumps({k: round(v, 1) for k, v in film.T.items()}))
    elif cmd == "stills":
        for s in argv[2:]:
            cv2.imwrite(str(work / "out" / f"f_{s}.jpg"), kit.compose(film.SHOTS, film.SECONDS, float(s)), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif cmd == "segment":
        segment(film, float(argv[2]), float(argv[3]), Path(argv[4]))
    else:
        raise SystemExit(f"unknown command {cmd}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
