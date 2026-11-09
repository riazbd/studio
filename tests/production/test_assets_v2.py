"""Pictures of the subject itself (research, 9 Nov 2026): a film about Britain shows Britain, its people and its buildings.
The first film borrowed other shots' stock searches when its own found nothing, and a minute of coffee mug followed."""
from conftest import TOPIC

from studio.core import jsonio
from studio.production import assets
from studio.providers import commons


def page(title, licence, w=2000, h=1300, artist="A. Photographer"):
    return {"title": title, "index": 1, "imageinfo": [{"width": w, "height": h, "extmetadata": {
        "LicenseShortName": {"value": licence}, "Artist": {"value": artist}}}]}


def test_a_cc_by_sa_photo_is_not_chosen():
    got = commons.choose([page("File:A.jpg", "CC BY-SA 4.0"), page("File:B.jpg", "CC BY 4.0"), page("File:C.jpg", "Public domain"),
                          page("File:D.jpg", "OGL 3"), page("File:E.jpg", "CC BY-NC 2.0")])
    assert [g["title"] for g in got] == ["File:B.jpg", "File:C.jpg", "File:D.jpg"]


def test_a_portrait_may_be_tall():
    tall = page("File:P.jpg", "CC BY 3.0", w=1200, h=1800)
    assert commons.choose([tall]) == [] and len(commons.choose([tall], portrait=True)) == 1


def test_the_credit_names_the_author_and_licence():
    assert commons.choose([page("File:B.jpg", "CC BY 4.0", artist="Jane Doe")])[0]["credit"] == "Jane Doe / CC BY 4.0"


def _film(store, shots):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"seconds": 10, "shots": shots})
    return p, wd


