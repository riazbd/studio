"""Shots to film: a page draws each frame on demand, chunks of frames become video files, and voice goes on last.
A chunk that exists is never drawn again, so a restart loses a minute of film at most. No GPU: everything drawn is 2D."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from studio.core import jsonio, runtime
from studio.core.errors import CheckFailed

FPS = 30
TAIL = .8  # the fade after the last word
CHUNK = 1800  # frames: a minute of film, and a fresh browser each time so memory can't creep
# The page lays out 1920x1080 and is drawn at 4/3 scale, 2560x1440 (the owner, 14 Nov 2026: 2K): YouTube streams a 1440p
# upload in its better codec even to 1080p screens, which keeps drawn type and lines sharp. About 1.7 times the drawing.
SCALE = 4 / 3
PAGE = Path(__file__).parent / "page"
# one grade over every frame so photos, maps and charts read as one film; fresh grain each frame (research, 9 Nov 2026)
GRADE = "eq=contrast=1.04:saturation=0.92,vignette=PI/6,noise=alls=3:allf=t"  # alls=5 made a minute 324 MB
SCENE = 0.25  # the scene-change score the research used to count cuts
FROZEN = "freezedetect=n=0.03:d=20"  # tolerant of the grain; a still held 20 s is caught


def _ff() -> str:
    import imageio_ffmpeg  # only the machines that render have it
    return imageio_ffmpeg.get_ffmpeg_exe()


def frames(seconds: float) -> int:
    return math.ceil((seconds + TAIL) * FPS)


def chunks(total: int, size: int = CHUNK) -> list[tuple[int, int]]:
    return [(i, min(i + size, total)) for i in range(0, total, size)]


def _paper() -> Path:
    """Quiet, warm paper: made once. An earlier, stronger version looked like clouds."""
    path = runtime.cfg().data_dir / "cache" / "paper.jpg"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    h, w = 1200, 2134

    def blur(size, sigma):
        noise = Image.fromarray((rng.random(size) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(sigma))
        return np.asarray(noise, dtype=np.float32) / 255 - .5
    base = np.full((h, w), 226.0) + blur((h // 90, w // 90), 30) * 7 + blur((h // 12, w // 12), 5) * 5 + blur((h // 3, w // 3), 1.2) * 7 + (rng.random((h, w)) - .5) * 6
    y, x = np.mgrid[0:h, 0:w]
    base -= (((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2) * 10
    Image.fromarray(np.stack([base, base * .975, base * .93], axis=2).clip(0, 255).astype(np.uint8)).save(path, quality=92)
    return path


def film_data(plan: dict, pack: list[dict]) -> dict:
    """What the page needs: the plan, with each cited fact's own words and source written in."""
    facts = {e["id"]: e for e in pack}
    out = []
    for s in plan["shots"]:
        s = dict(s)
        if s["kind"] == "document":
            f = facts.get(s["fact"], {})  # a v3 document carries its own window of the quote
            s.setdefault("quote", f.get("quote", ""))
            s.setdefault("source", f.get("source", ""))
            s.setdefault("url", f.get("url", ""))
        elif s.get("facts"):  # the drawn kinds of v3: the source of their numbers under them
            s["cite"] = "; ".join(dict.fromkeys(facts[f]["source"] for f in s["facts"] if f in facts and facts[f].get("source")))
        elif s["kind"] == "stat":
            s["source"] = facts[s["fact"]]["source"]
        elif s["kind"] == "chart":
            names = dict.fromkeys(facts[b["fact"]]["source"] for b in s["bars"] if b.get("fact") in facts)
            s["source"] = "; ".join(names)
        out.append(s)
    return {"seconds": plan["seconds"], "shots": out, "look": plan.get("look") or {}}


