import pytest
from conftest import TOPIC
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.production import assets
from studio.providers import commons, geo, imagery, llm, pixabay

SUEZ = {"lon": 32.55, "lat": 29.97, "box": [32.4, 29.8, 32.7, 30.1]}
PORT = {"lon": 32.30, "lat": 31.26, "box": [32.2, 31.1, 32.4, 31.4]}
SING = {"lon": 103.8, "lat": 1.3, "box": [103.6, 1.1, 104.0, 1.5]}
ROTT = {"lon": 4.47, "lat": 51.92, "box": [4.3, 51.8, 4.6, 52.0]}


def test_the_view_fits_every_place_on_screen_with_room_around_them():
    v = assets.view([SUEZ, PORT])
    for place in (SUEZ, PORT):
        x, y = assets.screen(v, place["lon"], place["lat"])
        assert 100 <= x <= 1820 and 90 <= y <= 990


def test_the_view_of_two_continents_stays_at_a_scale_the_seamless_source_covers():
    v = assets.view([SING, ROTT])
    assert v["z"] <= imagery.BLUE_MARBLE_UP_TO
    for place in (SING, ROTT):
        x, y = assets.screen(v, place["lon"], place["lat"])
        assert 0 <= x <= 1920 and 0 <= y <= 1080


def test_a_single_small_place_still_shows_its_surroundings():
    tiny = {"lon": 32.3, "lat": 31.2, "box": [32.29, 31.19, 32.31, 31.21]}
    assert assets.view([tiny])["z"] <= assets.MAX_ZOOM


def test_the_plate_always_covers_the_whole_screen_even_at_the_widest_moment_of_the_move():
    for places in ([SUEZ, PORT], [SING, ROTT], [SUEZ]):
        v = assets.view(places)
        w, h = (v["x1"] - v["x0"] + 1) * 256, (v["y1"] - v["y0"] + 1) * 256
        left, top = (v["cx"] - v["x0"]) * 256, (v["cy"] - v["y0"]) * 256
        half_w, half_h = 960 / min(v["s0"], v["s1"]), 540 / min(v["s0"], v["s1"])
        assert left >= half_w and top >= half_h and w - left >= half_w and h - top >= half_h


def film(store, shots, monkeypatch):
    p = store.create("a-film", {**TOPIC, "name": "Suez"}, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 30.0, "shots": shots})
    monkeypatch.setattr(imagery, "stitch", lambda z, a, b, c, d: (Image.new("RGB", ((c - a + 1) * 256, (d - b + 1) * 256), "#223344"), "NASA Blue Marble"))
    return p


