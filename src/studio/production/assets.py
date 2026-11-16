"""Everything a shot shows, fetched before any frame is drawn. A missing picture changes a shot; it never stops a film."""
import hashlib
import io
import subprocess

import numpy as np
import requests
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError, QuotaExhausted
from studio.production import variety
from studio.providers import commons, drawing, earth, geo, kaggle, llm, pixabay, wikipedia

W, H = 1920, 1080
FIT_W, FIT_H = 1500, 800  # room on screen for places, leaving space for their labels
SPAN = 12.0  # degrees: the narrowest map, so a city sits inside its country rather than on an empty field
HOME = (50.0, 40.0)  # degrees: a country bigger than this is framed around the place instead of whole
AROUND = 14.0  # degrees either side of a place in a country too big to show whole: New York alone filled the screen with amber
WIDE = 2.6  # a flight in starts this much wider than where it lands
PUSH = 1.08  # a route is drawn under a slow push instead of a flight
ROLE = 90  # characters of who a person is, under their name on a card
REGION = 2.5  # degrees: a place wider than this is a country or region, lit rather than dotted
MARGIN = 1.3  # how far beyond the screen the drawn country shapes reach
NAMES = 6  # country names on one map at most
SEA, LAND, BORDER, LIT, LIT2, INK = "#24506e", "#e6dfcf", "#b4a98f", "#f2a31c", "#f7c873", "#7d735f"
MAX_LOOKS = 5
MAX_BORROW = 3
CLIPS_PER_SEARCH = 30
JUDGE_MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")  # flash-lite alone let Canada House into a story about the pound
JUDGE = """A documentary needs a picture of: {wanted}
Does this image really show that? Answer false for anything merely related by name, for protests, fighting, injured people or identifiable people in distress, for images with big text or logos on them,
and for the subject dressed up for some event (coloured floodlights, decorations, a festival, a campaign day): the documentary needs it as it ordinarily looks.
Return JSON: {{"shows": true}} or {{"shows": false}}"""


def _fit(x0: float, y0: float, x1: float, y1: float) -> list[float]:
    """The camera (centre x, centre y, scale) that fits this box of map units on screen, never closer than SPAN."""
    least = SPAN / 360 * earth.WORLD
    w, h = max(x1 - x0, least), max(y1 - y0, least * FIT_H / FIT_W)
    k = min(FIT_W / w, FIT_H / h, 1e9)
    k = max(k, W / earth.WORLD)
    return [round((x0 + x1) / 2, 2), round((y0 + y1) / 2, 2), round(k, 6)]


def _bounds(pts: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def camera(points: list[tuple[float, float]], route: bool = False, home: list[tuple[float, float]] = ()) -> dict:
    """Where the camera starts (a) and lands (b). One place: a flight in from its wider region to its whole country
    (home: the country's corners). Several: from the first place out to all of them. A route: all of it, under a slow
    push while the line is drawn."""
    b = _fit(*_bounds(list(points) + list(home)))
    if route:
        a = [b[0], b[1], b[2] / PUSH]
    elif len(points) == 1:
        a = [b[0], b[1], b[2] / WIDE]
    else:
        a = _fit(*_bounds(points[:1]))
    return {"a": a, "b": b}


def reach(cam: dict) -> list[float]:
    """The box of map units the screen shows at any moment of the move, with a margin."""
    boxes = [(c[0] - W / 2 / c[2] * MARGIN, c[1] - H / 2 / c[2] * MARGIN, c[0] + W / 2 / c[2] * MARGIN, c[1] + H / 2 / c[2] * MARGIN) for c in (cam["a"], cam["b"])]
    return [min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)]


def on_screen(c: list[float], x: float, y: float) -> tuple[float, float]:
    return (x - c[0]) * c[2] + W / 2, (y - c[1]) * c[2] + H / 2


