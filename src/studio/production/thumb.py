"""The thumbnail, the way the top explainer channels make theirs (research, 9 November 2026: 194 thumbnails from 25 channels).

What gets clicked is mostly what the picture is of: a known face, brand or place, a before and after, a number. So a model
acting as art director looks at everything the film already has (its archive photos, maps, charts and big numbers) and
proposes four thumbnails in different layouts, each with 2 to 4 words that add to the title instead of repeating it.
Code draws them (models break lettering), refuses any number the facts do not hold, and keeps the bottom-right corner
clear for YouTube's timestamp. A second look at phone size picks the best; the next two, in other layouts, are kept for
YouTube's Test & Compare. The channel's identity stays fixed (font, yellow and red boxes); the layout changes from film
to film, because one template with small differences is what YouTube's inauthentic-content rule describes."""
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from studio.core import jsonio, lessons, runtime
from studio.core.errors import CheckFailed, LLMError
from studio.core.numbers import numbers, value
from studio.providers import llm

W, H = 1920, 1080
PAGE = Path(__file__).parent / "page"
FONT = PAGE / "fonts" / "BarlowCondensed-ExtraBold.ttf"
FAMILIES = ("photo", "split", "map", "chart", "number")
DIRECTOR_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")
JUDGE_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")
MAX_WORDS = 4
MAX_LABEL = 10  # characters in each half's label on a split, like "1970" or "BEFORE"
DESIGNS = 4
KEEP = 3  # the chosen one and two more for Test & Compare, each in another layout
MIN_SIZE = 150  # px of type on a 1080 frame: below this the words do not read at phone size
MAX_SIZE = 250
RECENT = 2  # a layout used by either of the last two films loses a point
CORNERS = {"bl": (0.0, 0.45, 0.55, 1.0), "tl": (0.0, 0.0, 0.55, 0.55), "tr": (0.45, 0.0, 1.0, 0.55)}  # never bottom-right: the timestamp

DIRECTOR = """You are the art director of a top YouTube channel of {niche}. Design {count} thumbnails
for this film, each in a different layout where the material allows. What gets clicked is what the picture is of: a famous
face, a known brand or building, a place on a map, a before and after, one shocking number.

Layouts:
- photo: one picture, full frame. Pick the most striking and recognisable picture.
- split: two pictures side by side with a short label on each, like "1990" and "1992", or "BEFORE" and "AFTER".
- map: the map, with its main place pinned.
- chart: one bold line from the chart's numbers.
- number: one big number over a picture.

Words: 2 to {max_words} words in capitals that add something the title does not say: the stakes, a twist, a reaction, a
question. Never repeat the title. They must be true to the film: a number in the words must be in the facts. Pick one
word to stress (it goes on red): the one that carries the surprise.

Return JSON: {{"designs": [{{"layout": "photo", "use": ["P1"], "words": "THE DAY IT BROKE", "stress": "BROKE", "labels": []}}]}}
"use" lists the material ids: two photos for a split, one map for a map, one chart for a chart, one stat and optionally one
photo for a number, one photo otherwise. "labels" only for a split.

Title: {title}
Opening: {opening}
{history}
Material:
{material}

Facts:
{facts}"""

JUDGE = """These are {n} thumbnail candidates for a YouTube video titled "{title}", shown at phone size, numbered in the top
left corner. The film: {summary}
Score each from 1 to 10 as a top YouTube packaging expert would: does the story read in one second, is there one
clear subject, are the words easy to read and do they add to the title, would a curious viewer click, does it look made by
hand by a top channel, and does it make the same honest promise as the title and the film (a thumbnail that promises what
the film does not deliver scores 2 at most). Name any defect: words hard to read, a face or subject cut off, clutter,
something broken or ugly, a promise the film does not keep.
Return JSON: {{"scores": [{{"n": 1, "score": 7, "defect": ""}}]}}"""


