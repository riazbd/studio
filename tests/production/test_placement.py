import pytest
"""A photograph is placed only on words it shows (16 Nov 2026): the canal's sample showed an old steamship for a modern
gas tanker and a 1903 cartoon for workers' deaths. Each placed photograph is judged against the words said over it."""
from conftest import TOPIC

from studio.core import jsonio
from studio.production import assets


def _film(store, shots, words):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "assets").mkdir(exist_ok=True)
    for s in shots:
        if s.get("image"):
            (wd / s["image"]).write_bytes(b"jpg")
    (wd / "audio").mkdir(exist_ok=True)
    jsonio.write(wd / "audio" / "words.json", {"words": words, "seconds": 12})
    jsonio.write(wd / "shots.json", {"seconds": 12, "shots": shots})
    return p, wd


WORDS = [{"word": w, "start": i * 1.0, "end": i * 1.0 + 0.9} for i, w in enumerate(
    "Today a modern gas tanker squeezes through the new locks while engineers watch closely".split())]


def _shots():
    return [{"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg", "caption": "A steamship in 1914", "start": 0, "end": 6, "overlays": []},
            {"kind": "picture", "picture": "P2", "image": "assets/picture_2.jpg", "caption": "An LPG tanker in the Agua Clara locks", "start": 6, "end": 12, "overlays": []}]


def test_a_photograph_that_does_not_show_its_words_is_never_placed(store, monkeypatch):
    asked = []

    def judge(path, said, caption):
        asked.append((path.name, said, caption))
        return "tanker" in caption.lower()
    monkeypatch.setattr(assets, "_shows_words", judge)
    p, wd = _film(store, _shots(), WORDS)
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert [(s["picture"], s["start"], s["end"]) for s in shots] == [("P2", 0, 12)]
    assert asked[0] == ("picture_1.jpg", "Today a modern gas tanker squeezes", "A steamship in 1914")


def test_a_judged_photograph_is_not_asked_again_on_a_resume(store, monkeypatch):
    asked = []
    monkeypatch.setattr(assets, "_shows_words", lambda path, said, caption: asked.append(path.name) or True)
    p, wd = _film(store, _shots(), WORDS)
    assets.run(store, p)
    assets.run(store, p)
    assert asked == ["picture_1.jpg", "picture_2.jpg"]


def test_the_judge_reads_the_words_and_the_caption(monkeypatch, tmp_path):
    seen = {}

    def complete(prompt, **kw):
        seen["prompt"], seen["images"] = prompt, kw.get("image_paths")
        return {"fits": False, "why": "a steamship, not a tanker"}
    monkeypatch.setattr(assets.llm, "complete", complete)
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"jpg")
    assert assets._shows_words(photo, "a modern gas tanker", "A steamship in 1914") is False
    assert "a modern gas tanker" in seen["prompt"] and "A steamship in 1914" in seen["prompt"] and seen["images"] == [photo]


def test_a_judge_that_cannot_answer_keeps_the_photograph(monkeypatch, tmp_path):
    """No answer is no evidence against the photograph: the editors chose it for these words."""
    monkeypatch.setattr(assets.llm, "complete", lambda prompt, **kw: None)
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"jpg")
    assert assets._shows_words(photo, "a modern gas tanker", "x") is True


LONG = "The new locks opened in 2016. Tankers wait in the bay for days. The pilots board each ship at dawn. Then the gates close behind it.".split()


def _long_film(store, judge_ok=lambda name: True, monkeypatch=None):
    """A photograph left 24 s by a lost neighbour; the film has two more photographs the words name."""
    words = [{"word": w, "start": i * 1.0, "end": i * 1.0 + 0.9} for i, w in enumerate(LONG)]
    shots = [{"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg", "caption": "Agua Clara locks opening 2016", "start": 0, "end": 12, "overlays": []},
             {"kind": "portrait", "entity": "Nobody Known", "start": 12, "end": 24, "overlays": []}]
    p, wd = _film(store, shots, words)
    jsonio.write(wd / "audio" / "words.json", {"words": words, "seconds": 24})
    jsonio.write(wd / "shots.json", {"seconds": 24, "shots": shots})
    jsonio.write(wd / "script.json", {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": t + "."} for t in " ".join(LONG).rstrip(".").split(". ")]}]})
    jsonio.write(wd / "evidence.json", [])
    photos = [{"id": "P1", "caption": "Agua Clara locks opening 2016", "image": "assets/picture_1.jpg", "credit": "c"},
              {"id": "P2", "caption": "Tankers wait in the bay", "image": "assets/picture_2.jpg", "credit": "c"},
              {"id": "P3", "caption": "Pilots board a ship at dawn", "image": "assets/picture_3.jpg", "credit": "c"}]
    for x in photos:
        (wd / x["image"]).write_bytes(b"jpg")
    jsonio.write(wd / "pictures.json", photos)
    return p, wd


def test_a_photograph_left_long_by_a_lost_neighbour_gives_its_time_to_the_films_other_photographs(store, monkeypatch):
    """A photograph stood 29 s and a map 36 s in the canal's and the dollar's plans (16 Nov 2026): the time a lost shot
    leaves is filled with what the film has for those words, judged on them, never one photograph for half a minute."""
    from studio.production import variety
    from studio.providers import commons, wikipedia
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: [])
    monkeypatch.setattr(assets, "_shows_words", lambda path, said, caption: True)
    p, wd = _long_film(store)
    assets.run(store, p)
    shots = jsonio.read(wd / "shots.json", {})["shots"]
    assert all(s["end"] - s["start"] <= variety.HOLD["picture"] * variety.OVER for s in shots)
    assert [(s.get("picture"), s["start"], s["end"]) for s in shots] == [("P1", 0, 12), ("P3", 12, 24)]  # the pilots are said then


def test_a_photograph_offered_to_fill_a_hold_is_judged_on_its_words_first(store, monkeypatch):
    from studio.providers import commons, wikipedia
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: [])
    monkeypatch.setattr(assets, "_shows_words", lambda path, said, caption: "Pilots" not in caption)
    p, wd = _long_film(store)
    assets.run(store, p)
    assert "P3" not in {s.get("picture") for s in jsonio.read(wd / "shots.json", {})["shots"]}


