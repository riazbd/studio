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


def test_a_film_has_enough_photographs_to_carry_its_story(tmp_path, monkeypatch):
    """Nine photographs in a 16-minute film left 170 drawn cards: a slideshow (the owner, 15 Nov 2026)."""
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": str(n)} for n in range(40)])
    got = pictures.gather("X", "", tmp_path)
    assert len(got) == pictures.MOST == 24 and [p["id"] for p in got][-1] == "P24"


def test_the_directors_motifs_are_searched_after_the_editors_choices_and_judged_like_them(tmp_path, monkeypatch):
    got = stub(monkeypatch, article=[{"file": "File:Protest.jpg", "caption": "Depositors protest"}],
               verdict={"File:Stranger.jpg": {"shows": False}})
    hits = {"Apple Park": [{"title": "File:Stranger.jpg", "credit": "x / CC BY 2.0"}, {"title": "File:Park.jpg", "credit": "y / CC BY 2.0"}]}
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: hits.get(search, []))
    found = pictures.gather("X", "", tmp_path, motifs=["Apple Park", "Nothing found"])
    assert [(p["source_title"], p["caption"]) for p in found] == [("File:Protest.jpg", "Depositors protest"), ("File:Park.jpg", "Apple Park")]
    assert found[1]["credit"] == "y / CC BY 2.0" and ("File:Stranger.jpg", "picture_02.jpg") in got  # looked at, and refused


def test_a_thing_is_only_an_article_the_events_article_links_to(tmp_path, monkeypatch):
    """The model picks among the editors' own links, so a thing's picture is that article's, never a guess at a title."""
    stub(monkeypatch, lead={"Pound sterling": ["File:Notes.jpg"], "Invented": ["File:No.jpg"]}, things=["Pound sterling", "Invented"])
    assert [p["source_title"] for p in pictures.gather("X", "the pound", tmp_path)] == ["File:Notes.jpg"]


def test_the_pictures_are_gathered_once_per_film(store, monkeypatch):
    from conftest import TOPIC
    p = store.create("a-film", {**TOPIC, "name": "Black Wednesday", "wikipedia": "Black Wednesday"}, "T")
    jsonio.write(store.workdir(p) / "script.json", {"chapters": [{"sentences": [{"text": "The Bank of England sold reserves."}]}]})
    calls = []
    monkeypatch.setattr(pictures, "gather", lambda event, narration, folder, motifs=(), log=None: calls.append(event) or [{"id": "P1", "caption": "c", "image": "assets/picture_01.jpg"}])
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
                   "caption": "Depositors protest", "place": "London", "frame": "full", "move": "push"}  # a picture lost later becomes a map of the place, never a blank page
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


def test_a_picture_needs_no_search_and_one_that_was_lost_leaves_the_one_before_on_screen(store, monkeypatch):
    from conftest import TOPIC
    monkeypatch.setattr(commons, "find_all", lambda *a, **k: (_ for _ in ()).throw(AssertionError("never searched")))
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map={"drawn": True}) or True)
    p = store.create("a-film", TOPIC, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 8, "place": "London", "shots": [
        {**PICS[0], "kind": "picture", "start": 0, "end": 4, "overlays": []}, {"kind": "picture", "picture": "P2", "place": "London", "start": 4, "end": 8, "overlays": []}]})
    assets.run(store, p)
    shots = jsonio.read(store.workdir(p) / "shots.json", {})["shots"]
    assert [(x["kind"], x["start"], x["end"]) for x in shots] == [("picture", 0, 8)] and shots[0]["image"] == "assets/picture_01.jpg"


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


