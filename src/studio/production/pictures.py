"""The photographs a film may show besides its people (step 3 of the quality plan, 10 Nov 2026): the ones Wikipedia's
editors put in the event's own article, and for each thing or place the story names that the event's article links
to, its lead photographs and the first photographs of its own article, with their captions. Never a search: eight pilots of Commons search hits brought strangers, trams and the wrong
buildings, and the portraits stopped going wrong only when they became the editors' choice. A model only says whether
a picture is a photograph of a scene (a chart, map or logo is not; the film draws its own) and not one person's face
(that is a portrait, shown when they are named), and that it fits its caption."""
from pathlib import Path

from studio.core import jsonio
from studio.providers import commons, llm, wikipedia

MOST = 8  # a 3-minute film plans about 35 scenes; a third of them photographs would bury the drawings
THINGS = 8
LEADS, FROM_ARTICLE = 2, 3  # of each thing: its lead photo and Wikidata's, then the first photos of its own article
LOOKS = 20  # pictures judged at most for one film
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

JUDGE = """Look at this picture. Return JSON {{"photo": true|false, "one_person": true|false, "shows": true|false, "belongs": true|false}}.
photo: a real photograph, painting or engraving of a scene, place, crowd, building or object; false for a chart, graph,
map, diagram, logo, flag, coat of arms, seal, banknote scan with nothing around it, screenshot or page of text.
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


def _fits(path: Path, caption: str, event: str) -> bool:
    res = llm.complete(JUDGE.format(caption=caption.replace('"', "'"), event=event.replace('"', "'")), json_schema={}, image_paths=[path],
                       temperature=0.0, models=MODELS)
    return isinstance(res, dict) and res.get("photo") is True and res.get("one_person") is False and res.get("shows") is True and res.get("belongs") is True


def gather(event: str, narration: str, folder: Path) -> list[dict]:
    """Up to MOST photographs, the event's own first, each downloaded into folder as picture_NN.jpg."""
    folder.mkdir(parents=True, exist_ok=True)
    wanted = [(x["file"], x["caption"]) for x in wikipedia.article_images(event)]
    things = _things(event, narration)
    wanted += [(f, title) for title in things for f in wikipedia.lead_images(title)[:LEADS]]  # what each thing looks like first
    wanted += [(x["file"], x["caption"]) for title in things for x in wikipedia.article_images(title)[:FROM_ARTICLE]]
    out, looked, seen = [], 0, set()
    for file, caption in wanted:
        if len(out) >= MOST or looked >= LOOKS:
            break
        if file in seen:
            continue
        seen.add(file)
        found = commons.file_info(file)
        free = commons.choose([found]) if found else []
        if not free:
            continue
        name = f"picture_{len(out) + 1:02d}.jpg"
        looked += 1
        if commons.download(file, folder / name) and _fits(folder / name, caption, event):
            out.append({"id": f"P{len(out) + 1}", "caption": caption, "image": f"assets/{name}", "credit": free[0]["credit"], "source_title": file})
        else:
            (folder / name).unlink(missing_ok=True)
    return out


def run(store, p) -> list[dict]:
    """The film's photographs, gathered once and kept beside its plan; none for a film with no Wikipedia article."""
    wd = store.workdir(p)
    kept = jsonio.read(wd / "pictures.json", None)
    if isinstance(kept, list):
        return kept
    event = str((p.topic or {}).get("wikipedia") or "")
    if not event:
        return []
    script = jsonio.read(wd / "script.json", {}) or {}
    narration = " ".join(s.get("text", "") for c in script.get("chapters") or [] for s in c.get("sentences") or [])
    found = gather(event, narration, wd / "assets")
    if found:  # none found may be Wikipedia not answering: the next plan looks again
        jsonio.write(wd / "pictures.json", found)
    return found
