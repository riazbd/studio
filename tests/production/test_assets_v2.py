"""Pictures of the subject itself (research, 9 Nov 2026): a film about Britain shows Britain, its people and its buildings.
The first film borrowed other shots' stock searches when its own found nothing, and a minute of coffee mug followed."""
from conftest import TOPIC

from studio.core import jsonio
from studio.production import assets
from studio.providers import commons, wikipedia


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


def test_a_person_with_no_photo_is_never_a_map_or_stock_or_a_card(store, monkeypatch):
    """Soros became a map of New York in the first pilot, a place the story never visits; a person icon over a name
    stood in for Guthrie in the dollar's dry plan (15 Nov 2026). The scene before carries on."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: [])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(plate="assets/plate_000.jpg") or True)
    monkeypatch.setattr(assets, "_footage", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no stock for a person")))
    p, wd = _film(store, [{"kind": "portrait", "entity": "Norman Lamont", "place": "London", "start": 0, "end": 4},
                          {"kind": "archive", "entity": "Treasury", "search": "HM Treasury building", "start": 4, "end": 8}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["kind"] for s in shots] == ["paper"] and shots[0]["card"] == "Treasury" and (shots[0]["start"], shots[0]["end"]) == (0, 8)


def test_footage_never_borrows_another_shots_search(store, monkeypatch):
    tried = []
    monkeypatch.setattr(assets, "_try_clips", lambda shot, i, folder, used, look, search: tried.append(search) or False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    p, wd = _film(store, [{"kind": "title", "text": "Markets", "start": 0, "end": 2, "overlays": []},
                          {"kind": "footage", "search": "London trading floor", "place": "London", "start": 2, "end": 4},
                          {"kind": "footage", "search": "coffee mug", "place": "London", "start": 4, "end": 8}])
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


def test_a_far_place_with_no_picture_is_mapped_beside_the_storys_own_place():
    got = assets.instead({"kind": "archive", "entity": "Quantum Fund", "place": "New York", "start": 0, "end": 4}, "London")
    assert got["kind"] == "map" and got["places"] == ["London", "New York"]


def test_a_person_with_no_photograph_is_never_a_placeholder_card(store, monkeypatch):
    """A person icon over a name stood in for Guthrie and Rogoff in the dollar's dry plan (15 Nov 2026): the scene before
    carries on instead."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: [])
    p, wd = _film(store, [{"kind": "title", "text": "The pound", "start": 0, "end": 3, "overlays": []},
                          {"kind": "portrait", "entity": "Helmut Schlesinger", "start": 3, "end": 6, "overlays": []}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [(s["kind"], s["start"], s["end"]) for s in shots] == [("title", 0, 6)]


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


def test_failed_footage_is_never_the_storys_map(store, monkeypatch):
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
    assert [(s["kind"], s["start"], s["end"]) for s in shots] == [("paper", 0, 12)]  # failed footage is never a map (15 Nov 2026)


def test_a_photo_left_long_gets_a_second_photo_for_its_second_half(store, monkeypatch):
    """The Bank of England held 11.5 s in the eighth pilot after its neighbour found nothing."""
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": "File:B1.jpg", "credit": "a"}, {"title": "File:B2.jpg", "credit": "b"}])
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    p, wd = _film(store, [{"kind": "archive", "entity": "Bank of England", "search": "Bank of England", "start": 0, "end": 11, "overlays": []}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["source_title"] for s in shots] == ["File:B1.jpg", "File:B2.jpg"] and shots[1]["start"] == 5.5


def test_footage_with_no_fitting_clip_or_photograph_leaves_the_scene_before_on_screen(store, monkeypatch):
    """Never the story's map in its place (visuals v5, 15 Nov 2026)."""
    monkeypatch.setattr(assets, "_try_clips", lambda *a: False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: (_ for _ in ()).throw(AssertionError("never a map")))
    p, wd = _film(store, [{"kind": "title", "text": "The port", "start": 0, "end": 3, "overlays": []},
                          {"kind": "footage", "search": "container port cranes", "place": "Rotterdam", "start": 3, "end": 9}])
    assets.run(store, p)
    assert [(s["kind"], s["end"]) for s in jsonio.read(wd / "shots.json", {})["shots"]] == [("title", 9)]


def _cam(x, y, z):
    return {"cam": {"a": [x, y, z], "b": [x, y, z]}}


def test_a_map_showing_the_view_an_earlier_map_showed_is_left_out_unless_it_draws_a_new_route(store, monkeypatch):
    """The monarchs' plan drew North America nine times under different place names (Canada, United States, Mexico;
    North America, Caribbean, Mexico; Central Mexico, United States, Canada), one of them empty (16 Nov 2026)."""
    views = {"0": _cam(14500, 25600, 0.108), "1": _cam(13800, 23500, 0.083), "2": _cam(9100, 22500, 0.045), "3": _cam(14500, 29100, 0.6), "4": _cam(13800, 23500, 0.083)}
    monkeypatch.setattr(assets, "_map", lambda shot, i, folder: shot.update(map=views[shot["tag"]]) or True)
    p, wd = _film(store, [{"kind": "map", "tag": "0", "places": ["North America", "Caribbean"], "start": 0, "end": 2, "overlays": []},
                          {"kind": "map", "tag": "1", "places": ["Canada", "Mexico"], "start": 2, "end": 4, "overlays": []},
                          {"kind": "map", "tag": "2", "places": ["Central Mexico", "Canada"], "route": ["Central Mexico", "Canada"], "start": 4, "end": 6, "overlays": []},
                          {"kind": "map", "tag": "3", "places": ["Angangueo"], "start": 6, "end": 8, "overlays": []},
                          {"kind": "map", "tag": "4", "places": ["Mexico", "United States"], "start": 8, "end": 10, "overlays": []}])
    assets.run(store, p)
    kept = [s["tag"] for s in jsonio.read(wd / "shots.json", {})["shots"] if s["kind"] == "map"]
    assert kept == ["0", "2", "3"]  # the same continent again only to draw its route; a close view of one place is its own


def test_the_footage_judge_wants_the_named_subject_itself_not_a_stand_in():
    """Particles passed for "a dense swarm of monarchs" and a canyon lake for "mountain forest canopy" (16 Nov 2026)."""
    assert "clearly recognisable" in assets.FOOTAGE_JUDGE and "stand-in" in assets.FOOTAGE_JUDGE


def test_the_planner_asks_drawings_of_the_films_own_subject_never_a_symbol():
    """The monarchs' plan searched "flock of birds migrating" for the butterflies' migration (16 Nov 2026); drawings,
    which replaced the footage, are asked of the film's own subject too."""
    from studio.production import scenes
    line = next(x for x in scenes.PROMPT.splitlines() if '"kind":"drawing"' in x)
    assert "the film's own subject" in line and "never text, a chart, a logo or a symbol" in line


def test_a_panorama_is_never_mounted_small_it_fills_the_frame_and_the_camera_travels_along_it(store, monkeypatch):
    """The Panama Canal's widest photograph was mounted as an inset: a thin strip nobody could read (16 Nov 2026)."""
    from PIL import Image
    p, wd = _film(store, [{"kind": "picture", "picture": "P1", "image": "assets/picture_01.jpg", "frame": "inset", "move": "push", "start": 0, "end": 10, "overlays": []}])
    (wd / "assets").mkdir(exist_ok=True)
    Image.new("RGB", (3000, 600), (90, 90, 90)).save(wd / "assets" / "picture_01.jpg")
    assets.run(store, p)
    s = jsonio.read(wd / "shots.json", {})["shots"][0]
    assert s["frame"] == "full" and s["move"] in ("left", "right")


def _s(kind, a, b, **kw):
    return {"kind": kind, "start": a, "end": b, "overlays": [], **kw}


def test_a_lost_shots_time_goes_to_the_neighbour_that_can_hold_it_never_to_a_title_card():
    """Lost footage gave its time to the title before it: a title card stood 20 s in the monarchs' plan (16 Nov 2026)."""
    got = assets.close_gaps([_s("title", 0, 4, text="T"), _s("footage", 4, 20, gone=True), _s("picture", 20, 26, picture="P1")])
    assert got[0]["end"] == 4 and got[1]["start"] == 4 and got[1]["end"] == 26


def test_between_two_alike_neighbours_a_lost_shots_time_is_shared():
    got = assets.close_gaps([_s("document", 0, 6, fact="E1"), _s("footage", 6, 16, gone=True), _s("counter", 16, 22, number="5%")])
    assert got[0]["end"] == got[1]["start"] == 11


def test_a_lost_first_shot_still_gives_its_time_to_the_next():
    got = assets.close_gaps([_s("footage", 0, 5, gone=True), _s("picture", 5, 10, picture="P1")])
    assert got[0]["start"] == 0


def test_a_photograph_left_long_by_a_lost_neighbour_gets_its_second_look(store, monkeypatch):
    """A caterpillar photograph held 26 s in the monarchs' plan once the footage after it was lost (16 Nov 2026)."""
    monkeypatch.setattr(assets, "_try_clips", lambda *a: False)
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    p, wd = _film(store, [{"kind": "picture", "picture": "P1", "image": "assets/picture_01.jpg", "frame": "full", "move": "push", "start": 0, "end": 10, "overlays": []},
                          {"kind": "footage", "search": "x", "place": "", "start": 10, "end": 26, "overlays": []}])
    got = jsonio.read(wd / "shots.json", {}) and assets.run(store, p) and jsonio.read(wd / "shots.json", {})["shots"]
    assert [s["picture"] for s in got] == ["P1", "P1"] and got[0]["move"] != got[1]["move"] and got[-1]["end"] == 26


def test_a_commons_photograph_that_copies_one_the_film_already_shows_is_passed_over(tmp_path, monkeypatch):
    """The Panama Canal's railway engraving came back from Commons as an "archive" photograph beside the film's own copy
    of it, three times in four minutes (16 Nov 2026)."""
    from PIL import Image, ImageOps
    art = Image.new("RGB", (1600, 900), (120, 110, 90))
    for k in range(0, 1600, 200):
        art.paste((30, 30, 30), (k, 200, k + 70, 900))
    art.save(tmp_path / "picture_01.jpg")
    other = Image.new("RGB", (1600, 900), (20, 60, 140))
    srcs = {"File:Copy.jpg": ImageOps.grayscale(art).convert("RGB"), "File:New.jpg": other}
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [{"title": t, "credit": "c"} for t in srcs])
    monkeypatch.setattr(commons, "download", lambda title, dest: srcs[title].save(dest) or True)
    monkeypatch.setattr(assets, "_shows", lambda path, wanted, prompt=None: True)
    shot = {"kind": "archive", "search": "railway"}
    assert assets._archive(shot, 5, tmp_path) and shot["source_title"] == "File:New.jpg"