# --- visuals v4: framed, moved and graded as the film was directed (15 Nov 2026) ------------------------------------
V4 = {"visuals": 4, "grade": "archival"}
PIC = {"kind": "picture", "picture": "P1", "image": "assets/photo.jpg", "credit": "Ann Author / CC BY 2.0", "start": 0, "end": 6, "overlays": []}
BOX = "(sel => [...document.querySelectorAll(sel)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, r.width]; }))"


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
@pytest.mark.parametrize("move", ["push", "pull", "left", "right", "rise"])
def test_a_full_picture_moves_as_chosen_and_always_covers_the_frame(page, move):
    at = page([{**PIC, "frame": "full", "move": move}], look=V4)
    early, late = at(0.2, BOX + "('.scene img.pic')")[0], at(5.9, BOX + "('.scene img.pic')")[0]
    assert all(b[0] <= 0.5 and b[1] <= 0.5 and b[2] >= 1919.5 and b[3] >= 1079.5 for b in (early, late))
    assert early != late  # it moves
    assert "sepia" in at(1.0, "getComputedStyle(document.querySelector('.scene img.pic')).filter")  # the film's grade


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_a_split_picture_counts_its_number_beside_the_photograph(page):
    at = page([{**PIC, "frame": "split", "move": "right", "number": "$24 billion", "label": "reserves spent", "at": 0.5}], look=V4)
    assert at(5.9, "document.querySelector('.v4-n').textContent") == "$24 billion"
    assert at(5.9, "document.querySelector('.v4-l').textContent") == "reserves spent"
    photo, side = at(5.9, BOX + "('.v4-box')")[0], at(5.9, BOX + "('.v4-side')")[0]
    assert photo[2] <= side[0] + 0.5 or side[2] <= photo[0] + 0.5  # side by side, never over each other
    words = at(5.9, BOX + "('.v4-n, .v4-l')")
    assert all(w[0] >= side[0] - 0.5 and w[2] <= side[2] + 0.5 for w in words)  # the words fit their side


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_two_pictures_stand_side_by_side_and_both_are_credited(page):
    at = page([{**PIC, "frame": "duo", "move": "push", "with": "P2", "image2": "assets/photo.jpg", "credit2": "Bo Writer / CC0"}], look=V4)
    boxes = at(5.9, BOX + "('.v4-box')")
    assert len(boxes) == 2 and boxes[0][2] <= boxes[1][0] + 0.5 and boxes[0][0] <= 0.5 and boxes[1][2] >= 1919.5
    credit = at(5.9, "document.querySelector('.scene .credit').textContent")
    assert "Ann Author" in credit and "Bo Writer" in credit


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_an_inset_picture_is_mounted_whole_inside_the_frame(page):
    at = page([{**PIC, "frame": "inset", "move": "push"}], look=V4)
    box = at(5.9, BOX + "('.v4-box')")[0]
    assert box[0] > 40 and box[1] > 40 and box[2] < 1880 and box[3] < 1040
    assert abs(box[4] / (box[3] - box[1]) - 1600 / 900) < 0.02  # the photograph's own shape: nothing of it cut away


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_an_earlier_film_still_draws_its_pictures_as_it_was_planned(page):
    at = page([{**PIC, "frame": "split", "number": "$24 billion", "label": "x"}])
    assert at(3.0, "document.querySelectorAll('.v4-box, .v4-side').length") == 0


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_a_v4_title_has_no_decorative_rule_under_it(page):
    """The owner marked the amber rule under a chapter title in red (15 Nov 2026): it says nothing."""
    title = {"kind": "title", "text": "How Did Regulators View App Monopolies?", "start": 0, "end": 6, "layout": 0, "overlays": []}
    assert at_rule(page([title], look=V4)) == 0
    assert at_rule(page([title])) > 0  # a film already being drawn keeps its look to the end


def at_rule(at):
    return at(5.9, "Math.max(0, ...[...document.querySelectorAll('.scene .card-u')].map(e => e.getBoundingClientRect().width * (getComputedStyle(e).display !== 'none')))")


# --- visuals v4: a story about a thing shows the thing --------------------------------------------------------------

def test_a_flat_scan_of_the_storys_own_object_is_kept_as_an_object(tmp_path, monkeypatch):
    """The dollar's article is banknotes and coins; refusing every scan left a 16-minute film six photographs (15 Nov 2026)."""
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": n} for n in ("Note", "Chart", "Street")],
         verdict={"File:Note.jpg": {"photo": False, "object": True}, "File:Chart.jpg": {"photo": False, "object": False}})
    got = pictures.gather("United States dollar", "", tmp_path)
    assert [(p["source_title"], p.get("object", False)) for p in got] == [("File:Note.jpg", True), ("File:Street.jpg", False)]


def test_objects_never_crowd_out_the_scenes(tmp_path, monkeypatch):
    stub(monkeypatch, article=[{"file": f"File:N{n}.jpg", "caption": str(n)} for n in range(30)] + [{"file": "File:Street.jpg", "caption": "street"}],
         verdict={f"File:N{n}.jpg": {"photo": False, "object": True} for n in range(30)})
    got = pictures.gather("X", "", tmp_path)
    assert sum(1 for p in got if p.get("object")) == pictures.OBJECTS and got[-1]["source_title"] == "File:Street.jpg"


def test_the_directors_motifs_come_before_the_linked_articles_own_pictures(tmp_path, monkeypatch):
    stub(monkeypatch, article=[{"file": "File:Protest.jpg", "caption": "Depositors protest"}], lead={"Bank of England": ["File:BoE.jpg"]}, things=["Bank of England"])
    monkeypatch.setattr(wikipedia, "article_images", lambda title: [{"file": "File:Protest.jpg", "caption": "Depositors protest"}] if title == "X"
                        else [{"file": "File:Inside.jpg", "caption": "inside"}])
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:Vault.jpg", "credit": "y / CC BY 2.0"}])
    got = pictures.gather("X", "The Bank of England", tmp_path, motifs=["gold vault"])
    assert [p["source_title"] for p in got] == ["File:Protest.jpg", "File:BoE.jpg", "File:Vault.jpg", "File:Inside.jpg"]


def test_an_object_is_shown_in_a_mount_never_cropped_full_frame():
    pics = [{"id": "P1", "caption": "A $100 note", "image": "assets/picture_01.jpg", "object": True}]
    got = kinds.scene({"kind": "picture", "picture": "P1", "frame": "full", "move": "left"}, [], "the note", "the note", "", pics)
    assert got["frame"] == "inset" and got["move"] == "left"


