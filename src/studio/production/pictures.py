"""The photographs a film may show besides its people (step 3 of the quality plan, 10 Nov 2026): the ones Wikipedia's
editors put in the event's own article, and for each thing or place the story names that the event's article links
to, its lead photographs and the first photographs of its own article, with their captions. Never a search: eight pilots of Commons search hits brought strangers, trams and the wrong
buildings, and the portraits stopped going wrong only when they became the editors' choice. A model only says whether
a picture is a photograph of a scene (a chart, map or logo is not; the film draws its own) and not one person's face
(that is a portrait, shown when they are named), and that it fits its caption."""
from pathlib import Path

from studio.core import jsonio
from studio.providers import commons, llm, wikipedia

MOST = 24  # nine in a 16-minute film left it a slideshow of drawn cards (the owner, 15 Nov 2026); each is still shown once
THINGS = 14
LEADS, FROM_ARTICLE = 2, 4  # of each thing: its lead photo and Wikidata's, then the first photos of its own article
SEARCHED = 10  # results looked at for each of the director's motifs, after the editors' own choices. Three left the monarchs'
# film eleven photographs for seventeen minutes, while ten of thirteen motif results were kept and one of sixty-two
# linked, lead and article pictures (16 Nov 2026)
LOOKS = 72  # pictures judged at most for one film
TWIN = 6  # bits of 64 two photographs' prints may differ by and still be one photograph
OBJECTS = 16  # flat scans of the story's own things (a note, a coin) kept at most; the rest are scenes. Eight left the
# dollar's dry plan twelve photographs for sixteen minutes and turned away 23 of its own notes and coins (15 Nov 2026)
MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")

PICK = """A documentary about "{event}" can show the lead photograph of Wikipedia articles. From the articles listed
below (the event's own article links to them), pick up to {most} that are things, places, buildings, institutions,
objects or crowds the narration names or clearly means and that a photograph can show: a bank's building, a
currency's notes, a city, a stock exchange. Never a person, and never an idea a photograph cannot show (inflation,
a policy, a treaty, a year).
Return JSON: {{"titles": ["exact article title from the list"]}}

Narration:
{narration}

Articles:
{links}"""

JUDGE = """Look at this picture. Return JSON {{"photo": true|false, "object": true|false, "one_person": true|false, "shows": true|false, "belongs": true|false}}.
photo: a real photograph, painting or engraving of a scene, place, crowd, building or object in its surroundings; false
for a chart, graph, map, diagram, logo, flag, coat of arms, seal, screenshot, page of text, or a flat scan of one object.
object: a flat scan or studio photograph of one real object on plain ground: a banknote, a coin, a medal, a ticket, a
product; false for a chart, map, logo, flag, seal or page of text.
one_person: the picture is mainly one person's face or upper body.
shows: the picture could be what this caption describes: "{caption}".
belongs: it fits a documentary about "{event}": the places and things of that story, as they were then or are now; false
for a picture from an age long before the story (an old engraving in a story of modern times) or of a place it never
visits."""


def _things(event: str, narration: str) -> list[str]:
    linked = wikipedia.links(event)
    if not linked or not narration:
        return []
    res = llm.complete(PICK.format(event=event, most=THINGS, narration=narration[:6000], links="\n".join(linked[:1500])),
                       json_schema={}, temperature=0.0, models=MODELS)
    allowed = set(linked)
    titles = res.get("titles") if isinstance(res, dict) else None
    return [t for t in dict.fromkeys(titles or []) if isinstance(t, str) and t in allowed][:THINGS]


def _fits(path: Path, caption: str, event: str) -> tuple[str, dict]:
    """"photo", "object" (shown in a mount, never cropped full frame), or "" when the film may not show it; and the
    model's own answer, kept as the reason."""
    res = llm.complete(JUDGE.format(caption=caption.replace('"', "'"), event=event.replace('"', "'")), json_schema={}, image_paths=[path],
                       temperature=0.0, models=MODELS)
    if not isinstance(res, dict):
        return "", {"unreadable": str(res)[:80]}
    if not (res.get("one_person") is False and res.get("shows") is True and res.get("belongs") is True):
        return "", res
    return ("photo" if res.get("photo") is True else "object" if res.get("object") is True else ""), res


def _searched(motifs) -> list[tuple[str, str, list[dict] | None]]:
    """The director's motifs, each a Commons search: (file, the motif as its caption, its licence already read)."""
    return [(hit["title"], m, [hit]) for m in motifs for hit in commons.find_all(m)[:SEARCHED]]