def _names(found: list[dict], lit: dict, cities: list[dict], end: list[float]) -> list[dict]:
    """The countries worth naming on the landing view: big enough on screen, clear of the city labels, most known first."""
    out = []
    for f in sorted(found, key=lambda f: f["rank"]):
        if None in f["label"] or not f["sovereign"] or f["code"] in lit:  # the lit country is told by its colour and its city; its name sat half over the sea
            continue
        x, y = earth.project(*f["label"])
        sx, sy = on_screen(end, float(x), float(y))
        if not (140 < sx < W - 140 and 110 < sy < H - 150):
            continue
        if any(abs(sx - on_screen(end, c["x"], c["y"])[0]) < 260 and abs(sy - on_screen(end, c["x"], c["y"])[1]) < 90 for c in cities):
            continue
        out.append({"text": f["name"], "x": round(float(x), 1), "y": round(float(y), 1), "lit": f["code"] in lit})
        if len(out) == NAMES:
            break
    return out


def still(m: dict, path) -> None:
    """The landing view as a picture, for the thumbnail and for looking at; drawn twice the size and shrunk, so edges are smooth."""
    from PIL import ImageDraw
    import re
    c, f = m["cam"]["b"], 2
    im = Image.new("RGB", (W * f, H * f), SEA)
    d = ImageDraw.Draw(im)
    for sh in m["shapes"]:
        fill = {1: LIT, 2: LIT2}.get(sh["lit"], LAND)
        for ring in re.findall(r"M([^Z]+)Z", sh["d"]):
            pts = [on_screen(c, float(a), float(b)) for a, b in (q.split() for q in ring.split("L"))]
            d.polygon([(x * f, y * f) for x, y in pts], fill=fill, outline=BORDER)
    for city in m["cities"]:
        x, y = on_screen(c, city["x"], city["y"])
        d.ellipse([(x - 13) * f, (y - 13) * f, (x + 13) * f, (y + 13) * f], fill="#ffffff")
        d.ellipse([(x - 9) * f, (y - 9) * f, (x + 9) * f, (y + 9) * f], fill="#c8372d")
    im.resize((W, H), Image.LANCZOS).save(path, quality=92)


FOOTAGE_JUDGE = """A documentary about {place} needs a video shot of: {wanted}
Does this frame show that, in a place that could be {place}? Answer false unless the thing named is clearly recognisable
in the frame (a swarm of insects shows the insects, a forest shows its trees): a stand-in (another animal, specks or
particles, a different landscape) is false. Answer false if it shows another country's or city's
landmarks or skyline, if it is a generic object or office scene that says nothing about the subject, if it shows protests,
fighting, injured people or identifiable people in distress, or if it has big text or logos on it.
Return JSON: {{"shows": true}} or {{"shows": false}}"""
PORTRAIT_JUDGE = """A documentary needs a photograph of the person {wanted}. Is this a clear photograph of one person who
could be them (not a crowd, a building, a document or someone else's portrait)?
Return JSON: {{"shows": true}} or {{"shows": false}}"""


def _map(shot: dict, i: int, folder) -> bool:
    """A drawn map: the countries, the place's own country lit, a camera that flies to the places named."""
    found = [(n, geo.locate(n)) for n in shot["places"]]
    places = [{"name": n, **f} for n, f in found if f]
    if not places:
        return False
    line = None
    route = shot.get("route") or []
    if len(route) == 2:
        a, b = geo.locate(route[0]), geo.locate(route[1])
        if a and b:
            line = geo.sea_route(a, b)
    cities, pts = [], []
    for p in places:
        x, y = earth.project(p["lon"], p["lat"])
        pts.append((round(float(x), 1), round(float(y), 1)))
        w, so, e, n = p.get("box") or (0, 0, 0, 0)
        if e - w > REGION or n - so > REGION:
            continue  # a whole country is lit, not marked like a city: a lab pilot dotted "United Kingdom" in the Irish Sea
        if any(abs(c["x"] - float(x)) < 1 and abs(c["y"] - float(y)) < 1 for c in cities):
            continue  # "London, UK" and "London" are one place
        cities.append({"name": p["name"].split(",")[0].strip(), "x": round(float(x), 1), "y": round(float(y), 1)})
    if line:
        xs, ys = earth.project(np.array([q[0] for q in line]), np.array([q[1] for q in line]))
        pts += list(zip(xs.tolist(), ys.tolist()))
    lit, home = {}, []
    for p in places:
        c = earth.country_at(p["lon"], p["lat"])
        if c and c["code"] not in lit:
            lit[c["code"]] = 1 if not lit else 2
            w, so, e, n = c["box"]
            if not home and e - w <= HOME[0] and n - so <= HOME[1]:
                hx, hy = earth.project(np.array([w, e]), np.array([so, n]))
                home = list(zip(hx.tolist(), hy.tolist()))
    if len(places) == 1 and not line and not home:
        hx, hy = earth.project(np.array([places[0]["lon"] - AROUND, places[0]["lon"] + AROUND]), np.array([places[0]["lat"] - AROUND / 2, places[0]["lat"] + AROUND / 2]))
        home = list(zip(hx.tolist(), hy.tolist()))
    cam = camera(pts, route=bool(line), home=home if len(places) == 1 and not line else ())
    found = earth.shapes(reach(cam), tol=0.8 / max(cam["a"][2], cam["b"][2]))
    m = {"cam": cam, "cities": cities, "shapes": [{"d": f["d"], "lit": lit.get(f["code"], 0)} for f in found],
         "names": _names(found, lit, cities, cam["b"])}
    if line:
        m["route"] = [[round(float(x), 1), round(float(y), 1)] for x, y in zip(xs, ys)]
    name = f"map_{i:03d}.jpg"
    still(m, folder / name)
    shot.update({"map": m, "still": f"assets/{name}", "credit": "Map: Natural Earth",
                 "pins": [{"name": c["name"], "x": round(on_screen(cam["b"], c["x"], c["y"])[0]), "y": round(on_screen(cam["b"], c["x"], c["y"])[1])} for c in cities]})
    return True


