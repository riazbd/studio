from conftest import TOPIC
from PIL import Image, ImageFont

from studio.core import jsonio
from studio.packaging import package
from studio.production import shots, thumb
from studio.providers import llm

SCRIPT = {"title": "Why One Ditch Rules Trade", "chapters": [
    {"title": "The Jam", "sentences": [{"text": "One ship stopped everything.", "sources": ["E1"]}, {"text": "Nobody saw it coming.", "sources": []}, {"text": "So why?", "sources": []}]},
    {"title": "The Debt", "sentences": [{"text": "It began with a loan.", "sources": ["E2"]}]},
    {"title": "The Answer", "sentences": [{"text": "It never ended.", "sources": []}]}]}
PACK = [{"id": "E1", "quote": "q", "url": "https://a.org/1", "source": "A report"}, {"id": "E2", "quote": "q", "url": "https://b.org/2", "source": "B news"}, {"id": "E3", "quote": "q", "url": "https://c.org/3", "source": "Unused"}]
CHAPTERS = [{"title": "The Jam", "start": 0}, {"title": "The Debt", "start": 75.4}, {"title": "The Answer", "start": 3700}]


def test_the_description_opens_with_the_script_and_lists_only_sources_really_used():
    got = package.build(SCRIPT, CHAPTERS, PACK, {"E1", "E2"}, {"name": "Suez Canal"})
    d = got["description"]
    assert d.startswith("One ship stopped everything. Nobody saw it coming.")
    assert "0:00 The Jam\n1:15 The Debt\n1:01:40 The Answer" in d
    assert "A report: https://a.org/1" in d and "B news: https://b.org/2" in d and "Unused" not in d
    assert package.DISCLOSURE in d
    assert got["title"] == SCRIPT["title"] and got["tags"] == ["Suez Canal"]


def test_too_few_chapters_are_left_out_because_youtube_would_ignore_them():
    assert "0:00" not in package.build(SCRIPT, CHAPTERS[:2], PACK, set(), {})["description"]


def test_a_long_title_is_cut_to_what_youtube_allows():
    long = {**SCRIPT, "title": "x" * 150}
    assert len(package.build(long, [], PACK, set(), {})["title"]) == 100


def test_the_shot_step_records_when_each_chapter_starts():
    assert shots.chapter_starts(SCRIPT, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]) == [{"title": "The Jam", "start": 0}, {"title": "The Debt", "start": 3}, {"title": "The Answer", "start": 4}]


def test_thumbnail_words_wrap_inside_the_width():
    font = ImageFont.truetype(str(thumb.FONT), 100)
    assert all(font.getlength(r) <= 900 for r in thumb.lines("ONE DITCH HOLDS ALL WORLD TRADE", font, 900))


def test_the_thumbnail_is_the_right_size_and_uses_the_films_picture(store, monkeypatch):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "assets").mkdir()
    Image.new("RGB", (3000, 2000), "#ff0000").save(wd / "assets" / "plate.jpg")
    jsonio.write(wd / "shots.json", {"seconds": 5, "shots": [{"kind": "question", "text": "x"}, {"kind": "map", "plate": "assets/plate.jpg"}]})
    jsonio.write(wd / "script.json", SCRIPT)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"words": "ONE ship stopped THE WORLD and then more words here"})
    assert thumb.run(store, p)["words"] == "ONE SHIP STOPPED THE WORLD AND"
    im = Image.open(wd / "thumb.jpg")
    assert im.size == (1280, 720)
    assert im.getpixel((1270, 360))[0] > 200  # the film's picture shows on the right


def test_with_no_picture_the_thumbnail_still_gets_made(store, monkeypatch):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"seconds": 5, "shots": []})
    jsonio.write(wd / "script.json", SCRIPT)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {})
    assert thumb.run(store, p)["words"] == SCRIPT["title"].upper()
    assert (wd / "thumb.jpg").exists()
