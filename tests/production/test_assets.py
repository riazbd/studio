import numpy as np
import pytest
from conftest import TOPIC
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.production import assets
from studio.providers import commons, earth, geo, llm, pixabay

SUEZ = {"lon": 32.55, "lat": 29.97, "box": [32.4, 29.8, 32.7, 30.1]}
PORT = {"lon": 32.30, "lat": 31.26, "box": [32.2, 31.1, 32.4, 31.4]}
SING = {"lon": 103.8, "lat": 1.3, "box": [103.6, 1.1, 104.0, 1.5]}
ROTT = {"lon": 4.47, "lat": 51.92, "box": [4.3, 51.8, 4.6, 52.0]}


def xy(place):
    x, y = earth.project(place["lon"], place["lat"])
    return float(x), float(y)


def square(code, w, s, e, n, name=None):
    ring = np.array([[w, s], [e, s], [e, n], [w, n], [w, s]], dtype=float)
    return {"name": name or code, "code": code, "label": ((w + e) / 2, (s + n) / 2), "rank": 2, "sovereign": True,
            "rings": [ring], "outer": [ring], "box": [w, s, e, n]}


@pytest.fixture
def world(monkeypatch):
    lands = (square("EGY", 25, 22, 35, 31.6, "Egypt"), square("SGP", 103.5, 1.1, 104.1, 1.5, "Singapore"), square("NLD", 3.3, 50.7, 7.2, 53.6, "Netherlands"))
    monkeypatch.setattr(earth, "countries", lambda: lands)


def test_the_landing_view_fits_every_place_on_screen_with_room_around_them():
    cam = assets.camera([xy(SUEZ), xy(PORT)])
    for place in (SUEZ, PORT):
        x, y = assets.on_screen(cam["b"], *xy(place))
        assert 100 <= x <= 1820 and 90 <= y <= 990


def test_one_place_is_flown_into_from_a_wider_view_and_lands_on_its_whole_country():
    home = [earth.project(25, 22), earth.project(35, 31.6)]
    home = [(float(x), float(y)) for x, y in home]
    cam = assets.camera([xy(SUEZ)], home=home)
    assert cam["a"][2] < cam["b"][2]
    for corner in home:
        x, y = assets.on_screen(cam["b"], *corner)
        assert 0 <= x <= 1920 and 0 <= y <= 1080


def test_a_single_small_place_still_shows_its_surroundings():
    cam = assets.camera([xy({"lon": 32.3, "lat": 31.2})])
    assert 1500 / cam["b"][2] >= assets.SPAN / 360 * earth.WORLD - 1


def test_the_drawn_shapes_reach_past_the_screen_at_every_moment_of_the_move():
    for places in ([SUEZ, PORT], [SING, ROTT], [SUEZ]):
        cam = assets.camera([xy(p) for p in places])
        x0, y0, x1, y1 = assets.reach(cam)
        for c in (cam["a"], cam["b"]):
            assert x0 <= c[0] - 960 / c[2] and x1 >= c[0] + 960 / c[2] and y0 <= c[1] - 540 / c[2] and y1 >= c[1] + 540 / c[2]


def film(store, shots, monkeypatch):
    p = store.create("a-film", {**TOPIC, "name": "Suez"}, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 30.0, "shots": shots})
    return p


def test_a_map_shot_lights_the_places_countries_and_draws_its_route(store, monkeypatch, world):
    p = film(store, [{"kind": "map", "places": ["Singapore", "Rotterdam"], "route": ["Singapore", "Rotterdam"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: {"Singapore": SING, "Rotterdam": ROTT}[n])
    monkeypatch.setattr(geo, "sea_route", lambda a, b: [[103.8, 1.3], [4.47, 51.92]])
    got = assets.run(store, p)
    saved = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]
    assert got == {"maps": 1, "photos": 0, "drawings": 0, "footage": 0, "replaced": 0}
    m = saved["map"]
    assert [c["name"] for c in m["cities"]] == ["Singapore", "Rotterdam"] and len(m["route"]) == 2
    assert sorted(x["lit"] for x in m["shapes"]) == [0, 1, 2] and saved["credit"] == "Map: Natural Earth"
    assert (store.workdir(p) / saved["still"]).exists() and [x["name"] for x in saved["pins"]] == ["Singapore", "Rotterdam"]


EGYPT = {"lon": 30.0, "lat": 26.5, "box": [25.0, 22.0, 35.0, 31.6]}


def test_a_whole_country_is_lit_not_marked_like_a_city(store, monkeypatch, world):
    """A lab pilot put a city's dot and label on "United Kingdom", in the Irish Sea."""
    p = film(store, [{"kind": "map", "places": ["Egypt", "Suez"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: {"Egypt": EGYPT, "Suez": SUEZ}[n])
    assets.run(store, p)
    m = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]["map"]
    assert [c["name"] for c in m["cities"]] == ["Suez"] and [x["lit"] for x in m["shapes"]].count(1) == 1


def test_a_map_of_a_country_alone_still_lands_on_it(store, monkeypatch, world):
    p = film(store, [{"kind": "map", "places": ["Egypt"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: EGYPT)
    assert assets.run(store, p)["maps"] == 1
    m = jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]["map"]
    x, y = assets.on_screen(m["cam"]["b"], *xy(EGYPT))
    assert m["cities"] == [] and 300 < x < 1620 and 200 < y < 880


def test_a_place_the_map_cannot_find_loses_its_label_not_the_film(store, monkeypatch, world):
    p = film(store, [{"kind": "map", "places": ["Suez", "Nowhere"], "start": 0, "end": 5, "words": []}], monkeypatch)
    monkeypatch.setattr(geo, "locate", lambda n: SUEZ if n == "Suez" else None)
    assets.run(store, p)
    assert [x["name"] for x in jsonio.read(store.workdir(p) / "shots.json", {})["shots"][0]["map"]["cities"]] == ["Suez"]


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
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    got = assets.run(store, p)
    assert got["footage"] == 1 and got["replaced"] == 1


def test_stock_footage_must_show_the_storys_place_not_just_illustrate_it(store, monkeypatch):
    """9 Nov 2026: a lenient "general illustration" judge let Shanghai's skyline into a story about London."""
    p = film(store, [{"kind": "footage", "search": "cargo ships waiting", "place": "Suez", "start": 0, "end": 5, "words": []}], monkeypatch)
    _clip_world(monkeypatch, [CLIP])
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or {"shows": True})
    assets.run(store, p)
    assert "Suez" in asked[0] and "another country" in asked[0] and "illustrat" not in asked[0]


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


def test_a_second_run_does_no_work_twice(store, monkeypatch, world):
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