def _shows(path, wanted: str, prompt: str = None) -> bool:
    """A name match brought back a tram for "Yellow Fleet", so a model looks at every picture before the film uses it."""
    res = llm.complete((prompt or JUDGE).format(wanted=wanted), json_schema={}, image_paths=[path], temperature=0.0, models=JUDGE_MODELS)
    return isinstance(res, dict) and res.get("shows") is True


PLACED = """A documentary shows this photograph while the narrator says: "{said}"
Its caption: "{caption}"
Does the photograph show what those words are about? It must be the same thing, not another animal, building, ship,
person or event standing in for it, and of the same time: an old photograph is wrong for words about today, a modern
one for words about the past. A photograph of the place or thing the words name, from their time, fits.
Return JSON {{"fits": true|false, "why": "a few words"}}."""
SAID = 300  # characters of the words said over a photograph that the judge reads


def _shows_words(path, said: str, caption: str) -> bool:
    """The canal's sample showed an old steamship for a modern gas tanker and a 1903 cartoon for workers' deaths
    (16 Nov 2026): the planner chose by caption, so a model looks at each placed photograph with its own words."""
    res = llm.complete(PLACED.format(said=said[:SAID].replace('"', "'"), caption=caption.replace('"', "'")), json_schema={},
                       image_paths=[path], temperature=0.0, models=JUDGE_MODELS)
    return not (isinstance(res, dict) and res.get("fits") is False)  # no answer is no evidence against the editors' choice


def _said(words: list[dict], start: float, end: float) -> str:
    return " ".join(w["word"] for w in words if start <= w.get("start", -1) < end)


def _photo(shot: dict, i: int, folder) -> bool:
    name = f"photo_{i:03d}.jpg"
    for hit in commons.find_all(shot["search"])[:MAX_LOOKS]:
        if commons.download(hit["title"], folder / name) and _shows(folder / name, f'{shot["search"]}. {shot.get("caption", "")}'):
            shot.update({"image": f"assets/{name}", "credit": hit["credit"]})
            return True
    (folder / name).unlink(missing_ok=True)
    return False


def _archive(shot: dict, i: int, folder, portrait: bool = False, seen: set = None) -> bool:
    """A real photograph of this person, building or place, freely licensed, that a model has looked at; one the film
    has not shown yet when there is one (the second pilot held one photo of John Major for 11 s)."""
    name = f"{'portrait' if portrait else 'archive'}_{i:03d}.jpg"
    wanted = shot.get("entity") or shot.get("search", "")
    seen = seen if seen is not None else set()
    if _archive_pick(shot, i, folder, portrait, name, wanted, set(seen)):  # never a photo twice: the fourth pilot showed one square three times
        seen.add(shot["source_title"])
        return True
    (folder / name).unlink(missing_ok=True)
    return False


