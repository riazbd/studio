"""Drawn scenes (16 Nov 2026): the owner turned down films stitched from stock footage and found pictures. A scene that is
not a chart, a map, a document or a real person is drawn in the channel's one style (style 2, ink and watercolour)."""
from pathlib import Path

import pytest

from studio.core import jsonio
from studio.core.errors import LLMError, QuotaExhausted
from studio.production import assets, kinds, scenes


def test_a_drawing_scene_says_what_it_shows_and_how_the_camera_moves():
    got = kinds.scene({"kind": "drawing", "shows": "a manager reading a long bill behind an empty buffet", "move": "left"}, [], "s", "said", "Ohio")
    assert got == {"kind": "drawing", "shows": "a manager reading a long bill behind an empty buffet", "move": "left", "place": "Ohio"}
    assert kinds.scene({"kind": "drawing", "shows": "a buffet", "move": "spin"}, [], "s", "said", "")["move"] == "push"
    assert kinds.scene({"kind": "drawing", "shows": ""}, [], "s", "said", "") is None
    assert kinds.scene({"kind": "drawing", "shows": "x" * (kinds.SHOWS + 1)}, [], "s", "said", "") is None


def test_the_planner_draws_and_no_longer_asks_for_stock_footage():
    assert "drawing" in kinds.PLANNED and "footage" not in kinds.PLANNED
    assert not any('"kind":"footage"' in x for x in scenes.PROMPT.splitlines())
    line = next(x for x in scenes.PROMPT.splitlines() if '"kind":"drawing"' in x)
    assert "never text" in line and "the film's own subject" in line


def test_a_drawing_is_pictured_never_labelled_by_the_planner():
    assert "drawing" in scenes.PICTURED


def _fill(photos=(), motifs=("empty buffet trays",)):
    script = {"chapters": [{"title": "One", "sentences": [{"text": "Buffets slowly closed across the country.", "sources": []}]}]}
    words = [{"word": w, "start": i * .4, "end": i * .4 + .3} for i, w in enumerate(["Buffets", "slowly", "closed", "across", "the", "country."])]
    return scenes.filler(script, [], words, 3.0, list(photos), list(motifs))


def test_a_long_hold_with_nothing_else_to_show_gets_a_drawing_of_a_motif():
    got = _fill()(0.5, 2.5, [])
    assert got == {"kind": "drawing", "shows": "empty buffet trays", "move": got["move"]} and got["move"] in kinds.MOVES


def test_with_no_motifs_the_hold_is_drawn_from_the_words_said_then():
    got = _fill(motifs=())(0.5, 2.5, [])
    assert got["kind"] == "drawing" and "Buffets slowly closed" in got["shows"]


class Ch:
    drawing = "ink and watercolour"
    name = "C"


def _plan(store, shots):
    from conftest import TOPIC
    p = store.create("a-film", {**TOPIC, "name": "Buffet"}, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"place": "Ohio", "shots": shots})
    return p, wd


def test_assets_draw_a_drawing_in_the_channels_style(store, monkeypatch):
    asked = []

    def draw(prompt, out, **k):
        asked.append(prompt)
        Path(out).write_bytes(b"png")
        return 157
    monkeypatch.setattr(assets.drawing, "draw", draw)
    monkeypatch.setattr(assets, "_style", lambda store: Ch.drawing)
    p, wd = _plan(store, [{"kind": "drawing", "shows": "an empty buffet", "move": "push", "place": "Ohio", "start": 0, "end": 5, "overlays": []}])
    got = assets.run(store, p)
    shot = jsonio.read(wd / "shots.json", {})["shots"][0]
    assert got["drawings"] == 1 and shot["image"].startswith("assets/drawing_") and (wd / shot["image"]).exists()
    assert "an empty buffet" in asked[0] and "ink and watercolour" in asked[0] and "No text" in asked[0] and "Ohio" in asked[0]


def test_a_drawing_already_made_is_never_drawn_again(store, monkeypatch):
    monkeypatch.setattr(assets.drawing, "draw", lambda *a, **k: pytest.fail("drawn twice"))
    monkeypatch.setattr(assets, "_style", lambda store: Ch.drawing)
    p, wd = _plan(store, [{"kind": "drawing", "shows": "x", "image": "assets/drawing_000.png", "start": 0, "end": 5, "overlays": []}])
    (wd / "assets").mkdir()
    (wd / "assets" / "drawing_000.png").write_bytes(b"png")
    assets.run(store, p)


def test_no_allowance_left_waits_for_tomorrow_with_the_drawings_so_far_kept(store, monkeypatch):
    calls = []

    def draw(prompt, out, **k):
        calls.append(prompt)
        if len(calls) > 1:
            raise QuotaExhausted("spent")
        Path(out).write_bytes(b"png")
        return 157
    monkeypatch.setattr(assets.drawing, "draw", draw)
    monkeypatch.setattr(assets, "_style", lambda store: Ch.drawing)
    shots = [{"kind": "drawing", "shows": f"scene {i}", "move": "push", "start": i * 5, "end": i * 5 + 5, "overlays": []} for i in range(2)]
    p, wd = _plan(store, shots)
    with pytest.raises(QuotaExhausted):
        assets.run(store, p)
    assert jsonio.read(wd / "shots.json", {})["shots"][0].get("image")


def test_a_drawing_the_model_cannot_make_gives_its_time_to_its_neighbours(store, monkeypatch):
    def draw(prompt, out, **k):
        raise LLMError("refused")
    monkeypatch.setattr(assets.drawing, "draw", draw)
    monkeypatch.setattr(assets, "_style", lambda store: Ch.drawing)
    shots = [{"kind": "title", "text": "Why?", "start": 0, "end": 4, "overlays": []},
             {"kind": "drawing", "shows": "x", "move": "push", "start": 4, "end": 9, "overlays": []}]
    p, wd = _plan(store, shots)
    assets.run(store, p)
    kept = [s for s in jsonio.read(wd / "shots.json", {})["shots"] if not s.get("gone")]
    assert all(s["kind"] != "drawing" for s in kept)


def test_the_reel_shows_a_drawing_ungraded_under_a_moving_camera():
    page = (Path(assets.__file__).parent / "page" / "reel.html").read_text(encoding="utf-8")
    assert "KINDS.drawing=" in page


def test_once_cloudflare_is_spent_the_films_other_drawings_go_to_kaggle_in_one_run(store, monkeypatch):
    calls, sent = [], []

    def draw(prompt, out, **k):
        calls.append(prompt)
        if len(calls) > 1:
            raise QuotaExhausted("spent")
        Path(out).write_bytes(b"png")
        return 157

    def make(folder, asks):
        sent.append([a["prompt"] for a in asks])
        for a in asks:
            (Path(folder) / f"{a['name']}.png").write_bytes(b"png")
    monkeypatch.setattr(assets.drawing, "draw", draw)
    monkeypatch.setattr(assets.kaggle, "make", make)
    monkeypatch.setattr(assets, "_style", lambda store: Ch.drawing)
    shots = [{"kind": "drawing", "shows": f"scene {i}", "move": "push", "start": i * 5, "end": i * 5 + 5, "overlays": []} for i in range(4)]
    p, wd = _plan(store, shots)
    got = assets.run(store, p)
    assert len(calls) == 2 and len(sent) == 1 and len(sent[0]) == 3  # one Kaggle run for the three Cloudflare could not draw
    assert got["drawings"] == 4
