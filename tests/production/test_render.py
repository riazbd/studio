import wave

import pytest
from conftest import TOPIC
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.production import render

PACK = [{"id": "E1", "quote": "Weekly transits have fallen by 67%, and costs rose.", "url": "https://un.org/x", "source": "UN report"},
        {"id": "E2", "quote": "In 2024 revenue was $3.99 billion.", "url": "https://a.org/y", "source": "Ahram"}]


def test_a_film_is_drawn_in_chunks_that_cover_every_frame_once():
    assert render.chunks(4000, 1800) == [(0, 1800), (1800, 3600), (3600, 4000)]
    assert render.frames(10.0) == 324


def test_the_page_gets_each_facts_own_words_and_source():
    plan = {"seconds": 5.0, "shots": [{"kind": "document", "fact": "E1", "mark": "fallen by 67%", "start": 0, "end": 2},
                                      {"kind": "stat", "number": "67%", "fact": "E1", "start": 2, "end": 3},
                                      {"kind": "chart", "title": "T", "unit": "$B", "bars": [{"label": "2024", "value": 3.99, "fact": "E2"}], "start": 3, "end": 5}]}
    got = render.film_data(plan, PACK)["shots"]
    assert got[0]["quote"] == PACK[0]["quote"] and got[0]["source"] == "UN report" and got[0]["url"] == "https://un.org/x"
    assert got[1]["source"] == "UN report" and got[2]["source"] == "Ahram"


def test_a_chunk_already_drawn_is_not_drawn_again(store, monkeypatch):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"seconds": 60.0, "shots": []})
    jsonio.write(wd / "evidence.json", PACK)
    (wd / "audio").mkdir()
    (wd / "audio" / "voice.wav").write_bytes(b"x")
    (wd / "render").mkdir()
    (wd / "render" / "0000000.mp4").write_bytes(b"done")
    drawn = []
    monkeypatch.setattr(render, "_draw", lambda page, a, b, out: (drawn.append(a), out.write_bytes(b"new")))
    monkeypatch.setattr(render, "assemble", lambda wd, parts, voice, out: out.write_bytes(b"film"))
    assert render.run(store, p)["chunks"] == 2
    assert drawn == [1800]


def test_with_nothing_to_draw_the_film_holds(store):
    p = store.create("a-film", TOPIC, "T")
    with pytest.raises(CheckFailed):
        render.run(store, p)


def test_every_kind_of_shot_draws_without_a_page_error(store, tmp_path):
    pytest.importorskip("playwright")
    pytest.importorskip("imageio_ffmpeg")
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "assets").mkdir()
    Image.new("RGB", (2048, 2048), "#223344").save(wd / "assets" / "plate.jpg")
    Image.new("RGB", (1600, 900), "#884422").save(wd / "assets" / "photo.jpg")
    (wd / "assets" / "clip").mkdir()
    for n in (1, 2):
        Image.new("RGB", (1920, 1080), "#114455").save(wd / "assets" / "clip" / f"{n:05d}.jpg")
    view = {"z": 5, "cx": 19.0, "cy": 13.0, "s0": .9, "s1": .96, "x0": 15, "y0": 9, "x1": 22, "y1": 16}
    shots = [
        {"kind": "map", "plate": "assets/plate.jpg", "view": view, "credit": "NASA", "chip": "Here", "labels": [{"name": "Suez", "lon": 32.5, "lat": 30.0}, {"name": "Aden", "lon": 45.0, "lat": 12.8}], "route_line": [[32.5, 30.0], [45.0, 12.8]], "start": 0, "end": .4},
        {"kind": "chart", "title": "Revenue", "unit": "$B", "bars": [{"label": "2023", "value": 10.25, "fact": "E2"}, {"label": "2024", "value": 3.99, "fact": "E2"}], "start": .4, "end": .8},
        {"kind": "document", "fact": "E1", "mark": "fallen by 67%", "start": .8, "end": 1.2},
        {"kind": "stat", "number": "67%", "label": "fewer crossings", "fact": "E1", "start": 1.2, "end": 1.6},
        {"kind": "question", "text": "So what happened?", "start": 1.6, "end": 2.0},
        {"kind": "photo", "image": "assets/photo.jpg", "caption": "1869", "credit": "Someone / CC BY", "start": 2.0, "end": 2.2},
        {"kind": "title", "text": "A title", "start": 2.2, "end": 2.3},
        {"kind": "footage", "clip": "assets/clip", "clip_frames": 2, "start": 2.3, "end": 2.4}]
    jsonio.write(wd / "shots.json", {"seconds": 2.4, "shots": shots})
    jsonio.write(wd / "evidence.json", PACK)
    (wd / "audio").mkdir()
    with wave.open(str(wd / "audio" / "voice.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"\x00\x10" * 24000 * 3)
    assert render.run(store, p)["frames"] == 96
    assert (wd / "final.mp4").stat().st_size > 1000
    assert not (wd / "assets" / "clip").exists()  # clip frames are gigabytes; the film has them now