def _shown_already(path, folder) -> bool:
    """A copy of a photograph the film already has (its own, or one fetched for another scene), in colour or grey."""
    from studio.production import pictures
    mine = pictures._print(path)
    if mine is None:
        return False
    for other in [*folder.glob("picture_*.jpg"), *folder.glob("archive_*.jpg"), *folder.glob("portrait_*.jpg")]:
        if other.name != path.name:
            theirs = pictures._print(other)
            if theirs is not None and bin(mine ^ theirs).count("1") <= pictures.TWIN:
                return True
    return False


def _archive_pick(shot: dict, i: int, folder, portrait: bool, name: str, wanted: str, tried: set) -> bool:
    for search in dict.fromkeys(x for x in (shot.get("search"), wanted) if x):  # "Bank of England building" found only share-alike photos; "Bank of England" found free ones
        for hit in [h for h in commons.find_all(search, portrait=portrait) if h["title"] not in tried][:MAX_LOOKS]:
            tried.add(hit["title"])
            if commons.download(hit["title"], folder / name) and not _shown_already(folder / name, folder) and                     _shows(folder / name, wanted, PORTRAIT_JUDGE if portrait else None):
                shot.update({"image": f"assets/{name}", "credit": hit["credit"], "name": shot.get("entity", ""), "source_title": hit["title"]})
                return True
    return False


def _portrait(shot: dict, i: int, folder, faces: dict) -> bool:
    """A person is a picture editors chose for them (their article's free lead image, else their Wikidata image), freely
    licensed, or nobody's picture at all (visuals v3, 10 Nov 2026):
    eight pilots of Commons search hits brought strangers, branches and event days. The same person again reuses the
    file already fetched."""
    who = shot.get("entity", "")
    if who not in faces:
        found, name = {}, f"portrait_{i:03d}.jpg"
        for title in wikipedia.lead_images(who) if who else []:
            info = commons.file_info(title)
            free = commons.choose([info], portrait=True) if info else []
            if free and commons.download(title, folder / name):
                found = {"image": f"assets/{name}", "credit": free[0]["credit"], "name": who, "source_title": title}
                break
        faces[who] = found
    shot.update(faces[who])
    return bool(faces[who])


def instead(shot: dict, home: str = "") -> dict:
    """What a shot with no picture of its subject becomes: a map of its place, or its name set large. Never someone
    else's stock. A person never becomes a map: Soros became New York in the first pilot, a place the story never visits."""
    keep = {k: shot[k] for k in ("start", "end", "overlays", "words", "dissolve") if k in shot}
    if shot.get("place") and shot.get("kind") != "portrait":  # beside the story's own place, so a far city shows how far
        return {**keep, "kind": "map", "places": list(dict.fromkeys(x for x in (home, shot["place"]) if x))}
    return {**keep, "kind": "paper", "card": shot.get("entity") or shot.get("search", "")}


def _fetch_image(url: str, path) -> bool:
    try:
        r = requests.get(url, headers=pixabay.HEADERS, timeout=45)
        if r.status_code != 200:
            return False
        Image.open(io.BytesIO(r.content)).convert("RGB").save(path, quality=85)
        return True
    except (requests.RequestException, OSError):
        return False


def _fetch_clip(clip: dict, folder, seconds: float) -> int:
    """The clip as still frames, because a browser can't be trusted to land on an exact video frame. Returns how many."""
    import imageio_ffmpeg  # only the machines that render have it

    source = folder.parent / "clip.mp4"
    with requests.get(clip["url"], headers=pixabay.HEADERS, timeout=180, stream=True) as r:
        r.raise_for_status()
        with open(source, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
    folder.mkdir(exist_ok=True)
    limit = min(clip["seconds"], seconds + 1)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-t", str(limit), "-i", str(source), "-an",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30", "-q:v", "4", str(folder / "%05d.jpg")], check=True)
    source.unlink()
    return len(list(folder.glob("*.jpg")))


def _clips(search: str) -> list[dict]:
    try:
        return pixabay.search(search, per_page=CLIPS_PER_SEARCH)
    except pixabay.PixabayError:
        return []


