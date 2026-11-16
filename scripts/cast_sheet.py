"""Draws the candidates the owner chooses a dialogue channel's host from: each the same room, the same light, upright
for a Reel. Run once, before the line draws anything:

    python scripts/cast_sheet.py <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.providers import drawing

W, H = 864, 1536  # 9:16, multiples of 16
ROOM = ("seated in a worn armchair in a dim quiet room at dusk, one tall window behind casting soft beams of light, "
        "dust in the air, facing the viewer at three-quarters, mouth gently closed, calm still pose, full body visible")
STYLE = ("soft digital painting, anime-influenced, muted grey-blue near-monochrome palette with one warm amber glow from "
         "a small lamp, gentle film grain, cinematic and melancholic, vertical composition. No text, no letters, no logos.")
HOSTS = {
    "elder": "an old man with a short white beard, a knitted cardigan and kind tired eyes",
    "woman": "a calm woman in her thirties with short dark hair and a black turtleneck, thoughtful eyes",
    "stranger": "a quiet man in his forties with light stubble and a long grey coat, steady gaze",
    "cat": "a small round grey cat character in an oversized dark hoodie, big calm eyes, sitting like a person",
}
SEED = 1116


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spent = 0
    for name, who in HOSTS.items():
        path = out / f"host_{name}.png"
        if not path.exists():
            spent += drawing.draw(f"{who}, {ROOM}. {STYLE}", path, width=W, height=H, seed=SEED)
            print(name, "drawn", flush=True)
    sheet(out)
    print("neurons", spent)


def sheet(out: Path) -> None:
    w, h, pad, label = 432, 768, 16, 56
    im = Image.new("RGB", (pad + len(HOSTS) * (w + pad), h + label + 2 * pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except OSError:
        font = ImageFont.load_default()
    for c, name in enumerate(HOSTS):
        x = pad + c * (w + pad)
        d.text((x, pad), f"{c + 1}. {name}", fill="#f2a31c", font=font)
        im.paste(Image.open(out / f"host_{name}.png").convert("RGB").resize((w, h)), (x, pad + label))
    im.save(out / "hosts.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
