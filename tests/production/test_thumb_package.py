from conftest import TOPIC

from studio.packaging import package
from studio.production import shots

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
    assert package.CHECKED in d and "AI voice" not in d
    assert got["title"] == SCRIPT["title"] and got["tags"] == ["Suez Canal"]


def test_too_few_chapters_are_left_out_because_youtube_would_ignore_them():
    assert "0:00" not in package.build(SCRIPT, CHAPTERS[:2], PACK, set(), {})["description"]


def test_a_long_title_is_cut_to_what_youtube_allows():
    long = {**SCRIPT, "title": "x" * 150}
    assert len(package.build(long, [], PACK, set(), {})["title"]) == 100


def test_the_shot_step_records_when_each_chapter_starts():
    assert shots.chapter_starts(SCRIPT, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]) == [{"title": "The Jam", "start": 0}, {"title": "The Debt", "start": 3}, {"title": "The Answer", "start": 4}]