def _footage(shot: dict, i: int, folder, used: set, others: list[str] = ()) -> bool:
    """This shot's own search only. Borrowing the film's other searches put a coffee mug on screen for a minute in a
    story about the pound (9 Nov 2026); a shot with nothing on its subject becomes a map or a named card instead."""
    look = folder / f"look_{i:03d}.jpg"
    if _try_clips(shot, i, folder, used, look, shot["search"]):
        return True
    look.unlink(missing_ok=True)
    return False


def _try_clips(shot: dict, i: int, folder, used: set, look, search: str) -> bool:
    need = shot["end"] - shot["start"]  # a shorter clip would freeze on its last frame
    for clip in [c for c in _clips(search) if c["width"] > c.get("height", 0) and c["id"] not in used and c.get("seconds", 0) >= need][:MAX_LOOKS]:
        if not _fetch_image(clip["thumb"], look) or not _shows(look, search, FOOTAGE_JUDGE.replace("{place}", shot.get("place") or "the story's country")):
            continue
        where = folder / f"clip_{i:03d}"
        try:
            count = _fetch_clip(clip, where, shot["end"] - shot["start"])
        except (requests.RequestException, subprocess.CalledProcessError, OSError):
            continue
        used.add(clip["id"])
        shot.update({"clip": f"assets/clip_{i:03d}", "clip_frames": count, "clip_id": clip["id"], "clip_author": clip["author"]})
        look.unlink(missing_ok=True)
        return True
    return False


CLEAN = "No text, no letters, no words, no numbers, no logos."
DRAW_TRIES = 2


def _style(store) -> str:
    return getattr(getattr(store, "channel", None), "drawing", "") or ""


def _ask(shot: dict, style: str) -> dict | None:
    """What a drawing shot asks the model for. Named by what was asked, so a film that waited never draws one twice."""
    if not style or not shot.get("shows"):
        return None
    where = f" Set in {shot['place']}." if shot.get("place") else ""
    prompt = f"{shot['shows']}.{where} {style}. {CLEAN}"
    key = hashlib.sha1(prompt.encode()).hexdigest()
    return {"name": f"drawing_{key[:12]}", "prompt": prompt, "width": drawing.WIDTH, "height": drawing.HEIGHT,
            "seed": int(key[:8], 16) % 1_000_000}


def _drawing(shot: dict, folder, style: str) -> bool:
    """Draws what the shot shows in the channel's style. Out of Cloudflare's allowance: Kaggle draws it while the film
    waits (providers.kaggle); a drawing the model will not make, twice, gives its time to its neighbours."""
    ask = _ask(shot, style)
    if not ask:
        return False
    name = f"{ask['name']}.png"
    if not (folder / name).exists():
        for _ in range(DRAW_TRIES):
            try:
                drawing.draw(ask["prompt"], folder / name, seed=ask["seed"])
                break
            except QuotaExhausted:
                kaggle.make(folder, [ask])
                break
            except LLMError:
                continue
        else:
            return False
    shot["image"] = f"assets/{name}"
    return True


def _draw_ahead(shots: list[dict], folder, style: str) -> None:
    """Every drawing the plan asks for, before any is placed: once Cloudflare's allowance is spent, all the rest go to
    Kaggle in one run, not one run a picture."""
    rest = []
    for shot in shots:
        ask = None if shot.get("gone") or shot.get("kind") != "drawing" else _ask(shot, style)
        if not ask or (folder / f"{ask['name']}.png").exists():
            continue
        if rest:
            rest.append(ask)
            continue
        try:
            drawing.draw(ask["prompt"], folder / f"{ask['name']}.png", seed=ask["seed"])
            shot["image"] = f"assets/{ask['name']}.png"
        except QuotaExhausted:
            rest.append(ask)
        except LLMError:
            continue  # tried again in its place, then given up
    if rest:
        kaggle.make(folder, rest)


LONG_PHOTO = 6.0  # seconds: a photo held longer gets a second photo of its subject for its second half


