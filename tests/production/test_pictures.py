"""Photographs of the event itself (step 3 of the quality plan, 10 Nov 2026): only pictures Wikipedia's editors chose,
the ones in the event's own article and the lead photo of each thing or place the story names. Never a search: eight
pilots of Commons search hits brought strangers, trams and the wrong buildings. A drawn film measured 33% of its time
changing heavily against the top channels' 54%; flat paper has no texture, a photograph does."""
import importlib.util
from pathlib import Path

import pytest

from studio.core import jsonio
from studio.production import assets, kinds, pictures, scenes
from studio.providers import commons, llm, wikipedia


class Reply:
    def __init__(self, data, status=200):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def info(title, w=2000, h=1300, licence="CC BY 2.0"):
    return {"title": title, "imageinfo": [{"width": w, "height": h, "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": "Ann Author"}}}]}


# --- what the editors put in the article ---------------------------------------------------------------------------

def test_an_articles_pictures_are_its_photographs_with_their_captions(monkeypatch):
    items = [{"type": "image", "title": "File:Protest_in_Buenos_Aires.jpg", "caption": {"text": "Depositors protest the freezing of their accounts."}},
             {"type": "image", "title": "File:Inflation_chart.png", "caption": {"text": "Monthly inflation"}},
             {"type": "image", "title": "File:Argentina_map.svg", "caption": {"text": "Map"}},
             {"type": "image", "title": "File:Buenos_Aires_-_Manifestación_contra_el_Corralito.JPG"},
             {"type": "video", "title": "File:Riot.webm", "caption": {"text": "Riot"}}]
    seen = {}
    monkeypatch.setattr(wikipedia.requests, "get", lambda url, **kw: seen.update(url=url) or Reply({"items": items}))
    got = wikipedia.article_images("1998–2002 Argentine great depression")
    assert "media-list/1998%E2%80%932002_Argentine_great_depression" in seen["url"]
    assert got == [{"file": "File:Protest in Buenos Aires.jpg", "caption": "Depositors protest the freezing of their accounts."},
                   {"file": "File:Buenos Aires - Manifestación contra el Corralito.JPG", "caption": "Buenos Aires - Manifestación contra el Corralito"}]


def test_an_unreadable_article_has_no_pictures(monkeypatch):
    def boom(*a, **k):
        raise wikipedia.requests.ConnectionError("down")
    monkeypatch.setattr(wikipedia.requests, "get", boom)
    assert wikipedia.article_images("Black Wednesday") == [] and wikipedia.links("Black Wednesday") == []


def test_an_articles_links_are_read_page_after_page(monkeypatch):
    pages = [{"query": {"pages": {"1": {"links": [{"ns": 0, "title": "Bank of England"}]}}}, "continue": {"plcontinue": "x", "continue": "||"}},
             {"query": {"pages": {"1": {"links": [{"ns": 0, "title": "Pound sterling"}]}}}}]
    calls = []
    monkeypatch.setattr(wikipedia.requests, "get", lambda url, params, **kw: calls.append(dict(params)) or Reply(pages[len(calls) - 1]))
    assert wikipedia.links("Black Wednesday") == ["Bank of England", "Pound sterling"]
    assert calls[1]["plcontinue"] == "x"


# --- which of them the film may show ------------------------------------------------------------------------------

def stub(monkeypatch, article=(), lead=None, things=(), verdict=None, licence=None, size=None):
    monkeypatch.setattr(wikipedia, "article_images", lambda title: list(article))
    monkeypatch.setattr(wikipedia, "links", lambda title: ["Bank of England", "Pound sterling", "Inflation"])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: (lead or {}).get(title, []))
    monkeypatch.setattr(commons, "file_info", lambda title: info(title, *(size or {}).get(title, (2000, 1300)), licence=(licence or {}).get(title, "CC BY 2.0")))
    monkeypatch.setattr(commons, "find_all", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a picture is never searched for")))
    got = []
    monkeypatch.setattr(commons, "download", lambda title, path: got.append((title, Path(path).name)) or Path(path).write_bytes(b"x") or True)

    def complete(prompt, **kw):
        if kw.get("image_paths"):
            name = next(t for t, n in reversed(got) if n == Path(kw["image_paths"][0]).name)  # the file just downloaded
            return {"photo": True, "one_person": False, "shows": True, "belongs": True, **(verdict or {}).get(name, {})}
        return {"titles": list(things)}
    monkeypatch.setattr(llm, "complete", complete)
    return got


def test_the_events_own_photographs_come_first_then_the_things_the_story_names(tmp_path, monkeypatch):
    stub(monkeypatch, article=[{"file": "File:Protest.jpg", "caption": "Depositors protest"}],
         lead={"Bank of England": ["File:BoE.jpg"]}, things=["Bank of England", "Made Up Article"])
    got = pictures.gather("Black Wednesday", "The Bank of England sold reserves.", tmp_path)
    assert [(p["id"], p["caption"], p["source_title"]) for p in got] == [("P1", "Depositors protest", "File:Protest.jpg"), ("P2", "Bank of England", "File:BoE.jpg")]
    assert got[0]["image"] == "assets/picture_01.jpg" and (tmp_path / "picture_01.jpg").exists() and "CC BY" in got[0]["credit"]


def test_charts_maps_and_lone_faces_are_not_the_events_photographs(tmp_path, monkeypatch):
    """A chart is drawn by the film itself in its own look; a person's face is a portrait, shown when they are named."""
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": n} for n in ("Chart", "Face", "Wrong", "Crowd")],
         verdict={"File:Chart.jpg": {"photo": False, "one_person": False, "shows": True}, "File:Face.jpg": {"photo": True, "one_person": True, "shows": True},
                  "File:Wrong.jpg": {"photo": True, "one_person": False, "shows": False}})
    got = pictures.gather("Black Wednesday", "", tmp_path)
    assert [p["source_title"] for p in got] == ["File:Crowd.jpg"] and not (tmp_path / "picture_02.jpg").exists()


