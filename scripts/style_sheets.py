"""Draws the style candidates the owner chooses the channel's one drawn style from: the same two everyday scenes in each
style, side by side on one sheet. Run once, before the line draws anything:

    python scripts/style_sheets.py <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.providers import drawing

SCENES = {
    "buffet": "a nearly empty all-you-can-eat buffet restaurant at dinner time, long rows of steel trays, one tired manager behind the counter reading a long bill",
    "aisle": "a shopper in a supermarket aisle holding a small cereal box and frowning at the price tag on the shelf",
}
STYLES = {
    "flat": "flat vector editorial illustration, clean geometric shapes, no outlines, subtle paper grain, limited palette of deep navy, warm amber and cream with a touch of coral, soft long shadows, generous negative space",
    "ink": "hand-drawn ink line illustration with a loose watercolour wash, magazine cartoon style, cream paper texture, muted navy and amber washes, simple expressive faces",
    "print": "1950s mid-century screen-print illustration, risograph grain and halftone dots, three inks only: navy, amber and cream, slightly misregistered, bold simple shapes",
    "clay": "soft 3D clay miniature diorama, handmade plasticine look, tilt-shift depth of field, warm studio light, palette of navy, amber and cream",
}
CLEAN = "No text, no letters, no words, no numbers, no logos."
SEED = 1116


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spent = 0
    for style, words in STYLES.items():
        for scene, what in SCENES.items():
            path = out / f"{style}_{scene}.png"
            if not path.exists():
                spent += drawing.draw(f"{what}. {words}. {CLEAN}", path, seed=SEED)
                print(style, scene, "drawn", flush=True)
    sheet(out)
    print("neurons", spent)


def sheet(out: Path) -> None:
    w, h, pad, label = 768, 432, 16, 56
    im = Image.new("RGB", (pad + len(SCENES) * (w + pad), len(STYLES) * (h + label + pad) + pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except OSError:
        font = ImageFont.load_default()
    for r, style in enumerate(STYLES):
        y = pad + r * (h + label + pad)
        d.text((pad, y + 6), f"{r + 1}. {style}", fill="#f2a31c", font=font)
        for c, scene in enumerate(SCENES):
            pic = Image.open(out / f"{style}_{scene}.png").convert("RGB").resize((w, h))
            im.paste(pic, (pad + c * (w + pad), y + label))
    im.save(out / "styles.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