def _second_photos(shots: list[dict], folder, seen: set) -> list[dict]:
    """A photo that ended up long (a neighbour that found nothing gave it its time: the Bank of England held 11.5 s in the
    eighth pilot) is cut in two, and the second half shows another photo of the same subject when one exists."""
    out = []
    for s in shots:
        if s.get("kind") == "archive" and s["end"] - s["start"] > LONG_PHOTO:
            cut = round((s["start"] + s["end"]) / 2, 3)
            second = {k: v for k, v in s.items() if k not in ("image", "credit", "source_title")}
            second.update(start=cut, dissolve=False, pan=-s.get("pan", 1), overlays=[o for o in s.get("overlays") or [] if o.get("at", 0) >= cut])
            if _archive(second, len(out) + 900, folder, seen=seen):
                out += [{**s, "end": cut, "overlays": [o for o in s.get("overlays") or [] if o.get("at", 0) < cut]}, second]
                continue
        out.append(s)
    return out


SAME_VIEW = 0.6  # share of the smaller of two map views inside the other at which they show the same land
ZOOMS = 3.0  # and the most their zooms may differ: a close view of one place inside a continent is its own picture


def _box(cam_b) -> tuple:
    x, y, z = cam_b
    return x - W / 2 / z, y - H / 2 / z, x + W / 2 / z, y + H / 2 / z


def same_view(a, b) -> bool:
    """Two map cameras that end on the same land: the monarchs' plan drew North America nine times under different
    place names (16 Nov 2026)."""
    if max(a[2], b[2]) / max(min(a[2], b[2]), 1e-9) >= ZOOMS:
        return False
    p, q = _box(a), _box(b)
    w, h = min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1])
    small = min((p[2] - p[0]) * (p[3] - p[1]), (q[2] - q[0]) * (q[3] - q[1]))
    return w > 0 and h > 0 and w * h / small >= SAME_VIEW


PANORAMA = 2.2  # width over height past which a photograph mounted small becomes a thin strip


def _wide(path) -> bool:
    from PIL import Image
    try:
        with Image.open(path) as im:
            return im.width / max(im.height, 1) > PANORAMA
    except OSError:
        return False


def _map_key(s: dict) -> tuple:
    return tuple(sorted(str(p).split(",")[0].strip().lower() for p in s.get("places") or []))


def same(a: dict, b: dict) -> bool:
    """Two shots that would look like one picture flown or shown twice: the same map, or the same name card."""
    if a.get("kind") != b.get("kind") or a.get("kind") not in ("map", "paper"):
        return False
    return a.get("places") == b.get("places") and a.get("card") == b.get("card") and not b.get("dissolve")


def join_same(shots: list[dict]) -> list[dict]:
    """The second pilot flew into London twice in a row and showed one name card twice: such neighbours become one shot."""
    out = []
    for s in shots:
        if out and same(out[-1], s):
            out[-1]["end"] = s["end"]
            out[-1]["overlays"] = (out[-1].get("overlays") or []) + (s.get("overlays") or [])
        else:
            out.append(s)
    return out


HOLDERS = ("picture", "footage", "archive", "portrait", "photo", "map")  # shots that move under the camera and can carry more time


def close_gaps(shots: list[dict]) -> list[dict]:
    """A shot that found no picture gives its time to the neighbour that can hold it: a photograph, a clip or a map,
    which move under the camera, before a title, a counter or a document, which only sit there (a title card stood
    20 s in the monarchs' plan, 16 Nov 2026); between two alike, it is shared. Search words never reach the screen."""
    kept, lost = [], []
    for s in shots:
        if s.get("gone"):
            if lost and lost[-1][0] == len(kept):  # lost shots side by side are one gap
                lost[-1] = (len(kept), lost[-1][1], s["end"])
            else:
                lost.append((len(kept), s["start"], s["end"]))
        else:
            kept.append(s)
    for at, a, b in reversed(lost):  # at: the index of the kept shot after the gap
        before = kept[at - 1] if at > 0 else None
        after = kept[at] if at < len(kept) else None
        if before is None and after is None:
            continue
        if before is None or (after is not None and after["kind"] in HOLDERS and before["kind"] not in HOLDERS):
            cut = a
        elif after is None or (before["kind"] in HOLDERS and after["kind"] not in HOLDERS):
            cut = b
        else:
            cut = round((a + b) / 2, 3)
        if before is not None:
            before["end"] = cut
        if after is not None:
            after["start"] = cut
    return kept


RETURNING = ("picture", "archive")  # a person's portrait is shown whenever they are named