def test_a_map_shot_gets_its_plate_labels_and_route(store, monkeypatch):
    p = film(store, [{"kind": "map", "places": ["Singapore", "Rotterdam"], "route": ["Singapore", "Rotterdam"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: {"Singapore": SING, "Rotterdam": ROTT}[n])
    monkeypatch.setattr(geo, "sea_route", lambda a, b: [[103.8, 1.3], [4.47, 51.92]])
    got = assets.run(store, p)
    saved = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]
    assert got == {"maps": 1, "photos": 0, "footage": 0, "replaced": 0}
    assert (store.workdir(p) / saved["plate"]).exists() and [x["name"] for x in saved["labels"]] == ["Singapore", "Rotterdam"]
    assert saved["route_line"] == [[103.8, 1.3], [4.47, 51.92]] and saved["credit"] == "NASA Blue Marble"


def test_a_place_the_map_cannot_find_loses_its_label_not_the_film(store, monkeypatch):
    p = film(store, [{"kind": "map", "places": ["Suez", "Nowhere"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: SUEZ if n == "Suez" else None)
    assets.run(store, p)
    assert [x["name"] for x in jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]["labels"]] == ["Suez"]


def test_a_shot_that_lost_its_picture_gives_its_time_to_its_neighbour_and_never_shows_search_words(store, monkeypatch):
    shots = [{"kind": "stat", "number": "6", "fact": "E1", "start": 0, "end": 5, "words": []}, {"kind": "map", "places": ["Nowhere"], "start": 5, "end": 9, "words": []}]
    p = film(store, shots, monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: None)
    assert assets.run(store, p)["replaced"] == 1
    got = jsonio.read(store.workdir(p) / "shots.json", {})["shots"]
    assert [(s["kind"], s["start"], s["end"]) for s in got] == [("stat", 0, 9)]


def test_when_the_first_shot_fails_the_next_one_opens_the_film(store, monkeypatch):
    shots = [{"kind": "map", "places": ["Nowhere"], "start": 0, "end": 5, "words": []}, {"kind": "stat", "number": "6", "fact": "E1", "start": 5, "end": 9, "words": []}]
    p = film(store, shots, monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: None)
    assets.run(store, p)
    assert [(s["kind"], s["start"], s["end"]) for s in jsonio.read(store.workdir(p) / "shots.json", {})["shots"]] == [("stat", 0, 9)]


def test_a_film_with_no_shots_left_holds(store, monkeypatch):
    p = film(store, [{"kind": "map", "places": ["Nowhere"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: None)
    with pytest.raises(CheckFailed):
        assets.run(store, p)


def _fake_download(title, path):
    Image.new("RGB", (1600, 900)).save(path)
    return True


def test_a_photo_that_does_not_show_what_the_shot_needs_is_refused(store, monkeypatch):
    p = film(store, [{"kind": "photo", "search": "Yellow Fleet", "caption": "Trapped ships", "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(commons, "find_all", lambda q: [{"title": "File:Tram.jpg", "credit": "c"}, {"title": "File:Ships.jpg", "credit": "ok"}])
    monkeypatch.setattr(commons, "download", _fake_download)
    answers = [{"shows": False}, {"shows": True}]
    monkeypatch.setattr(llm, "complete", lambda *a, **k: answers.pop(0))
    assert assets.run(store, p)["photos"] == 1
    assert jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]["credit"] == "ok"


def test_with_no_fitting_photo_the_shot_gives_way(store, monkeypatch):
    p = film(store, [{"kind": "stat", "number": "6", "fact": "E1", "start": 0, "end": 3, "words": []}, {"kind": "photo", "search": "x", "caption": "Trapped ships", "start": 3, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(commons, "find_all", lambda q: [{"title": "File:Tram.jpg", "credit": "c"}])
    monkeypatch.setattr(commons, "download", _fake_download)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"shows": False})
    assert assets.run(store, p)["replaced"] == 1


CLIP = {"id": 7, "page": "https://pixabay.com/v/7", "tags": "ship, sea", "seconds": 12, "author": "Ann", "url": "https://cdn/7.mp4", "width": 1920, "height": 1080, "thumb": "https://cdn/7.jpg"}


def _clip_world(monkeypatch, clips):
    monkeypatch.setattr(pixabay, "search", lambda q, per_page=10: clips)
    monkeypatch.setattr(assets, "_fetch_image", lambda url, path: Image.new("RGB", (64, 36)).save(path) or True)
    monkeypatch.setattr(assets, "_fetch_clip", lambda clip, folder, seconds: 360)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"shows": True})


def test_a_footage_shot_gets_a_fitting_clip_and_its_credit(store, monkeypatch):
    p = film(store, [{"kind": "footage", "search": "container ship", "start": 0, "end": 5, "words": []}], monkeypatch)
    _clip_world(monkeypatch, [CLIP])
    assert assets.run(store, p)["footage"] == 1
    s = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]
    assert s["clip"] == "assets/clip_000" and s["clip_frames"] == 360 and s["clip_author"] == "Ann"


def test_portrait_clips_and_clips_used_before_are_not_taken(store, monkeypatch):
    p = film(store, [{"kind": "footage", "search": "ship", "start": 0, "end": 5, "words": []}, {"kind": "footage", "search": "ship", "start": 5, "end": 9, "words": []}], monkeypatch)
    _clip_world(monkeypatch, [{**CLIP, "id": 1, "width": 1080, "height": 1920}, {**CLIP, "id": 2}])
    got = assets.run(store, p)
    assert got["footage"] == 1 and got["replaced"] == 1


def test_stock_footage_is_judged_as_illustration_and_a_named_photo_as_evidence(store, monkeypatch):
    p = film(store, [{"kind": "footage", "search": "cargo ships waiting", "start": 0, "end": 5, "words": []}], monkeypatch)
    _clip_world(monkeypatch, [CLIP])
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or {"shows": True})
    assets.run(store, p)
    assert "illustrate" in asked[0] and "really show" not in asked[0]


def test_a_search_with_nothing_fitting_borrows_from_the_films_other_searches(store, monkeypatch):
    shots = [{"kind": "footage", "search": "ship", "start": 0, "end": 5, "words": []}, {"kind": "footage", "search": "unicorn factory", "start": 5, "end": 9, "words": []}]
    p = film(store, shots, monkeypatch)
    by_search = {"ship": [{**CLIP, "id": 1}, {**CLIP, "id": 2}], "unicorn factory": []}
    _clip_world(monkeypatch, [])
    monkeypatch.setattr(pixabay, "search", lambda q, per_page=10: by_search[q])
    got = assets.run(store, p)
    assert got["footage"] == 2 and got["replaced"] == 0


def test_a_photo_is_downloaded_with_its_credit(store, monkeypatch):
    p = film(store, [{"kind": "photo", "search": "Suez 1869", "caption": "Opening", "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(commons, "find_all", lambda q: [{"title": "File:A.jpg", "credit": "Someone / CC BY"}])
    monkeypatch.setattr(commons, "download", _fake_download)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"shows": True})
    assert assets.run(store, p)["photos"] == 1
    s = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]
    assert (store.workdir(p) / s["image"]).exists() and s["credit"] == "Someone / CC BY"


def test_a_photo_nobody_has_gives_way(store, monkeypatch):
    p = film(store, [{"kind": "stat", "number": "6", "fact": "E1", "start": 0, "end": 3, "words": []}, {"kind": "photo", "search": "x", "caption": "Opening", "start": 3, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(commons, "find_all", lambda q: [])
    assert assets.run(store, p)["replaced"] == 1


def test_a_second_run_does_no_work_twice(store, monkeypatch):
    p = film(store, [{"kind": "map", "places": ["Suez"], "start": 0, "end": 5, "words": []}], monkeypatch)
    calls = []
    monkeypatch.setattr(geo, "locate", lambda n: calls.append(n) or SUEZ)
    assets.run(store, p)
    assets.run(store, p)
    assert len(calls) == 1


def info(licence, width=2000, height=1200, title="File:A.jpg", artist="<b>Someone</b>"):
    return {"title": title, "imageinfo": [{"width": width, "height": height, "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": artist}}}]}


def test_commons_offers_only_free_wide_pictures():
    assert [x["title"] for x in commons.choose([info("CC BY-NC 4.0"), info("Fair use"), info("CC BY 4.0", 2000, 3000), info("CC BY 4.0", 800, 500), info("Public domain", title="File:B.jpg")])] == ["File:B.jpg"]
    assert commons.choose([info("CC BY-ND 4.0")]) == []
    assert commons.choose([info("CC BY 4.0")])[0]["credit"] == "Someone / CC BY 4.0"
