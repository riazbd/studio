"""One host, one face, a new pose each film (the owner, 16 Nov 2026), every hand checked finger by finger
(production.hands). Each pose is drawn twice on Kaggle from the host's character sheet (scripts/character_sheet.py); the sheet marks which pass:

    uv run --with kaggle --with six python scripts/pose_sheet.py <host reference.png> <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.production import hands

W, H = 864, 1536
SAME = "the man from the reference sheet, same face, same beard and hair, same dark wool coat,"
GRADE = ("soft illustrated digital painting, anime-influenced semi-realistic, simplified shading, muted desaturated palette "
         "close to monochrome, low-key cinematic lighting, deep shadows, a single warm light source, quiet grave and solemn "
         "mood, gentle film grain, vertical composition. No text, no letters, no logos.")
POSES = {  # name: (place, pose). The place is said first: drawn from a scene, the reference's scene came along
    "bus stop - leaning": ("a lonely glass bus shelter at night in the rain, one streetlight above, wet street",
                           "sits leaning forward on the bench with his elbows on his knees and his hands loosely clasped"),
    "cabin - mug": ("inside a small log cabin in the mountains, a low stone fireplace, snow falling past the dark window",
                    "sits beside the fire holding a warm mug in both hands"),
    "lighthouse - window": ("the round lamp room at the top of a lighthouse at night, the great glass lens behind him, the dark sea far below",
                            "stands at the window with his hands in his coat pockets"),
    "platform - looking down": ("an empty railway platform at dawn in thick fog, a distant signal light, rails beside the platform edge",
                                "sits on an iron platform bench, looking down, one hand resting on the bench"),
}
SEEDS = (11, 12)
LEAD = ""  # said before the place: what the picture is, when the framing must win over the place
FRAMING = "framed from the knees up, the place clearly visible around him"


def _name(pose: str, seed: int) -> str:
    return "pose_" + "".join(c if c.isalnum() else "_" for c in pose) + f"_{seed}"


def main(ref: Path, out: Path) -> None:
    import kaggle_draw
    out.mkdir(parents=True, exist_ok=True)
    asks = [{"name": _name(p, s), "prompt": f"{LEAD}{where}. In it {SAME} {what}, {FRAMING}. {GRADE}", "width": W, "height": H, "seed": s, "refs": ["host"]}
            for p, (where, what) in POSES.items() for s in SEEDS if not (out / f"{_name(p, s)}.png").exists()]
    if asks:
        kaggle_draw.draw(asks, out, refs={"host": ref})
    verdicts = {(p, s): hands.check(out / f"{_name(p, s)}.png") for p in POSES for s in SEEDS}
    for k, v in verdicts.items():
        print(k, "PASS" if v["ok"] else f"FAIL: {v['why']}", flush=True)
    sheet(out, verdicts)


def sheet(out: Path, verdicts: dict) -> None:
    w, h, pad, label = 300, 533, 14, 70
    cols = len(SEEDS) * 2
    rows = (len(POSES) * len(SEEDS) + cols - 1) // cols
    im = Image.new("RGB", (pad + cols * (w + pad), rows * (h + label + pad) + pad), "#111")
    d = ImageDraw.Draw(im)
    try:
        font, small = ImageFont.truetype("arial.ttf", 22), ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = small = ImageFont.load_default()
    for i, (key, v) in enumerate(verdicts.items()):
        pose, seed = key
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + label + pad)
        d.text((x, y + 4), f"{pose} ({seed})", fill="#f2a31c", font=font)
        d.text((x, y + 34), "hands OK" if v["ok"] else ("FAIL " + v["why"])[:44], fill="#5c5" if v["ok"] else "#e55", font=small)
        im.paste(Image.open(out / f"{_name(pose, seed)}.png").convert("RGB").resize((w, h)), (x, y + label))
    im.save(out / "poses.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