def _away(shots: list[dict]) -> list[dict]:
    """A photograph comes back only after AWAY seconds off screen (the canal's plan showed one again 24 s after it left,
    16 Nov 2026: the planner counts from start to start); its second look, straight after it, is the same showing."""
    from studio.production import scenes
    left = {}
    for s in shots:
        img = s.get("image") if s.get("kind") in RETURNING and not s.get("gone") else None
        if not img:
            continue
        if img in left and s["start"] - left[img] > 0.05 and s["start"] - left[img] < scenes.AWAY:
            s["gone"] = True  # its time goes to the neighbours, then to the film's other pictures
        else:
            left[img] = s["end"]
    return shots


FILL_TRIES = 4  # offers judged for one part of a long hold before the scene on screen carries on
STOCK = 0.12  # share of a film that video may fill: the owner turned down a film of stock footage (9 Nov 2026)


def _filler(wd, words: list[dict], folder, used: set, others: list[str], store=None):
    """What fills the time a lost shot left, from what the film has (scenes.filler), each offer checked as the planner's
    own are: a photograph judged on the words said then, footage fetched and judged on its search. None without the
    film's script: nothing to choose by."""
    from studio.production import scenes  # scenes plans with this module's helpers
    script, pack = jsonio.read(wd / "script.json", None), jsonio.read(wd / "evidence.json", None)
    seconds = (jsonio.read(wd / "audio" / "words.json", {}) or {}).get("seconds")
    if not script or pack is None or not words or not seconds:
        return None
    steer = jsonio.read(wd / "direction.json", {}) or {}
    fill = scenes.filler(script, pack, words, seconds, jsonio.read(wd / "pictures.json", []) or [], steer.get("motifs") or [])
    made = [0]
    style = _style(store)

    def judged(a: float, b: float, around: list[dict]) -> dict | None:
        refused = []
        for _ in range(FILL_TRIES):
            got = fill(a, b, around + refused)
            if not got:
                return None
            said = _said(words, a, b)
            if got["kind"] == "picture" and said and not _shows_words(wd / got["image"], said, got.get("caption", "")):
                refused.append({**got, "start": a, "end": b})  # on screen now, as far as the filler knows: not offered again
                continue
            if got["kind"] == "drawing":
                shot = {**got, "start": a, "end": b}
                if not _drawing(shot, folder, style):
                    refused.append(shot)
                    continue
                return shot
            if got["kind"] == "footage":
                if sum(x["end"] - x["start"] for x in around if x.get("kind") == "footage" and not x.get("gone")) + b - a > STOCK * seconds:
                    return None  # stock stays rare: the scene on screen carries on
                made[0] += 1
                shot = {**got, "start": a, "end": b}
                if not _footage(shot, 900 + made[0], folder, used, others):
                    refused.append(shot)
                    continue
                return shot
            return got
        return None
    return judged


