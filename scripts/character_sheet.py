"""One person, one face, on nothing (16 Nov 2026): a pose drawn from a scene picture carried the scene along (the bus
stop's shelter came back at the lighthouse and the platform). So each recurring person gets a sheet of their own, on a
plain grey ground, drawn from the picture the owner chose; poses and places are then drawn from the sheet:

    uv run python scripts/character_sheet.py <chosen picture.png> <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 768, 1024
LOOK = ("soft illustrated digital painting, anime-influenced semi-realistic, simplified shading, muted desaturated palette, "
        "even soft light. No text, no letters, no logos.")
SHEET = ("the same man as in the reference picture, same face, same short salt-and-pepper beard and hair, same dark wool coat "
         "over a plain shirt, standing, framed from the waist up, arms relaxed at his sides, facing the viewer at three-quarters, "
         "calm neutral expression, mouth closed, alone against a plain flat mid-grey background, nothing else in the picture, "
         "character reference sheet. ")
SEEDS = (21, 22, 23)


def _name(seed: int) -> str:
    return f"sheet_host_{seed}"


def main(ref: Path, out: Path) -> None:
    import kaggle_draw
    out.mkdir(parents=True, exist_ok=True)
    asks = [{"name": _name(s), "prompt": SHEET + LOOK, "width": W, "height": H, "seed": s, "refs": ["host"]}
            for s in SEEDS if not (out / f"{_name(s)}.png").exists()]
    if asks:
        kaggle_draw.draw(asks, out, refs={"host": ref})
    w, h, pad = 300, 400, 14
    im = Image.new("RGB", (pad + len(SEEDS) * (w + pad), h + 50 + pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for i, s in enumerate(SEEDS):
        x = pad + i * (w + pad)
        d.text((x, 12), f"seed {s}", fill="#f2a31c", font=font)
        im.paste(Image.open(out / f"{_name(s)}.png").convert("RGB").resize((w, h)), (x, 50))
    im.save(out / "sheets.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
