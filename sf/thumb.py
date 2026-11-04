"""Long-video thumbnail: the best keyframe plus 2-4 big words."""
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from sf import runtime

FONT_URL = "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf"
SIZE = (1280, 720)


def words(text: str) -> str:
    return " ".join(text.upper().split()[:4])


def _font(px: int):
    path = runtime.cfg().data_dir / "fonts" / "Poppins-Bold.ttf"
    if not path.exists():
        try:
            r = requests.get(FONT_URL, timeout=30)
            r.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r.content)
        except (requests.RequestException, OSError):
            return ImageFont.load_default(px)
    return ImageFont.truetype(str(path), px)


def _cover(im: Image.Image, size) -> Image.Image:
    w, h = size
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def make(key_path: Path, text: str, out: Path | None = None) -> Path:
    out = Path(out or Path(key_path).with_name("thumb.jpg"))
    im = _cover(Image.open(key_path).convert("RGB"), SIZE)
    # darken the lower-left so the words read on any picture
    shade = Image.new("L", SIZE, 0)
    ImageDraw.Draw(shade).rectangle((0, SIZE[1] * 0.45, SIZE[0] * 0.75, SIZE[1]), fill=170)
    im = Image.composite(Image.new("RGB", SIZE, (0, 0, 0)), im, shade.filter(ImageFilter.GaussianBlur(120)))
    lines, line = [], []
    for w in words(text).split():
        line.append(w)
        if len(" ".join(line)) >= 9:
            lines.append(" ".join(line))
            line = []
    if line:
        lines.append(" ".join(line))
    px = 128 if len(lines) <= 2 else 104
    font = _font(px)
    d = ImageDraw.Draw(im)
    y = SIZE[1] - 60 - len(lines) * int(px * 1.05)
    for ln in lines:
        d.text((60, y), ln, font=font, fill=(255, 244, 214), stroke_width=8, stroke_fill=(20, 16, 12))
        y += int(px * 1.05)
    im.save(out, "JPEG", quality=90)
    return out