def run(store, p) -> dict:
    wd = store.workdir(p)
    plan = jsonio.read(wd / "shots.json", None)
    if not plan:
        raise CheckFailed("the shot plan is missing")
    folder = wd / "assets"
    folder.mkdir(exist_ok=True)
    done = {"maps": 0, "photos": 0, "drawings": 0, "footage": 0, "replaced": 0}
    style = _style(store)
    used = {s["clip_id"] for s in plan["shots"] if s.get("clip_id")}
    seen = {s["source_title"] for s in plan["shots"] if s.get("source_title")}
    maps_shown = {}
    views = []  # each map's last camera and the routes drawn on that land: the same land is shown again only for a new route
    faces = {s["entity"]: {k: s[k] for k in ("image", "credit", "name", "source_title") if k in s} for s in plan["shots"] if s.get("kind") == "portrait" and s.get("image")}
    others = list(dict.fromkeys(s["search"] for s in plan["shots"] if s["kind"] == "footage"))
    words = (jsonio.read(wd / "audio" / "words.json", {}) or {}).get("words") or []
    try:
        _draw_ahead([s for s in plan["shots"] if not (s.get("image") and (wd / s["image"]).exists())], folder, style)
    finally:
        jsonio.write(wd / "shots.json", plan)  # the drawings made so far are kept while the film waits
    for i, shot in enumerate(plan["shots"]):
        if shot.get("gone"):
            continue
        kind = shot["kind"]
        if kind == "map":
            ok = bool(shot.get("map")) or _map(shot, i, folder)
            cam = ((shot.get("map") or {}).get("cam") or {}).get("b")
            route = tuple(shot.get("route") or ())
            seen_here = [v for v in views if cam and same_view(v[0], cam)]
            if ok and seen_here and (not route or any(route in v[1] for v in seen_here)):
                shot["gone"] = True  # the same land again with nothing new drawn on it: the scene before carries on
                done["replaced"] += 1
                jsonio.write(wd / "shots.json", plan)
                continue
            if ok and cam:
                views.append((cam, {route} if route else set()))
            key = _map_key(shot)
            maps_shown[key] = maps_shown.get(key, 0) + 1
            done["maps"] += ok
        elif kind == "photo":
            ok = bool(shot.get("image")) or _photo(shot, i, folder)
            done["photos"] += ok
        elif kind == "drawing":
            ok = (bool(shot.get("image")) and (wd / shot["image"]).exists()) or _drawing(shot, folder, style)
            done["drawings"] += ok
        elif kind == "footage":
            ok = bool(shot.get("clip")) or _footage(shot, i, folder, used, others)
            done["footage"] += ok
        elif kind == "portrait":
            ok = bool(shot.get("image")) or _portrait(shot, i, folder, faces)
            done["photos"] += ok
        elif kind == "archive":
            ok = bool(shot.get("image")) or _archive(shot, i, folder, seen=seen)
            done["photos"] += ok
        elif kind == "picture":  # the film's own photograph (production.pictures), already fetched; never searched for
            ok = bool(shot.get("image"))
            if ok and _wide(wd / shot["image"]) and shot.get("frame") in ("inset", "split", "duo"):
                shot.update(frame="full", move="right" if shot.get("move") != "right" else "left")  # a panorama is travelled along
            said = _said(words, shot["start"], shot["end"])
            if ok and said and "fits" not in shot:
                shot["fits"] = _shows_words(wd / shot["image"], said, shot.get("caption", ""))
            ok = ok and shot.get("fits", True)
            done["photos"] += ok
        else:
            ok = True
        if not ok and kind == "footage" and _archive(shot, i, folder, seen=seen):
            shot["kind"], ok = "archive", True  # no fitting video: a photograph of the same subject
            done["photos"] += 1
        if not ok and kind in ("portrait", "picture", "drawing", "footage"):
            shot["gone"] = True  # no placeholder: a person icon over a name, or the story's map for a lost photograph, says
            done["replaced"] += 1  # nothing; the scene before carries on (visuals v5, the dollar's dry plan, 15 Nov 2026)
            jsonio.write(wd / "shots.json", plan)
            continue
        if not ok and kind in ("archive", "footage"):
            plan["shots"][i] = shot = instead(shot, plan.get("place", ""))
            key = _map_key(shot)
            if shot["kind"] == "map" and maps_shown.get(key, 0) >= 1:
                shot["gone"] = True  # a map is shown once: the dollar's dry plan drew the United States 18 times (15 Nov 2026)
                done["replaced"] += 1
                jsonio.write(wd / "shots.json", plan)
                continue
            ok = shot["kind"] == "paper" or _map(shot, i, folder)
            if ok and shot["kind"] == "map":
                shot["again"] = maps_shown.get(key, 0) >= 1
                maps_shown[key] = maps_shown.get(key, 0) + 1
            if not ok:
                plan["shots"][i] = shot = instead({k: v for k, v in shot.items() if k != "place"})
                ok = True
            done["replaced"] += 1
        if not ok:
            shot["gone"] = True
            done["replaced"] += 1
        jsonio.write(wd / "shots.json", plan)  # a crash resumes here, downloading nothing twice
    shots = close_gaps(plan["shots"])
    for _ in range(3):  # time a lost shot gives can move a return earlier: until none comes back too soon
        if not any(s.get("gone") for s in _away(shots)):
            break
        shots = close_gaps(shots)
    plan["shots"] = _second_photos(join_same(shots), folder, seen)
    fill = _filler(wd, words, folder, used, others, store)  # the time a lost neighbour left: the film's other pictures, else a second look
    plan["shots"] = [variety.inside(s) for s in variety._split(plan["shots"], fill)]
    if not plan["shots"]:
        raise CheckFailed("no shot found a picture")
    jsonio.write(wd / "shots.json", plan)
    return done