def test_a_person_with_no_photo_becomes_their_name_set_large_never_a_map_or_stock(store, monkeypatch):
    """Soros became a map of New York in the first pilot, a place the story never visits."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(plate="assets/plate_000.jpg") or True)
    monkeypatch.setattr(assets, "_footage", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no stock for a person")))
    p, wd = _film(store, [{"kind": "portrait", "entity": "Norman Lamont", "place": "London", "start": 0, "end": 4},
                          {"kind": "archive", "entity": "Treasury", "search": "HM Treasury building", "start": 4, "end": 8}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert shots[0]["kind"] == "paper" and shots[0]["card"] == "Norman Lamont"
    assert shots[1]["kind"] == "paper" and shots[1]["card"] == "Treasury"


def test_footage_never_borrows_another_shots_search(store, monkeypatch):
    tried = []
    monkeypatch.setattr(assets, "_try_clips", lambda shot, i, folder, used, look, search: tried.append(search) or False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    p, wd = _film(store, [{"kind": "footage", "search": "London trading floor", "place": "London", "start": 0, "end": 4},
                          {"kind": "footage", "search": "coffee mug", "place": "London", "start": 4, "end": 8}])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(plate="p") or True)
    assets.run(store, p)
    assert tried == ["London trading floor", "coffee mug"]


def test_a_clip_shorter_than_its_state_is_never_used(tmp_path, monkeypatch):
    """A short clip would freeze or, as in the first film, play backwards: the next clip is tried instead."""
    from studio.providers import pixabay
    clips = [{"id": 1, "width": 1920, "height": 1080, "seconds": 3, "thumb": "t", "url": "u", "author": "a"},
             {"id": 2, "width": 1920, "height": 1080, "seconds": 12, "thumb": "t", "url": "u", "author": "b"}]
    monkeypatch.setattr(pixabay, "search", lambda q, per_page=10: clips)
    looked = []
    monkeypatch.setattr(assets, "_fetch_image", lambda url, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    monkeypatch.setattr(assets, "_fetch_clip", lambda clip, where, seconds: looked.append(clip["id"]) or 150)
    shot = {"kind": "footage", "search": "London street", "place": "London", "start": 0, "end": 5}
    assert assets._footage(shot, 0, tmp_path, set())
    assert looked == [2] and shot["clip_id"] == 2


def test_an_archive_search_that_finds_nothing_free_is_tried_again_with_the_plain_name(tmp_path, monkeypatch):
    """"Bank of England building" found only share-alike photos on Commons; "Bank of England" found free ones."""
    asked = []
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: asked.append(search) or ([{"title": "File:B.jpg", "credit": "c"}] if search == "Bank of England" else []))
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    shot = {"kind": "archive", "entity": "Bank of England", "search": "Bank of England building", "start": 0, "end": 4}
    assert assets._archive(shot, 0, tmp_path)
    assert asked == ["Bank of England building", "Bank of England"] and shot["image"] == "assets/archive_000.jpg"


def test_the_same_person_twice_gets_a_different_photograph(store, monkeypatch):
    """The second pilot held one photo of John Major for 11 s across two shots."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:M1.jpg", "credit": "a"}, {"title": "File:M2.jpg", "credit": "b"}])
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    p, wd = _film(store, [{"kind": "portrait", "entity": "John Major", "start": 0, "end": 4}, {"kind": "portrait", "entity": "John Major", "start": 4, "end": 8}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["source_title"] for s in shots] == ["File:M1.jpg", "File:M2.jpg"]


def test_a_far_place_with_no_picture_is_mapped_beside_the_storys_own_place():
    got = assets.instead({"kind": "archive", "entity": "Quantum Fund", "place": "New York", "start": 0, "end": 4}, "London")
    assert got["kind"] == "map" and got["places"] == ["London", "New York"]


def test_one_name_card_twice_in_a_row_becomes_one(store, monkeypatch):
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    p, wd = _film(store, [{"kind": "portrait", "entity": "Helmut Schlesinger", "start": 0, "end": 3, "overlays": []},
                          {"kind": "portrait", "entity": "Helmut Schlesinger", "start": 3, "end": 6, "overlays": [{"type": "headline", "at": 4}]}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert len(shots) == 1 and shots[0]["card"] == "Helmut Schlesinger" and (shots[0]["start"], shots[0]["end"]) == (0, 6) and len(shots[0]["overlays"]) == 1


def test_a_photo_is_never_shown_twice_in_one_film(store, monkeypatch):
    """The fourth pilot showed one aerial photo three times."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:Square.jpg", "credit": "a"}])
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map={}) or True)
    p, wd = _film(store, [{"kind": "archive", "entity": "London Stock Exchange", "place": "London", "start": 0, "end": 4},
                          {"kind": "archive", "entity": "London Stock Exchange", "place": "London", "start": 4, "end": 8}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert shots[0].get("source_title") == "File:Square.jpg" and shots[1]["kind"] == "map"


def test_footage_with_no_fitting_video_takes_a_photograph_of_its_subject(store, monkeypatch):
    monkeypatch.setattr(assets, "_try_clips", lambda *a: False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:Floor.jpg", "credit": "c"}])
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    p, wd = _film(store, [{"kind": "footage", "search": "London trading floor", "place": "London", "start": 0, "end": 4}])
    assets.run(store, p)
    assert jsonio.read(wd / "shots.json", {})["shots"][0]["kind"] == "archive"


def test_a_fallback_map_is_shown_twice_at_most_and_lands_at_once_the_second_time(store, monkeypatch):
    """The sixth pilot flew into London five times: every failed footage shot became the same map."""
    monkeypatch.setattr(assets, "_try_clips", lambda *a: False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map={}) or True)
    p, wd = _film(store, [{"kind": "footage", "search": "a", "place": "London", "start": 0, "end": 4},
                          {"kind": "paper", "card": "X", "start": 4, "end": 6},
                          {"kind": "footage", "search": "b", "place": "London", "start": 6, "end": 8},
                          {"kind": "footage", "search": "c", "place": "London", "start": 8, "end": 12}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["kind"] for s in shots] == ["map", "paper", "map"] and shots[2]["again"] and shots[2]["end"] == 12


def test_a_photo_left_long_gets_a_second_photo_for_its_second_half(store, monkeypatch):
    """The Bank of England held 11.5 s in the eighth pilot after its neighbour found nothing."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:B1.jpg", "credit": "a"}, {"title": "File:B2.jpg", "credit": "b"}])
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    p, wd = _film(store, [{"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "start": 0, "end": 11, "overlays": []}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["source_title"] for s in shots] == ["File:B1.jpg", "File:B2.jpg"] and shots[1]["start"] == 5.5