def build_page(wd: Path, plan: dict, pack: list[dict]) -> Path:
    html = (PAGE / "reel.html").read_text(encoding="utf-8")
    from studio.production import icons, sound
    html = html.replace("__FILM__", json.dumps(film_data(plan, pack))).replace("__ICONS__", json.dumps(icons.inline())).replace("__LEAD__", str(sound.LEAD)).replace("FONTS/", (PAGE / "fonts").as_uri() + "/").replace("url(PAPER)", f"url({_paper().as_uri()})")
    page = wd / "reel.html"
    page.write_text(html, encoding="utf-8")
    return page


def _draw(page_file: Path, first: int, last: int, out: Path, scale: float = 1.0) -> None:
    from playwright.sync_api import sync_playwright  # only the machines that render have it

    temp = out.with_suffix(".part.mp4")
    enc = subprocess.Popen([_ff(), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                            "-vf", f"{GRADE},format=yuv420p", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-threads", "2", str(temp)], stdin=subprocess.PIPE)
    errors = []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
            page = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=scale)
            page.on("pageerror", lambda e: errors.append(str(e)[:300]))
            page.goto(page_file.as_uri(), timeout=120000)
            page.evaluate("window.ready")
            for i in range(first, last):
                page.evaluate(f"window.seek({i / FPS})")
                enc.stdin.write(page.screenshot(type="jpeg", quality=95))
                if errors and len(errors) == 1:
                    print(f"the film page reported an error at frame {i}: {errors[0]}", flush=True)  # the film goes on
            b.close()
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise CheckFailed(f"the encoder stopped on chunk {first}")
    temp.replace(out)


def assemble(wd: Path, parts: list[Path], audio: Path, out: Path) -> None:
    """The picture and the finished mix; the mix is already at its loudness."""
    listing = wd / "render" / "parts.txt"
    listing.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(audio), "-af", "apad",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", str(out)], check=True)


def _scale(folder: Path) -> float:
    """A film keeps the size it was begun at: its chunks are joined without encoding again."""
    mark = folder / "scale.txt"
    if not mark.exists():
        mark.write_text(str(1.0 if any(folder.glob("*.mp4")) else SCALE), encoding="utf-8")
    return float(mark.read_text(encoding="utf-8"))


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    pack = jsonio.read(wd / "evidence.json", None)
    voice = wd / "audio" / "voice.wav"
    if not plan or pack is None or not voice.exists():
        raise CheckFailed("the shot plan, evidence or voice is missing")
    folder = wd / "render"
    folder.mkdir(exist_ok=True)
    page = build_page(wd, plan, pack)
    scale = _scale(folder)
    parts = []
    for first, last in chunks(frames(plan["seconds"])):
        part = folder / f"{first:07d}.mp4"
        if not part.exists():
            _draw(page, first, last, part, scale)
        parts.append(part)
    from studio.production import sound
    heard = sound.mix(wd, voice, plan, store.channel.slug, plan["seconds"] + TAIL)
    assemble(wd, parts, wd / "audio" / "mix.wav", wd / "final.mp4")
    for clip in (wd / "assets").glob("clip*"):  # still frames of footage run to gigabytes; the film has them now
        shutil.rmtree(clip, ignore_errors=True)
    return {"frames": frames(plan["seconds"]), "chunks": len(parts), **heard}


def measure(film: Path) -> dict:
    """How the film moves, measured as the research measured the top channels: picture changes a minute, the median time
    between them, and any stretch where nothing changes for 20 s."""
    import re
    import statistics
    run = lambda vf: subprocess.run([_ff(), "-hide_banner", "-i", str(film), "-an", "-vf", vf, "-f", "null", "-"], capture_output=True, text=True).stderr
    err = run(f"select='gt(scene,{SCENE})',showinfo") + run(FROZEN)
    times = [float(x) for x in re.findall(r"pts_time:([\d.]+)", err)]
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    length = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    marks = [0.0] + times + [length]
    shots = [b - a for a, b in zip(marks, marks[1:]) if b > a]
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", err)] + [length] * len(starts)
    return {"cuts_per_min": round(len(times) / length * 60, 2) if length else 0.0, "median_shot": round(statistics.median(shots), 2) if shots else 0.0,
            "frozen": [[a, b] for a, b in zip(starts, ends)]}
