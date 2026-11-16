"""The owner, 16 Nov 2026, on the soft train sheet: one place for every film would bore; the colour loses the grave, serious
mood; the people come out wrong (the guest's legs). So: the host stays, the place changes with the subject, every place in
one grade (muted, low-key, one warm light), and people framed from the waist up so no legs or feet are drawn. History
episodes happen in the person's own world. Drawn on Kaggle (scripts/kaggle_draw.py):

    uv run --with kaggle --with six python scripts/mood_sheet.py <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 864, 1536  # 9:16, multiples of 16
HOST = "a wise gentle man in his fifties with a short salt-and-pepper beard, warm tired eyes, a dark wool coat over a plain shirt"
FRAMING = "framed from the waist up, seated, hands resting out of frame, facing the opposite side at three-quarters, mouth gently closed"
GRADE = ("soft illustrated digital painting, anime-influenced semi-realistic, simplified shading, muted desaturated palette "
         "close to monochrome, low-key cinematic lighting, deep shadows, a single warm light source, quiet grave and solemn "
         "mood, gentle film grain, vertical composition. No text, no letters, no logos.")
PLACES = {  # name: (who, where) — the subject each place serves is in the name
    "love - bus stop": (HOST, "at a lonely bus stop at night in the rain, one streetlight above, wet glass shelter"),
    "regret - platform": (HOST, "on a bench of an empty train platform at dawn, thick fog, a distant signal light"),
    "loneliness - laundromat": (HOST, "in an empty laundromat at two in the morning, rows of still machines, one warm vending light"),
    "purpose - cabin": (HOST, "in a mountain cabin beside a low fireplace, snow falling past the dark window"),
    "fear - corridor": (HOST, "on a bench in a long hospital corridor at night, most lights off, one lamp at the far end"),
    "self - lighthouse": (HOST, "in the lamp room of a lighthouse at night, the great lens behind him, the dark sea below"),
    "history - Socrates": ("Socrates, the ancient Greek philosopher, an old man with a curly grey beard and a simple cloak, calm eyes",
                           "in a stone prison cell in Athens at dusk, a clay cup on a ledge, light through a small barred window"),
    "history - Sadako": ("Sadako Sasaki, a twelve-year-old Japanese girl in a 1950s hospital gown, gentle tired smile",
                         "beside a hospital window in 1955 Hiroshima, strings of folded paper cranes hanging around her"),
}
SEED = 1116


def _file(name: str) -> str:
    return "mood_" + "".join(c if c.isalnum() else "_" for c in name)


def main(out: Path) -> None:
    import kaggle_draw
    out.mkdir(parents=True, exist_ok=True)
    asks = [{"name": _file(n), "prompt": f"{who}, {FRAMING}, {where}. {GRADE}", "width": W, "height": H, "seed": SEED}
            for n, (who, where) in PLACES.items() if not (out / f"{_file(n)}.png").exists()]
    if asks:
        kaggle_draw.draw(asks, out)
    sheet(out)


def sheet(out: Path) -> None:
    w, h, pad, label = 300, 533, 14, 44
    cols = 4
    rows = (len(PLACES) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (w + pad), rows * (h + label + pad) + pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    for i, name in enumerate(PLACES):
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + label + pad)
        d.text((x, y + 6), f"{i + 1}. {name}", fill="#f2a31c", font=font)
        im.paste(Image.open(out / f"{_file(name)}.png").convert("RGB").resize((w, h)), (x, y + label))
    im.save(out / "moods.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
