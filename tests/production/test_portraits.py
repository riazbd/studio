"""People come from their Wikipedia lead image only (visuals v3, 10 Nov 2026): an editor chose it as that person's
picture, so it cannot be a stranger, a building or an event the way a Commons search hit was in eight pilots."""
from conftest import TOPIC

from studio.core import jsonio
from studio.production import assets
from studio.providers import commons, wikipedia


def page(title, licence, w=1200, h=1600):
    return {"title": title, "imageinfo": [{"width": w, "height": h, "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": "Ann Author"}}}]}


def film(store, shots):
    p = store.create("a-film", TOPIC, "T")
    jsonio.write(store.workdir(p) / "shots.json", {"seconds": 10, "shots": shots})
    return p, store.workdir(p)


def no_search(monkeypatch):
    monkeypatch.setattr(commons, "find_all", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a person is never searched for")))
    monkeypatch.setattr(assets, "_shows", lambda *a, **k: (_ for _ in ()).throw(AssertionError("an editor's choice needs no judge")))


def test_a_portrait_is_the_wikipedia_lead_image_when_its_licence_is_free(store, monkeypatch):
    no_search(monkeypatch)
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: ["File:A.jpg"])
    monkeypatch.setattr(commons, "file_info", lambda title: page(title, "CC BY 3.0"))
    got = []
    monkeypatch.setattr(commons, "download", lambda title, path: got.append(title) or True)
    p, wd = film(store, [{"kind": "portrait", "entity": "John Major", "start": 0, "end": 4}])
    assets.run(store, p)
    shot = jsonio.read(wd / "shots.json", {})["shots"][0]
    assert shot["image"] == "assets/portrait_000.jpg" and shot["source_title"] == "File:A.jpg" and "CC BY" in shot["credit"] and got == ["File:A.jpg"]


def test_a_lead_image_that_is_not_free_or_missing_makes_a_name_card(store, monkeypatch):
    no_search(monkeypatch)
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    monkeypatch.setattr(commons, "file_info", lambda title: page(title, "CC BY-SA 4.0"))
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: ["File:A.jpg"] if title == "John Major" else [])
    monkeypatch.setattr(wikipedia, "describe", lambda title: "German economist" if title == "Helmut Schlesinger" else "")
    p, wd = film(store, [{"kind": "portrait", "entity": "John Major", "start": 0, "end": 4}, {"kind": "map", "places": ["X"], "start": 4, "end": 6, "map": {"drawn": True}},
                         {"kind": "portrait", "entity": "Helmut Schlesinger", "start": 6, "end": 10}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert (shots[0]["kind"], shots[0]["card"]) == ("paper", "John Major") and (shots[2]["kind"], shots[2]["card"]) == ("paper", "Helmut Schlesinger")
    assert shots[2]["person"] and shots[2]["role"] == "German economist" and shots[0]["role"] == ""  # who they are, beside the name


def test_a_person_shown_again_reuses_their_lead_image_without_a_second_download(store, monkeypatch):
    no_search(monkeypatch)
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: ["File:A.jpg"])
    monkeypatch.setattr(commons, "file_info", lambda title: page(title, "Public domain"))
    got = []
    monkeypatch.setattr(commons, "download", lambda title, path: got.append(title) or True)
    p, wd = film(store, [{"kind": "portrait", "entity": "John Major", "start": 0, "end": 4}, {"kind": "map", "places": ["X"], "start": 4, "end": 6, "map": {"drawn": True}},
                         {"kind": "portrait", "entity": "John Major", "start": 6, "end": 10}])
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert got == ["File:A.jpg"] and shots[0]["image"] == shots[2]["image"]


def test_the_free_lead_image_comes_first_then_the_wikidata_images(monkeypatch):
    class R:
        status_code = 200

        def __init__(self, body):
            self.body = body

        def json(self):
            return self.body
    answers = {"https://en.wikipedia.org/w/api.php": {"query": {"pages": {"1": {"pageprops": {"page_image_free": "John_Major_1993_(3).jpg", "wikibase_item": "Q9559"}}}}},
               wikipedia.WIKIDATA: {"claims": {"P18": [{"mainsnak": {"datavalue": {"value": "Prime Minister John Major (cropped).jpg"}}},
                                                        {"mainsnak": {"datavalue": {"value": "John Major 1993 (3).jpg"}}}]}}}
    monkeypatch.setattr(wikipedia.requests, "get", lambda url, params, headers, timeout: R(answers[url]))
    assert wikipedia.lead_images("John Major") == ["File:John Major 1993 (3).jpg", "File:Prime Minister John Major (cropped).jpg"]


def test_a_free_second_choice_is_used_when_the_first_is_share_alike(store, monkeypatch):
    no_search(monkeypatch)
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: ["File:SA.jpg", "File:CC0.jpg"])
    monkeypatch.setattr(commons, "file_info", lambda title: page(title, "CC BY-SA 3.0" if "SA" in title else "CC0"))
    monkeypatch.setattr(commons, "download", lambda title, path: True)
    p, wd = film(store, [{"kind": "portrait", "entity": "Margaret Thatcher", "start": 0, "end": 4}])
    assets.run(store, p)
    assert jsonio.read(wd / "shots.json", {})["shots"][0]["source_title"] == "File:CC0.jpg"


def test_unreadable_pages_mean_no_portrait_not_a_crash(monkeypatch):
    def boom(*a, **k):
        raise wikipedia.requests.ConnectionError("down")
    monkeypatch.setattr(wikipedia.requests, "get", boom)
    assert wikipedia.lead_images("Anyone") == []
