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


def test_a_person_with_no_photo_becomes_a_map_of_their_place_never_stock(store, monkeypatch):
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(plate="assets/plate_000.jpg") or True)
    monkeypatch.setattr(assets, "_footage", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no stock for a person")))
    p, wd = _film(store, [{"kind": "portrait", "entity": "Norman Lamont", "place": "London", "start": 0, "end": 4},
                          {"kind": "archive", "entity": "Treasury", "search": "HM Treasury building", "start": 4, "end": 8}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert shots[0]["kind"] == "map" and shots[0]["places"] == ["London"]
    assert shots[1]["kind"] == "paper" and shots[1]["overlays"][0]["text"] == "Treasury"


def test_footage_never_borrows_another_shots_search(store, monkeypatch):
    tried = []
    monkeypatch.setattr(assets, "_try_clips", lambda shot, i, folder, used, look, search: tried.append(search) or False)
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