def test_only_free_landscape_pictures_big_enough_for_the_frame(tmp_path, monkeypatch):
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": n} for n in ("SA", "Small", "Tall", "Good")],
         licence={"File:SA.jpg": "CC BY-SA 4.0"}, size={"File:Small.jpg": (800, 500), "File:Tall.jpg": (1300, 2000)})
    assert [p["source_title"] for p in pictures.gather("X", "", tmp_path)] == ["File:Good.jpg"]


def test_a_film_shows_at_most_eight_of_them(tmp_path, monkeypatch):
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": str(n)} for n in range(12)])
    got = pictures.gather("X", "", tmp_path)
    assert len(got) == pictures.MOST == 8 and [p["id"] for p in got][-1] == "P8"


def test_a_thing_is_only_an_article_the_events_article_links_to(tmp_path, monkeypatch):
    """The model picks among the editors' own links, so a thing's picture is that article's, never a guess at a title."""
    stub(monkeypatch, lead={"Pound sterling": ["File:Notes.jpg"], "Invented": ["File:No.jpg"]}, things=["Pound sterling", "Invented"])
    assert [p["source_title"] for p in pictures.gather("X", "the pound", tmp_path)] == ["File:Notes.jpg"]


def test_the_pictures_are_gathered_once_per_film(store, monkeypatch):
    from conftest import TOPIC
    p = store.create("a-film", {**TOPIC, "name": "Black Wednesday", "wikipedia": "Black Wednesday"}, "T")
    jsonio.write(store.workdir(p) / "script.json", {"chapters": [{"sentences": [{"text": "The Bank of England sold reserves."}]}]})
    calls = []
    monkeypatch.setattr(pictures, "gather", lambda event, narration, folder: calls.append(event) or [{"id": "P1", "caption": "c", "image": "assets/picture_01.jpg"}])
    assert pictures.run(store, p) == pictures.run(store, p) == [{"id": "P1", "caption": "c", "image": "assets/picture_01.jpg"}]
    assert calls == ["Black Wednesday"]


def test_a_film_with_no_article_has_no_pictures(store, monkeypatch):
    from conftest import TOPIC
    p = store.create("a-film", TOPIC, "T")
    monkeypatch.setattr(pictures, "gather", lambda *a: (_ for _ in ()).throw(AssertionError("nothing to read")))
    assert pictures.run(store, p) == []


# --- the planner places them --------------------------------------------------------------------------------------

PICS = [{"id": "P1", "caption": "Depositors protest", "image": "assets/picture_01.jpg", "credit": "Ann / CC BY 2.0", "source_title": "File:Protest.jpg"}]


def test_a_planned_picture_is_one_of_the_films_own():
    got = kinds.scene({"kind": "picture", "picture": "P1"}, [], "s", "s", "London", PICS)
    assert got == {"kind": "picture", "picture": "P1", "image": "assets/picture_01.jpg", "credit": "Ann / CC BY 2.0", "source_title": "File:Protest.jpg",
                   "caption": "Depositors protest", "place": "London"}  # a picture lost later becomes a map of the place, never a blank page
    assert kinds.scene({"kind": "picture", "picture": "P9"}, [], "s", "s", "London", PICS) is None
    assert "picture" not in kinds.DRAWN


def test_a_picture_is_shown_once():
    from test_scenes import SCRIPT, PACK, WORDS, SECONDS
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "picture", "picture": "P1"}},
                                                     {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}},
                                                     {"sentence": 2, "from": "By evening", "scene": {"kind": "picture", "picture": "P1"}}]},
                       SCRIPT, PACK, WORDS, SECONDS, PICS)
    assert sum(s["kind"] == "picture" for s in got) >= 1 and len({s["start"] for s in got if s["kind"] == "picture" and s["start"] > 10}) == 0