def test_a_photograph_never_returns_before_it_has_been_away_long_enough(store, monkeypatch):
    """The canal's plan showed one photograph again 24 s after it left (16 Nov 2026): returns were counted from start to
    start while it was planned, so a long first showing came back sooner than AWAY off screen."""
    from studio.production import scenes
    monkeypatch.setattr(assets, "_shows_words", lambda path, said, caption: True)
    shots = [{"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg", "caption": "c", "credit": "c", "start": 0, "end": 8, "overlays": []},
             {"kind": "title", "text": "Then", "start": 8, "end": 12, "overlays": []},
             {"kind": "picture", "picture": "P2", "image": "assets/picture_2.jpg", "caption": "c", "credit": "c", "start": 12, "end": 20, "overlays": []},
             {"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg", "caption": "c", "credit": "c", "start": 20, "end": 26, "overlays": [], "again": True},
             {"kind": "title", "text": "Later", "start": 26, "end": 8 + scenes.AWAY + 20, "overlays": []},
             {"kind": "picture", "picture": "P1", "image": "assets/picture_1.jpg", "caption": "c", "credit": "c", "start": 8 + scenes.AWAY + 20, "end": 8 + scenes.AWAY + 26, "overlays": [], "again": True}]
    from studio.providers import commons
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    p, wd = _film(store, shots, [])
    assets.run(store, p)
    got = []
    for s in jsonio.read(wd / "shots.json", {})["shots"]:
        if s["kind"] == "picture" and not (got and got[-1][0] == s["picture"] and s.get("again") and got[-1][2] == s["start"]):
            got.append([s["picture"], s["start"], s["end"]])
        elif got and s["kind"] == "picture":
            got[-1][2] = s["end"]  # its second look, straight after it: one showing
    got = [(x[0], x[1]) for x in got]
    assert got == [("P1", 0), ("P2", 12), ("P1", 8 + scenes.AWAY + 20)]


def test_a_hold_is_filled_with_drawings_of_the_directors_motifs_never_stock(store, monkeypatch):
    """The dollar's plan, its holds filled with the director's motifs, was a quarter stock video (16 Nov 2026), the look
    the owner turned down in the first film (9 Nov). The motifs are drawn in the channel's style instead."""
    from pathlib import Path
    from studio.production import scenes
    from studio.providers import commons, wikipedia
    monkeypatch.setattr(commons, "find_all", lambda search, portrait=False: [])
    monkeypatch.setattr(wikipedia, "lead_images", lambda title: [])
    monkeypatch.setattr(assets, "_footage", lambda *a, **k: pytest.fail("stock fetched"))
    monkeypatch.setattr(assets, "_style", lambda store: "ink and watercolour")
    monkeypatch.setattr(assets.drawing, "draw", lambda prompt, out, **k: Path(out).write_bytes(b"png") and 157)
    words = [{"word": w, "start": i * 1.0, "end": i * 1.0 + 0.9} for i, w in enumerate(["vault"] * 100)]
    shots = [{"kind": "document", "fact": "E1", "quote": "q", "source": "s", "start": 0, "end": 100, "overlays": []}]
    p, wd = _film(store, shots, words)
    jsonio.write(wd / "audio" / "words.json", {"words": words, "seconds": 100})
    jsonio.write(wd / "shots.json", {"seconds": 100, "shots": shots})
    jsonio.write(wd / "script.json", {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": " ".join(["vault"] * 100) + "."}]}]})
    jsonio.write(wd / "evidence.json", [])
    jsonio.write(wd / "pictures.json", [])
    jsonio.write(wd / "direction.json", {"motifs": ["gold vault", "bank vault door", "cash vault"]})
    monkeypatch.setattr(scenes, "AWAY", 0.0)
    assets.run(store, p)
    got = jsonio.read(wd / "shots.json", {})["shots"]
    assert not any(s["kind"] == "footage" for s in got)
    assert sum(s["end"] - s["start"] for s in got if s["kind"] == "drawing") > 0
