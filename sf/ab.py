"""Local side of the quality A/B tests: frame sheets for side-by-side judging, and the results table."""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def _ffmpeg() -> str:
    import shutil
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def frame_at(video: Path, t: float, w: int = 360) -> Image.Image:
    p = subprocess.run([_ffmpeg(), "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf",
                        f"scale={w}:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True)
    import io
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def sheet(rows: dict[str, list[Image.Image]], out: Path) -> Path:
    """One labelled row per variant."""
    w, h = rows[next(iter(rows))][0].size
    n = max(len(v) for v in rows.values())
    im = Image.new("RGB", (n * w, len(rows) * (h + 28)), "white")
    d = ImageDraw.Draw(im)
    for r, (label, frames) in enumerate(rows.items()):
        y = r * (h + 28)
        d.text((6, y + 6), label, fill="black")
        for c, f in enumerate(frames):
            im.paste(f.resize((w, h)), (c * w, y + 28))
    im.save(out, quality=88)
    return out


def video_pair(a: Path, b: Path, times: list[float], out: Path, labels=("A", "B")) -> Path:
    return sheet({labels[0]: [frame_at(a, t) for t in times], labels[1]: [frame_at(b, t) for t in times]}, out)


def crops(paths: dict[str, list[Path]], box, out: Path) -> Path:
    """Same crop from each variant's frames: detail comparison for upscalers and resolutions."""
    rows = {k: [Image.open(p).convert("RGB").crop(box) for p in v] for k, v in paths.items()}
    return sheet(rows, out)
