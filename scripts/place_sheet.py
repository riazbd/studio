"""Draws the places the owner chooses a dialogue channel's setting from (16 Nov 2026: the first sheet copied the sample
page's dim room; the owner asked for a better place of our own). Each place seats two people face to face, so the cut from
one to the other is natural, and holds something that moves by itself (rain, passing lights, fire) for the render to
animate. The same person sits in each, waist up, so the places compare:

    python scripts/place_sheet.py <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.providers import drawing

W, H = 864, 1536  # 9:16, multiples of 16
WHO = "an old man with a short white beard and a knitted cardigan, kind tired eyes, mouth gently closed, seen waist up, facing the viewer at three-quarters"
STYLE = "soft cinematic digital painting, anime-influenced, gentle film grain, emotional and quiet, vertical composition. No text, no letters, no logos."
PLACES = {
    "train": "sitting by the window of an old night train compartment, facing seats, warm reading lamp, blurred city lights streaking past the dark window, deep blue and amber",
    "cafe": "sitting in a small corner booth of an empty café late at night, rain running down the big window behind him, neon reflections in the wet street, two cups of tea on the table, teal and warm pink",
    "rooftop": "sitting on an old rooftop at night beside a string of warm bulbs, the city glowing far below, a few stars, cool navy sky and warm gold light",
    "campfire": "sitting on a log by a small campfire in a dark pine forest, orange firelight on his face, sparks rising, deep green and ember orange",
    "library": "sitting in a leather chair in an old library at night, tall shelves fading into shadow, one candle and a green desk lamp, rain on a high arched window, umber and green",
    "busstop": "sitting on the bench of a lonely bus stop at night in the rain, a single streetlight above, puddles reflecting the light, cold blue and sodium orange",
}
SEED = 1116


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spent = 0
    for name, where in PLACES.items():
        path = out / f"place_{name}.png"
        if not path.exists():
            spent += drawing.draw(f"{WHO}, {where}. {STYLE}", path, width=W, height=H, seed=SEED)
            print(name, "drawn", flush=True)
    sheet(out)
    print("neurons", spent)


def sheet(out: Path) -> None:
    w, h, pad, label = 360, 640, 16, 52
    cols = 3
    rows = (len(PLACES) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (w + pad), rows * (h + label + pad) + pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except OSError:
        font = ImageFont.load_default()
    for i, name in enumerate(PLACES):
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + label + pad)
        d.text((x, y + 4), f"{i + 1}. {name}", fill="#f2a31c", font=font)
        im.paste(Image.open(out / f"place_{name}.png").convert("RGB").resize((w, h)), (x, y + label))
    im.save(out / "places.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