def test_the_planner_is_told_the_films_pictures():
    prompt = scenes.prompt_for({"chapters": [{"sentences": [{"text": "x", "sources": []}]}]}, [], PICS)
    assert '"kind":"picture"' in prompt and "P1: Depositors protest" in prompt
    assert "P1" not in scenes.prompt_for({"chapters": [{"sentences": [{"text": "x", "sources": []}]}]}, [], [])


def test_a_picture_needs_no_search_and_one_that_was_lost_becomes_a_map(store, monkeypatch):
    from conftest import TOPIC
    monkeypatch.setattr(commons, "find_all", lambda *a, **k: (_ for _ in ()).throw(AssertionError("never searched")))
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map={"drawn": True}) or True)
    p = store.create("a-film", TOPIC, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 8, "place": "London", "shots": [
        {**PICS[0], "kind": "picture", "start": 0, "end": 4, "overlays": []}, {"kind": "picture", "picture": "P2", "place": "London", "start": 4, "end": 8, "overlays": []}]})
    assets.run(store, p)
    shots = jsonio.read(store.workdir(p) / "shots.json", {})["shots"]
    assert shots[0]["kind"] == "picture" and shots[0]["image"] == "assets/picture_01.jpg" and shots[1]["kind"] == "map"


# --- the reel draws them ------------------------------------------------------------------------------------------

@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_a_picture_fills_the_frame_moves_and_credits_its_author(page):
    at = page([{"kind": "picture", "picture": "P1", "image": "assets/photo.jpg", "credit": "Ann Author / CC BY 2.0", "caption": "Depositors protest",
                "start": 0, "end": 6, "overlays": []}])
    box = "(() => { const r = document.querySelector('.scene img.pic').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, r.width]; })()"
    early, late = at(0.3, box), at(5.8, box)
    assert all(b[0] <= 0.5 and b[1] <= 0.5 and b[2] >= 1919.5 and b[3] >= 1079.5 for b in (early, late))
    assert late[4] > early[4] * 1.05
    assert "Ann Author" in at(3.0, "document.querySelector('.scene .credit').textContent")
    assert at(3.0, "document.querySelector('.scene').textContent.includes('Depositors')") is False  # an unchecked caption is never shown


def test_a_things_own_article_photographs_follow_its_lead_photo(tmp_path, monkeypatch):
    """Most of Wikimedia is share-alike, which a sold film cannot use: Black Wednesday's own article and the lead
    photos of the six things it names gave two pictures."""
    stub(monkeypatch, lead={"Bank of England": ["File:BoE.jpg", "File:BoE2.jpg", "File:BoE3.jpg"]}, things=["Bank of England"])
    monkeypatch.setattr(wikipedia, "article_images", lambda title: [{"file": "File:Vault.jpg", "caption": "The gold vault"}] if title == "Bank of England" else [])
    got = pictures.gather("Black Wednesday", "the Bank of England", tmp_path)
    assert [(p["caption"], p["source_title"]) for p in got] == [("Bank of England", "File:BoE.jpg"), ("Bank of England", "File:BoE2.jpg"), ("The gold vault", "File:Vault.jpg")]


def test_a_picture_from_another_age_or_place_than_the_story_is_left_out(tmp_path, monkeypatch):
    """The Treasury's article gave a 1600s engraving of Whitehall to a story of 1992."""
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": n} for n in ("Engraving", "Bank")], verdict={"File:Engraving.jpg": {"belongs": False}})
    seen = []
    real = llm.complete
    monkeypatch.setattr(llm, "complete", lambda prompt, **kw: seen.append(prompt) or real(prompt, **kw))
    assert [p["source_title"] for p in pictures.gather("Black Wednesday", "", tmp_path)] == ["File:Bank.jpg"]
    assert "Black Wednesday" in seen[0]


def test_every_things_lead_photos_come_before_any_of_their_articles_photos(tmp_path, monkeypatch):
    stub(monkeypatch, lead={"A": ["File:A.jpg"], "B": ["File:B.jpg"]}, things=["A", "B"])
    monkeypatch.setattr(wikipedia, "links", lambda title: ["A", "B"])
    monkeypatch.setattr(wikipedia, "article_images", lambda title: [{"file": f"File:{title}-inside.jpg", "caption": "inside"}] if title in "AB" else [])
    assert [p["source_title"] for p in pictures.gather("X", "a and b", tmp_path)] == ["File:A.jpg", "File:B.jpg", "File:A-inside.jpg", "File:B-inside.jpg"]


def test_a_lost_picture_with_no_place_of_its_own_becomes_a_map_of_the_films_place(store, monkeypatch):
    from conftest import TOPIC
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map={"drawn": True}) or True)
    p = store.create("a-film", TOPIC, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 4, "place": "London", "shots": [{"kind": "picture", "picture": "P2", "start": 0, "end": 4, "overlays": []}]})
    assets.run(store, p)
    shot = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]
    assert shot["kind"] == "map" and shot["places"] == ["London"]
