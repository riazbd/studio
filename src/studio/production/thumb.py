"""The thumbnail: the film's strongest picture and a few big words. The words are drawn by code, because models break lettering."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import llm

W, H = 1280, 720
FONT = Path(__file__).parent / "page" / "fonts" / "BarlowCondensed-Bold.ttf"
MODELS = ("gemini-3.5-flash-lite",)
MAX_WORDS = 6
PROMPT = """Write the words for a YouTube thumbnail for this documentary, in {max_words} words or fewer. They must make someone curious without repeating the title, and must be true to the film. Plain capitals, no punctuation except a question mark.
Return JSON: {{"words": "..."}}

Title: {title}
Opening: {opening}"""


def _background(wd: Path, plan: dict) -> Image.Image:
    """The first real picture in the film, or dark navy when it has none."""
    pic = next((s.get("plate") or s.get("image") for s in plan["shots"] if s.get("plate") or s.get("image")), None)
    if not pic or not (wd / pic).exists():
        return Image.new("RGB", (W, H), "#070c14")
    im = Image.open(wd / pic).convert("RGB")
    k = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    left, top = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((left, top, left + W, top + H))


def lines(words: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    out, cur = [], ""
    for w in words.split():
        trial = f"{cur} {w}".strip()
        if font.getlength(trial) <= width or not cur:
            cur = trial
        else:
            out.append(cur)
            cur = w
    return out + ([cur] if cur else [])


def draw(background: Image.Image, words: str) -> Image.Image:
    """Largest size at which the words fit in three lines on the left two thirds, in the film's own label style."""
    for size in range(150, 50, -6):
        font = ImageFont.truetype(str(FONT), size)
        rows = lines(words, font, 900)
        if len(rows) <= 3 and all(font.getlength(r) <= 900 for r in rows):
            break
    im = background.copy()
    shade = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shade).rectangle((0, 0, 980, H), fill=150)
    im.paste(Image.new("RGB", (W, H), "#070c14"), mask=shade.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(im)
    pad, gap = 22, 14
    row = size + pad
    y = (H - row * len(rows) - gap * (len(rows) - 1)) // 2
    for r in rows:
        w = font.getlength(r)
        d.rectangle((56, y, 56 + w + pad * 2, y + row), fill="#f2a31c")
        d.text((56 + pad, y + row / 2), r, font=font, fill="#14171c", anchor="lm")
        y += row + gap
    return im


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    script = jsonio.read(wd / "script.json", None)
    if not plan or not script:
        raise CheckFailed("the shot plan or script is missing")
    opening = " ".join(s["text"] for s in script["chapters"][0]["sentences"][:3])
    res = llm.complete(PROMPT.format(max_words=MAX_WORDS, title=script["title"], opening=opening), json_schema={}, temperature=0.8, models=MODELS)
    words = " ".join(str(res.get("words", "") if isinstance(res, dict) else "").upper().split()[:MAX_WORDS]) or script["title"].upper()
    draw(_background(wd, plan), words).save(wd / "thumb.jpg", quality=92)
    return {"words": words}
