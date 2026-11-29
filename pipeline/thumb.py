"""The thumbnail: the story's most arresting picture, graded for a small phone screen, with 2-4 huge words set
beside (never over) the person in it, the last word lit in amber, and the channel's name as a small mark.
YouTube covers the bottom-right corner with the running time, so nothing important goes there."""
import os
import re

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from .config import ROOT

W, H = 1280, 720
FONTS = ROOT / "assets" / "fonts"
CREAM, AMBER = (250, 243, 228), (255, 179, 64)
PEOPLE = r"\b(man|woman|girl|boy|child|person|people|figure|keeper|wife|husband|mother|father|son|daughter|he|she|face|old|young|stranger|silhouette)\b"


def _font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def _subject(desc, cast_names=()):
    """The main person's box (x0, y0, x1, y1 in 0..1) from the vision step's regions; None if nobody is there."""
    names = [n.lower().split()[0] for n in cast_names if n]
    best = None
    for r in (desc or {}).get("regions", []) or []:
        lab, b = str(r.get("label", "")).lower(), r.get("box")
        if not (isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) for v in b)) or b[2] <= b[0]:
            continue
        if re.search(PEOPLE, lab) or any(n in lab for n in names):
            area = (b[2] - b[0]) * (b[3] - b[1])
            if best is None or area > best[0]:
                best = (area, [min(1.0, max(0.0, float(v))) for v in b])
    return best[1] if best else None


def _frame(im, box):
    """1280x720, pushed in on the person and set to one side (a third of the frame) so the words have the other.
    -> (picture, words on the left?, room for the words in px)"""
    w, h = im.size
    if not box:
        s = max(W / w, H / h)
        im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
        x0, y0 = (im.width - W) // 2, int((im.height - H) * 0.4)
        return im.crop((x0, y0, x0 + W, y0 + H)), True, int(W * 0.5)
    cx = (box[0] + box[2]) / 2
    left = cx >= 0.42                                  # the person goes right, the words left (or the other way)
    z = 1.32 if box[2] - box[0] < 0.45 else 1.15
    s = max(W / w, H / h) * z
    sw, sh = round(w * s), round(h * s)
    im = im.resize((sw, sh), Image.LANCZOS)
    want = 0.70 * W if left else 0.30 * W
    x0 = int(min(max(0, cx * sw - want), sw - W))
    y0 = int(min(max(0, box[1] * sh - 0.07 * H), sh - H))
    im = im.crop((x0, y0, x0 + W, y0 + H))
    edge = (box[0] * sw - x0) if left else (W - (box[2] * sw - x0))
    room = int(max(W * 0.38, min(W * 0.56, edge - W * 0.075)))
    return im, left, room


def _lines(words):
    if len(words) <= 2:
        return [" ".join(words)] if len(" ".join(words)) <= 9 else words
    best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
    return [" ".join(words[:best]), " ".join(words[best:])]


def make(image_path, text, out, desc=None, cast_names=()):
    im = Image.open(image_path).convert("RGB")
    im, left, room = _frame(im, _subject(desc, cast_names))
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = ImageEnhance.Color(im).enhance(1.12)
    # darken that side and the edges so the words stand out at any size
    shade = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(shade)
    for x in range(W):
        t = (1 - x / W) if left else x / W
        d.line([(x, 0), (x, H)], fill=int(190 * max(0.0, t - 0.25) / 0.75) if t > 0.25 else 0)
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse((-W * 0.15, -H * 0.2, W * 1.15, H * 1.2), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    shade = Image.composite(shade, Image.new("L", (W, H), 150), vig)
    im = Image.composite(Image.new("RGB", (W, H), (6, 6, 10)), im, shade)

    words = (text or "").upper().split()[:5]
    if words:
        lines = _lines(words)
        box_w, box_h = room, int(H * 0.62)
        size = 260
        while size > 60:
            f = _font("Anton-latin.ttf", size)
            dd = ImageDraw.Draw(im)
            widths = [dd.textlength(l, font=f) for l in lines]
            if max(widths) <= box_w and size * 1.02 * len(lines) <= box_h:
                break
            size -= 6
        f = _font("Anton-latin.ttf", size)
        lh = int(size * 1.02)
        y0 = int(H * 0.47 - lh * len(lines) / 2)
        x_edge = int(W * 0.055)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        glow = Image.new("L", (W, H), 0)
        ld, gd = ImageDraw.Draw(layer), ImageDraw.Draw(glow)
        for i, l in enumerate(lines):
            lw = ld.textlength(l, font=f)
            x = x_edge if left else W - x_edge - lw
            y = y0 + i * lh
            gd.text((x, y), l, font=f, fill=255, stroke_width=10, stroke_fill=255)
            last = i == len(lines) - 1
            if last and " " in l:            # the last word lit in amber
                head, tail = l.rsplit(" ", 1)
                ld.text((x, y), head + " ", font=f, fill=CREAM, stroke_width=4, stroke_fill=(0, 0, 0))
                ld.text((x + ld.textlength(head + " ", font=f), y), tail, font=f, fill=AMBER, stroke_width=4, stroke_fill=(0, 0, 0))
            else:
                ld.text((x, y), l, font=f, fill=AMBER if last and len(lines) > 1 else CREAM, stroke_width=4, stroke_fill=(0, 0, 0))
        glow = glow.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.8))
        im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, glow)
        im.paste(layer, (0, 0), layer)
        # the channel's mark above the words, on the same side
        mf = _font("CormorantSC-Medium-latin.ttf", 34)
        mark = "T H E   H O L L O W   H O U R"
        md = ImageDraw.Draw(im)
        mw = md.textlength(mark, font=mf)
        mx = x_edge if left else W - x_edge - mw
        my = max(18, y0 - 58)
        md.text((mx + 2, my + 2), mark, font=mf, fill=(0, 0, 0))
        md.text((mx, my), mark, font=mf, fill=(236, 226, 203))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out, "JPEG", quality=92, optimize=True)
    return out