def gather(event: str, narration: str, folder: Path, motifs=(), log: list | None = None) -> list[dict]:
    """Up to MOST photographs, the event's own first, then the things its article links to, then the director's motifs
    searched on Commons (visuals v4, 15 Nov 2026). A search once brought strangers and trams; every picture, wherever it
    came from, is now looked at by a model that must see the caption in it and the story around it, or it is not shown.
    log: every candidate looked at, with where it came from and why it was kept or refused."""
    folder.mkdir(parents=True, exist_ok=True)
    log = [] if log is None else log
    wanted = [(x["file"], x["caption"], None, "article") for x in wikipedia.article_images(event)]
    things = _things(event, narration)
    wanted += [(f, title, None, "lead") for title in things for f in wikipedia.lead_images(title)[:LEADS]]  # what each thing looks like first
    wanted += [(None, m, None, "motif") for m in motifs]  # the director's own choices before the linked articles' other pictures
    wanted += [(x["file"], x["caption"], None, "linked") for title in things for x in wikipedia.article_images(title)[:FROM_ARTICLE]]
    out, looked, seen = [], 0, set()
    for file, caption, free, origin in wanted:
        if len(out) >= MOST or looked >= LOOKS:
            break
        if file is None:  # searched only when they are reached: the editors' choices may already be enough
            hits = _searched([caption])
            if not hits:
                log.append({"file": None, "caption": caption, "from": origin, "kept": "", "why": "no free result on Commons"})
            for hit in hits:
                if len(out) >= MOST or looked >= LOOKS:
                    break
                looked += _take(hit, out, seen, folder, event, log, origin)
            continue
        looked += _take((file, caption, free), out, seen, folder, event, log, origin)
    return out


def _print(path: Path) -> int | None:
    """A 64-bit difference hash of the picture in grey: the same photograph in colour, in grey or resized prints alike."""
    from PIL import Image
    try:
        with Image.open(path) as im:
            g = im.convert("L").resize((9, 8))
    except OSError:
        return None
    px = list(g.getdata())
    return sum(1 << k for k, (a, b) in enumerate((px[r * 9 + c], px[r * 9 + c + 1]) for r in range(8) for c in range(8)) if a > b)


def _twin(path: Path, out: list[dict], folder: Path) -> str:
    """The id of a kept photograph this one is a copy of (TWIN bits or fewer apart), or ""."""
    mine = _print(path)
    if mine is None:
        return ""
    for p in out:
        theirs = _print(folder / Path(p["image"]).name)
        if theirs is not None and bin(mine ^ theirs).count("1") <= TWIN:
            return p["id"]
    return ""


def _take(item, out: list[dict], seen: set, folder: Path, event: str, log: list, origin: str = "") -> int:
    """Looks at one candidate and keeps it if it is free, big enough and shows its caption; 1 if a model looked."""
    file, caption, free = item
    if file in seen:
        return 0
    seen.add(file)
    entry = {"file": file, "caption": caption, "from": origin, "kept": ""}
    log.append(entry)
    if free is None:
        found = commons.file_info(file)
        free = commons.choose([found]) if found else []
    if not free:
        entry["why"] = "not free or too small"
        return 0
    name = f"picture_{len(out) + 1:02d}.jpg"
    if not commons.download(file, folder / name):
        entry["why"] = "download failed"
        return 0
    twin = _twin(folder / name, out, folder)
    if twin:
        entry["why"] = f"the same photograph as {twin}"
        (folder / name).unlink(missing_ok=True)
        return 0
    what, entry["verdict"] = _fits(folder / name, caption, event)
    if what == "object" and sum(1 for x in out if x.get("object")) >= OBJECTS:
        what, entry["why"] = "", f"more than {OBJECTS} objects"
    if what:
        entry["kept"] = what
        out.append({"id": f"P{len(out) + 1}", "caption": caption, "image": f"assets/{name}", "credit": free[0]["credit"], "source_title": file,
                    **({"object": True} if what == "object" else {})})
    else:
        entry.setdefault("why", "the judge refused it")
        (folder / name).unlink(missing_ok=True)
    return 1


def run(store, p, motifs=()) -> list[dict]:
    """The film's photographs, gathered once and kept beside its plan; none for a film with no Wikipedia article. What
    was looked at and why each was kept or refused is kept beside them (pictures_judged.json)."""
    wd = store.workdir(p)
    kept = jsonio.read(wd / "pictures.json", None)
    if isinstance(kept, list):
        once = []
        for x in kept:  # a film kept before the twin check: its copies go now
            if not _twin(wd / x["image"], once, wd / "assets"):
                once.append(x)
        return once
    event = str((p.topic or {}).get("wikipedia") or "")
    if not event:
        return []
    script = jsonio.read(wd / "script.json", {}) or {}
    narration = " ".join(s.get("text", "") for c in script.get("chapters") or [] for s in c.get("sentences") or [])
    log: list[dict] = []
    found = gather(event, narration, wd / "assets", motifs=list(motifs), log=log)
    jsonio.write(wd / "pictures_judged.json", log)
    if found:  # none found may be Wikipedia not answering: the next plan looks again
        jsonio.write(wd / "pictures.json", found)
    return found