def _num(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 10000 else f"{v:g}"


def fmt(v: float, unit: str) -> str:
    """A chart's last value with its unit: $B becomes $10.25B, % becomes 12%."""
    gap = " " if (unit or "").startswith(" ") else ""
    unit = (unit or "").strip()
    if unit.startswith("$"):
        return f"${_num(v)}{unit[1:]}"
    return f"{_num(v)}{gap}{unit}" if len(unit) <= 3 else _num(v)


def material(plan: dict, wd: Path) -> list[dict]:
    """Everything the film has that a thumbnail could show, each with an id the art director can name."""
    out, n = [], {"photo": 0, "map": 0, "chart": 0, "stat": 0}
    for s in plan.get("shots", []):
        if s.get("gone"):
            continue
        k = s.get("kind")
        if k in ("photo", "archive", "portrait", "picture", "drawing") and s.get("image") and (wd / s["image"]).exists():
            n["photo"] += 1
            out.append({"id": f"P{n['photo']}", "kind": "photo", "path": s["image"], "about": s.get("caption") or s.get("entity") or s.get("shows") or s.get("search", "")})
        elif k == "map" and s.get("still") and s.get("pins") and (wd / s["still"]).exists():
            n["map"] += 1
            out.append({"id": f"M{n['map']}", "kind": "map", "path": s["still"], "pins": s["pins"], "about": ", ".join(x["name"] for x in s["pins"])})
        elif k == "chart" and len(s.get("bars") or []) >= 2 and all(isinstance(b.get("value"), (int, float)) for b in s["bars"]):
            n["chart"] += 1
            out.append({"id": f"C{n['chart']}", "kind": "chart", "bars": s["bars"], "unit": s.get("unit", ""),
                        "about": f'{s.get("title", "")}: ' + ", ".join(f'{b["label"]} {b["value"]}' for b in s["bars"])})
        elif k in ("bars", "ranking") and len(s.get("bars") or s.get("items") or []) >= 2:  # the drawn kinds of visuals v3
            n["chart"] += 1
            bars = s.get("bars") or s.get("items")
            out.append({"id": f"C{n['chart']}", "kind": "chart", "bars": bars, "unit": s.get("unit", ""),
                        "about": f'{s.get("title", "")}: ' + ", ".join(f'{b["label"]} {b["value"]}' for b in bars)})
        elif k == "counter" and s.get("number"):
            n["stat"] += 1
            out.append({"id": f"S{n['stat']}", "kind": "stat", "number": s["number"], "about": f'{s["number"]} {s.get("label", "")}'})
        elif k == "stat" and s.get("number"):
            n["stat"] += 1
            out.append({"id": f"S{n['stat']}", "kind": "stat", "number": s["number"], "about": f'{s["number"]} {s.get("label", "")}'})
    return out


def _backed(text: str, pack: list[dict]) -> bool:
    """Every number in the words is in a fact, exactly."""
    held = {value(t) for e in pack for t in numbers(e.get("quote", ""))}
    return all(value(t) in held for t in numbers(text))


SPELLED = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                                         "seventeen eighteen nineteen twenty".split())}
SPELLED.update({w: n for w, n in (("thirty", 30), ("forty", 40), ("fifty", 50), ("sixty", 60), ("seventy", 70), ("eighty", 80), ("ninety", 90),
                                   ("hundred", 100), ("thousand", 1000))})
SPELLED.pop("one")  # "ONE MAN WON": in words "one" is how English says "a"


def _as_digits(words: list[str]) -> str:
    """The words with every spelled number written in digits, so it is checked like one: "FIFTEEN PERCENT" is 15."""
    return " ".join(str(SPELLED[w.lower().strip(".,!?")]) if w.lower().strip(".,!?") in SPELLED else w for w in words)


def design(raw: dict, mats: dict, pack: list[dict], title: str) -> dict | None:
    """A proposed thumbnail made safe to draw, or None: unknown material, too many words, a number no fact holds."""
    if not isinstance(raw, dict) or raw.get("layout") not in FAMILIES:
        return None
    use = [mats[i] for i in raw.get("use") or [] if isinstance(i, str) and i in mats]
    kinds = [m["kind"] for m in use]
    words = re.sub(r"[^\w\s?!%$.,'’-]", "", str(raw.get("words", ""))).upper().split()
    if len(words) > MAX_WORDS or " ".join(words) == title.upper().strip() or not _backed(_as_digits(words), pack):
        return None
    if raw["layout"] == "number" and numbers(_as_digits(words)):
        return None  # beside its big number the words name no other: "FIFTEEN PERCENT PANIC" stood beside 12% (10 Nov 2026)
    stress = str(raw.get("stress", "")).upper().strip()
    d = {"family": raw["layout"], "words": words, "stress": words.index(stress) if stress in words else -1}
    photos = [m for m in use if m["kind"] == "photo"]
    if d["family"] == "photo" and photos:
        d["bg"] = photos[0]["path"]
    elif d["family"] == "split" and len(photos) >= 2:
        labels = [str(x).upper().strip() for x in (raw.get("labels") or [])][:2]
        if len(labels) != 2 or any(not x or len(x) > MAX_LABEL for x in labels) or not _backed(" ".join(labels), pack):
            return None
        d.update(bg=photos[0]["path"], bg2=photos[1]["path"], labels=labels)
    elif d["family"] == "map" and "map" in kinds:
        m = use[kinds.index("map")]
        d.update(bg=m["path"], map={"pins": m["pins"]})
    elif d["family"] == "chart" and "chart" in kinds:
        c = use[kinds.index("chart")]
        d.update(chart={"bars": c["bars"], "end": fmt(c["bars"][-1]["value"], c["unit"])}, bg=photos[0]["path"] if photos else None)
    elif d["family"] == "number" and "stat" in kinds:
        # a number on a flat colour looks unfinished: behind it a photo, else the film's own map, else no such design
        plate = next((m for m in mats.values() if m["kind"] == "map"), None)
        if not photos and not plate:
            return None
        d.update(number=use[kinds.index("stat")]["number"], bg=photos[0]["path"] if photos else plate["path"], plate=not photos)
    else:
        return None
    return d


