"""Draws the frames of a dialogue channel's concept for the owner to see (16 Nov 2026, "3 AM": at three in the morning
one of your feelings comes to talk). Each speaker has a frame of their own; the room is shown wide once:

    python scripts/concept_sheet.py <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.providers import drawing

W, H = 864, 1536  # 9:16, multiples of 16
ROOM = "a small dark bedroom at three in the morning, moonlight through the window, the cold glow of a phone"
STYLE = ("high quality anime film still, cinematic, clean expressive character design, deep blue night palette, "
         "emotional and quiet, vertical composition. No text, no letters, no numbers, no logos.")
ME = "a young man in his twenties with messy dark hair and a grey t-shirt"
FRAMES = {
    "the room": f"wide shot of {ROOM}, {ME} sitting on his bed with his knees up, and at the foot of the bed a tall gentle "
                "figure made of pale blue mist and faint starlight, the whole room visible",
    "me": f"medium shot of {ME} sitting on his bed in {ROOM}, knees up, phone glowing in his hand, tired honest eyes, "
          "mouth gently closed",
    "loneliness": f"medium shot of a tall gentle figure made of pale blue mist and faint starlight, a soft featureless face "
                  f"with two kind glowing eyes, sitting at the edge of the bed in {ROOM}, cold blue glow",
    "anxiety": f"medium shot of a small restless creature made of tangled black scribbles with many tiny glowing red eyes, "
               f"perched on the desk chair in {ROOM}, the room tinted dark red",
}
SEED = 1116


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spent = 0
    for name, what in FRAMES.items():
        path = out / f"concept_{name.replace(' ', '_')}.png"
        if not path.exists():
            spent += drawing.draw(f"{what}. {STYLE}", path, width=W, height=H, seed=SEED)
            print(name, "drawn", flush=True)
    sheet(out)
    print("neurons", spent)


def sheet(out: Path) -> None:
    w, h, pad, label = 360, 640, 16, 52
    im = Image.new("RGB", (pad + len(FRAMES) * (w + pad), h + label + 2 * pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except OSError:
        font = ImageFont.load_default()
    for i, name in enumerate(FRAMES):
        x = pad + i * (w + pad)
        d.text((x, pad + 4), f"{i + 1}. {name}", fill="#f2a31c", font=font)
        im.paste(Image.open(out / f"concept_{name.replace(' ', '_')}.png").convert("RGB").resize((w, h)), (x, pad + label))
    im.save(out / "3am.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
