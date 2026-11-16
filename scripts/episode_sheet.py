"""Draws one episode's frames in the direction the owner chose on 16 Nov 2026: semi-realistic painting; each speaker in a
frame of their own, far enough back that the place reads; a standing wise host who answers, a guest who asks, and some
episodes a person from history. Two host candidates, so the owner picks the face of the channel:

    python scripts/episode_sheet.py <out dir> [--kaggle]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.providers import drawing

W, H = 864, 1536  # 9:16, multiples of 16
PLACE = ("in an old night train compartment with wooden panels and deep red seats, a warm reading lamp, the dark window "
         "beside them full of passing city lights, the compartment clearly visible around them")
SHOT = "medium-wide shot, seated, seen from the knees up, facing the opposite seat at three-quarters, mouth gently closed"
# The owner, 16 Nov 2026: the first episode sheet looked too real, "not a painting". The style goes back to the first host
# sheet's, which the owner's "semi-realistic painting" meant: soft illustration, anime-influenced, simplified shading.
STYLE = ("soft illustrated digital painting, anime-influenced semi-realistic characters, gentle simplified shading, painterly "
         "background, muted colours, warm lamplight against cool night blue, gentle film grain, emotional and quiet, vertical "
         "composition. No text, no letters, no logos.")
FRAMES = {
    "host A": "a wise gentle man in his fifties with a short salt-and-pepper beard, warm brown eyes with smile lines, a linen shirt and an old wool vest",
    "host B": "a graceful woman in her fifties with silver-streaked hair tied back, warm knowing eyes, a soft knitted shawl over a dark dress",
    "guest": "a young woman in her twenties with tired red eyes, a denim jacket, holding her phone in her lap, leaning forward as if asking",
    "history": "Socrates, the ancient Greek philosopher, an old man with a curly grey beard and a simple cloak, calm amused eyes",
}
SEED = 1116


def main(out: Path, on_kaggle: bool = False) -> None:
    """on_kaggle: drawn on Kaggle's free GPU with the same model (scripts/kaggle_draw.py), when Cloudflare's free neurons
    for the day are gone (the owner, 16 Nov 2026: Kaggle, not Modal)."""
    out.mkdir(parents=True, exist_ok=True)
    spent = 0
    missing = {name: who for name, who in FRAMES.items() if not (out / f"soft_{name.replace(' ', '_')}.png").exists()}
    if on_kaggle and missing:
        import kaggle_draw
        asks = [{"name": f"soft_{name.replace(' ', '_')}", "prompt": f"{SHOT}: {who}, {PLACE}. {STYLE}", "width": W, "height": H, "seed": SEED}
                for name, who in missing.items()]
        kaggle_draw.draw(asks, out)
        missing = {}
    for name, who in missing.items():
        spent += drawing.draw(f"{SHOT}: {who}, {PLACE}. {STYLE}", out / f"soft_{name.replace(' ', '_')}.png", width=W, height=H, seed=SEED)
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
        im.paste(Image.open(out / f"soft_{name.replace(' ', '_')}.png").convert("RGB").resize((w, h)), (x, pad + label))
    im.save(out / "episode-soft.jpg", quality=90)


if __name__ == "__main__":
    main(Path(sys.argv[1]), on_kaggle="--kaggle" in sys.argv)