def _busy(im: Image.Image, box: tuple) -> float:
    w, h = im.size
    part = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    return ImageStat.Stat(part.convert("L").filter(ImageFilter.FIND_EDGES)).mean[0]


def corner(d: dict, wd: Path) -> str:
    """Where the words go: the calmest corner of the picture, away from a map's pin, never bottom-right."""
    if d["family"] == "split":
        return "bl"
    if d["family"] == "number":
        return "bl" if d["number"] else "tl"
    if d["family"] == "chart":
        return "tl"
    if d["family"] == "map":
        return "tl" if d["map"]["pins"][0]["x"] >= W / 2 else "tr"
    im = Image.open(wd / d["bg"]).convert("RGB")
    k = max(W / im.width, H / im.height)  # the same centre crop the page's object-fit makes
    im = im.resize((max(1, round(im.width * k / 8)), max(1, round(im.height * k / 8))))
    cw, ch = W // 8, H // 8
    im = im.crop(((im.width - cw) // 2, (im.height - ch) // 2, (im.width - cw) // 2 + cw, (im.height - ch) // 2 + ch))
    return min(CORNERS, key=lambda c: _busy(im, CORNERS[c]))


def page(d: dict, wd: Path, logo: Path | None) -> str:
    side = d["side"]
    data = {**d, "bg": (wd / d["bg"]).as_uri() if d.get("bg") else None, "bg2": (wd / d["bg2"]).as_uri() if d.get("bg2") else None,
            "logo": logo.as_uri() if logo and logo.exists() else None, "maxSize": MAX_SIZE,
            "maxWidth": 1100 if d["family"] in ("photo", "map", "split") else 1000, "maxHeight": 560 if side != "bl" else 600}
    html = (PAGE / "thumb.html").read_text(encoding="utf-8")
    return html.replace("__THUMB__", json.dumps(data)).replace("FONTS/", (PAGE / "fonts").as_uri() + "/")


def shoot(html: str, wd: Path, out: Path) -> dict | None:
    """Draws one page and returns where the words landed (None when it has none)."""
    from playwright.sync_api import sync_playwright  # only the machines that render have it

    src = wd / f".{out.stem}.html"
    src.write_text(html, encoding="utf-8")
    errors = []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
            p = b.new_page(viewport={"width": W, "height": H})
            p.on("pageerror", lambda e: errors.append(str(e)[:300]))
            p.goto(src.as_uri(), timeout=120000)
            p.evaluate("window.ready")
            box = p.evaluate("window.wordsBox")
            p.screenshot(path=str(out), type="jpeg", quality=90)
            b.close()
    finally:
        src.unlink(missing_ok=True)
    if errors:
        print(f"the thumbnail page reported an error: {errors[0]}", flush=True)  # the thumbnail goes on
    return box


def readable(box: dict | None, words: list[str]) -> bool:
    """Words large enough to read at phone size, out of the timestamp's corner."""
    if not words:
        return True
    return bool(box) and box["size"] >= MIN_SIZE and not (box["x"] + box["w"] > W * 0.72 and box["y"] + box["h"] > H * 0.8)


def grid(paths: list[Path], out: Path) -> None:
    """The candidates side by side at phone size, numbered, as the judge sees them."""
    w, h = 480, 270
    sheet = Image.new("RGB", (w * 2 + 30, h * ((len(paths) + 1) // 2) + 15 * ((len(paths) + 1) // 2 + 1)), "#ffffff")
    font = ImageFont.truetype(str(FONT), 44)
    for k, path in enumerate(paths):
        x, y = 10 + (k % 2) * (w + 10), 15 + (k // 2) * (h + 15)
        sheet.paste(Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
        ImageDraw.Draw(sheet).rectangle((x, y, x + 54, y + 54), fill="#111")
        ImageDraw.Draw(sheet).text((x + 27, y + 27), str(k + 1), font=font, fill="#fff", anchor="mm")
    sheet.save(out, quality=90)


def judge(paths: list[Path], title: str, wd: Path, summary: str = "") -> list[float]:
    """Scores from a model looking at all of them at phone size; it catches defects better than it picks winners."""
    sheet = wd / ".thumbs.jpg"
    grid(paths, sheet)
    try:
        res = llm.complete(JUDGE.format(n=len(paths), title=title, summary=summary or "(not given)"), json_schema={}, image_paths=[sheet], temperature=0.0, models=JUDGE_MODELS)
    except LLMError:
        return [5.0] * len(paths)  # no judge today: the art director's order stands
    finally:
        sheet.unlink(missing_ok=True)
    scores = [5.0] * len(paths)
    for s in llm.keyed(res, "scores").get("scores", []):
        if isinstance(s, dict) and isinstance(s.get("n"), int) and 1 <= s["n"] <= len(paths) and isinstance(s.get("score"), (int, float)):
            scores[s["n"] - 1] = float(s["score"]) - (1 if str(s.get("defect", "")).strip() else 0)  # it also names defects that are not there
    return scores


def recent_families(store, p) -> list[str]:
    """The layouts of the last films before this one, so the channel page never looks like one template."""
    earlier = [q for q in store.all() if q.id != p.id and (store.workdir(q) / "thumb.json").exists()]
    return [jsonio.read(store.workdir(q) / "thumb.json", {}).get("family") for q in earlier[-RECENT:]]


def fallback(mats: list[dict], title: str) -> dict:
    """With no usable design, the first picture and the title's first words: a thumbnail is never missing."""
    photo = next((m for m in mats if m["kind"] == "photo"), None)
    words = title.upper().split()[:MAX_WORDS]
    if photo:
        return {"family": "photo", "bg": photo["path"], "words": words, "stress": -1}
    return {"family": "number", "number": "", "bg": None, "words": words, "stress": -1}


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    script = jsonio.read(wd / "script.json", None)
    pack = jsonio.read(wd / "evidence.json", []) or []
    if not plan or not script:
        raise CheckFailed("the shot plan or script is missing")
    title = script["title"]
    mats = material(plan, wd)
    opening = " ".join(s["text"] for s in script["chapters"][0]["sentences"][:4])
    listing = "\n".join(f'{m["id"]} ({m["kind"]}): {m["about"]}' for m in mats) or "(no pictures)"
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    try:
        res = llm.complete(DIRECTOR.format(niche=store.channel.niche or store.channel.format, count=DESIGNS, max_words=MAX_WORDS, title=title, opening=opening, material=listing, facts=facts,
                                                 history=lessons.thumbnails(store)),
                           json_schema={}, temperature=0.9, models=DIRECTOR_MODELS)
        raw = llm.keyed(res, "designs").get("designs", [])
    except LLMError:
        raw = []
    by_id = {m["id"]: m for m in mats}
    designs = [d for d in (design(r, by_id, pack, title) for r in raw) if d] or [fallback(mats, title)]
    logo = runtime.cfg().channels_dir / store.channel.slug / "logo.png"  # the channel's mark, once it has one
    drawn = []
    for k, d in enumerate(designs):
        d["side"] = corner(d, wd)
        out = wd / f".cand{k}.jpg"
        box = shoot(page(d, wd, logo), wd, out)
        if readable(box, d["words"]):
            drawn.append((d, out))
        else:
            out.unlink(missing_ok=True)
    if not drawn:  # nothing read well: the plainest design, drawn without the test, rather than no thumbnail
        d = fallback(mats, title)
        d["side"] = corner(d, wd) if d.get("bg") else "tl"
        out = wd / ".cand0.jpg"
        shoot(page(d, wd, logo), wd, out)
        drawn = [(d, out)]
    scores = judge([o for _, o in drawn], title, wd, opening) if len(drawn) > 1 else [5.0]
    recent = recent_families(store, p)
    ranked = sorted(range(len(drawn)), key=lambda k: -(scores[k] - (1 if drawn[k][0]["family"] in recent else 0)))
    keep, seen = [], set()
    for k in ranked:  # the best, then the best of other layouts
        if drawn[k][0]["family"] not in seen:
            keep.append(k)
            seen.add(drawn[k][0]["family"])
    keep = (keep + [k for k in ranked if k not in keep])[:KEEP]
    names = ["thumb.jpg"] + [f"thumb_{n}.jpg" for n in range(2, KEEP + 1)]
    for old in names:
        (wd / old).unlink(missing_ok=True)
    for name, k in zip(names, keep):
        drawn[k][1].replace(wd / name)
    for d, out in drawn:
        out.unlink(missing_ok=True)
    best = drawn[keep[0]][0]
    meta = {"family": best["family"], "words": " ".join(best["words"]),
            "kept": [{"file": n, "family": drawn[k][0]["family"], "words": " ".join(drawn[k][0]["words"]), "score": scores[k]} for n, k in zip(names, keep)],
            "considered": len(designs), "drawn": len(drawn)}
    jsonio.write(wd / "thumb.json", meta)
    return {"words": meta["words"], "family": meta["family"], "others": len(keep) - 1}