def test_every_judged_picture_is_recorded_with_why_it_was_kept_or_refused(tmp_path, monkeypatch):
    """What was refused and why is the evidence for the next fix, not a guess (15 Nov 2026)."""
    stub(monkeypatch, article=[{"file": f"File:{n}.jpg", "caption": n} for n in ("Chart", "Good", "SA")],
         verdict={"File:Chart.jpg": {"photo": False, "object": False}}, licence={"File:SA.jpg": "CC BY-SA 4.0"})
    log = []
    pictures.gather("X", "", tmp_path, log=log)
    by = {x["file"]: x for x in log}
    assert by["File:Good.jpg"]["kept"] == "photo" and by["File:Chart.jpg"]["kept"] == "" and by["File:Chart.jpg"]["verdict"]["photo"] is False
    assert by["File:SA.jpg"]["why"] == "not free or too small" and by["File:Good.jpg"]["from"] == "article"


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="needs a browser")
def test_footage_plays_its_frames_in_the_films_grade(page):
    """A clip in a film graded archival looks like the rest of the film (visuals v5, 15 Nov 2026)."""
    clip = {"kind": "footage", "search": "port", "clip": "assets/clip", "clip_frames": 3, "start": 0, "end": 4, "overlays": []}
    at = page([clip], seconds=4, look=V4)
    assert "sepia" in at(0.05, "getComputedStyle(document.querySelector('.scene img.pic')).filter")
    assert at(0.07, "document.querySelector('.scene img.pic').getAttribute('src')").endswith("00003.jpg")


def test_a_picture_planned_again_long_after_returns_under_another_move():
    """Each minute is planned on its own and the dollar's film had twelve photographs: every one planned again in a
    later minute was dropped, and the scene before held 30 to 60 s (fourth dry plan, 15 Nov 2026)."""
    from test_scenes import SCRIPT, PACK, WORDS, SECONDS
    slow = [{**w, "start": w["start"] * 20, "end": w["end"] * 20} for w in WORDS]  # the same words, read over minutes
    got = scenes.build({"place": "London", "beats": [{"sentence": 0, "from": "On", "scene": {"kind": "picture", "picture": "P1", "move": "push"}},
                                                     {"sentence": 1, "from": "But George", "scene": {"kind": "map", "places": ["London"]}},
                                                     {"sentence": 2, "from": "By evening", "scene": {"kind": "picture", "picture": "P1", "move": "push"}}]},
                       SCRIPT, PACK, slow, SECONDS * 20, PICS)
    evening = slow[[w["word"] for w in WORDS].index("By")]["start"]
    first, back = got[0], next(s for s in got if s["start"] <= evening < s["end"])
    assert first["picture"] == back["picture"] == "P1" and back["again"] and back["move"] != first["move"]


def test_the_same_photograph_in_colour_and_in_black_and_white_is_kept_once(tmp_path, monkeypatch):
    """A corn field was the monarchs' film's photograph twice, in colour and in grey, and filled eight scenes (16 Nov 2026)."""
    from PIL import Image, ImageDraw, ImageOps
    art = Image.new("RGB", (1600, 900), (40, 120, 40))
    d = ImageDraw.Draw(art)
    for k in range(0, 1600, 160):
        d.rectangle([k, 200 + (k % 320), k + 80, 900], fill=(200, 180, 60))
    srcs = {"File:Corn.jpg": art, "File:Corn grey.jpg": ImageOps.grayscale(art).convert("RGB"),
            "File:Other.jpg": Image.new("RGB", (1600, 900), (10, 10, 120))}
    monkeypatch.setattr(pictures.commons, "download", lambda file, dest: srcs[file].save(dest) or True)
    monkeypatch.setattr(pictures, "_fits", lambda path, caption, event: ("photo", "fits"))
    out, log = [], []
    free = [{"credit": "A / Public domain"}]
    for f in srcs:
        pictures._take((f, f, free), out, set(), tmp_path, "E", log)
    assert [p["source_title"] for p in out] == ["File:Corn.jpg", "File:Other.jpg"]
    assert next(e for e in log if e["file"] == "File:Corn grey.jpg")["why"].startswith("the same photograph as")


def test_a_film_whose_photographs_were_kept_before_the_twin_check_loses_its_twins_when_read(store, tmp_path):
    from conftest import TOPIC
    from PIL import Image, ImageOps
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "assets").mkdir(parents=True)
    art = Image.new("RGB", (1600, 900), (40, 120, 40))
    for k in range(0, 1600, 200):
        art.paste((200, 180, 60), (k, 300, k + 90, 900))
    art.save(wd / "assets" / "picture_01.jpg")
    ImageOps.grayscale(art).convert("RGB").save(wd / "assets" / "picture_02.jpg")
    jsonio.write(wd / "pictures.json", [{"id": "P1", "caption": "corn", "image": "assets/picture_01.jpg"},
                                        {"id": "P2", "caption": "corn in grey", "image": "assets/picture_02.jpg"}])
    assert [x["id"] for x in pictures.run(store, p)] == ["P1"]
