"""One host, one face, a new pose each film (the owner, 16 Nov 2026), every hand checked finger by finger
(production.hands). Each pose is drawn twice on Kaggle from the host's reference picture; the sheet marks which pass:

    uv run --with kaggle --with six python scripts/pose_sheet.py <host reference.png> <out dir>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.production import hands

W, H = 864, 1536
SAME = "the same man as in the reference picture, same face, same beard and hair, same dark wool coat"
GRADE = ("soft illustrated digital painting, anime-influenced semi-realistic, simplified shading, muted desaturated palette "
         "close to monochrome, low-key cinematic lighting, deep shadows, a single warm light source, quiet grave and solemn "
         "mood, gentle film grain, vertical composition. No text, no letters, no logos.")
POSES = {
    "bus stop - leaning": "leaning forward on the bench with his elbows on his knees and his hands loosely clasped, at a lonely bus stop at night in the rain",
    "cabin - mug": "holding a warm mug with both hands, sitting beside a low fireplace in a mountain cabin, snow past the window",
    "lighthouse - window": "standing at the window of a lighthouse lamp room with his hands in his coat pockets, the dark sea outside",
    "platform - looking down": "sitting on a bench of a foggy train platform at dawn, looking down, one hand resting on the bench",
}
SEEDS = (11, 12)


def _name(pose: str, seed: int) -> str:
    return "pose_" + "".join(c if c.isalnum() else "_" for c in pose) + f"_{seed}"


def main(ref: Path, out: Path) -> None:
    import kaggle_draw
    out.mkdir(parents=True, exist_ok=True)
    asks = [{"name": _name(p, s), "prompt": f"{SAME}, {what}, framed from the knees up. {GRADE}", "width": W, "height": H, "seed": s, "refs": ["host"]}
            for p, what in POSES.items() for s in SEEDS if not (out / f"{_name(p, s)}.png").exists()]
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
