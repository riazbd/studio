import json

import pytest

from sf import script, story
from sf.script import Beat, Script
from sf.state import VideoStore


def words(n, start=0):
    return " ".join(f"w{i}" for i in range(start, start + n))


BIBLE = {"logline": "A dog waits.", "facts": ["He waited 9 years."], "theme": "loyalty", "era": "1930s Tokyo",
         "palette": "warm amber", "cast": {"hachi": {"desc": "a cream Akita dog", "label": "the dog"}},
         "locations": {"station": {"desc": "Shibuya station, 1930s, wooden gates"}}}
OUTLINE = {"cold_open": "He is still waiting.", "chapters": [{"title": "Arrival", "beats": ["a", "b"]}]}


def draft(prologue=60, chapter=450, chapters=3, epilogue=60):
    n = 0

    def take(k):
        nonlocal n
        n += k
        return words(k, n - k)
    return {"title": "The Dog Who Waited", "prologue": take(prologue),
            "chapters": [{"title": f"C{i}", "narration": take(chapter), "music": "soft piano"} for i in range(chapters)],
            "epilogue": take(epilogue), "host_music": "warm strings"}


def beats_for(prompt_text):
    narr = prompt_text.split("Narration:\n", 1)[1].split("\n\nCast", 1)[0].strip()
    toks = narr.split()
    prefix = prompt_text.split("Use beat ids ", 1)[1].split("01", 1)[0] if "Use beat ids " in prompt_text else "b"
    out = []
    for k in range(0, len(toks), 12):
        out.append({"id": f"{prefix}{k // 12 + 1:02d}", "words": " ".join(toks[k:k + 12]),
                    "cast": ["keeper"] if "Prologue" in prompt_text or "Epilogue" in prompt_text else ["hachi"],
                    "image": "HACHI sits at dusk", "motion": "his ears twitch, he stays sitting", "framing":
                    ["wide", "medium", "close"][k // 12 % 3], "animate": k % 36 == 0, "location": "station",
                    "camera": "parallax", "expression": "hachi: calm", "ambience": "station hum", "sfx": ""})
    return {"beats": out}


SCORES_OK = {"scores": {k: 9 for k in ("hook", "clarity", "emotion", "imagery", "pacing", "fidelity",
                                       "originality")}, "notes": []}
SCORES_LOW = {"scores": {**SCORES_OK["scores"], "hook": 6}, "notes": ["the cold open is slow"]}


@pytest.fixture
def room(fake_llm):
    def install(critic=(SCORES_OK,), **extra):
        seq = list(critic)
        return fake_llm(bible=BIBLE, outline=OUTLINE, script_long=draft(), revise=draft(),
                        critic=lambda p: seq.pop(0) if len(seq) > 1 else seq[0], beats=beats_for,
                        lint={"problems": []}, factcheck=lambda p: {"claims": []}, **extra)
    return install


STORY = {"title": "Hachiko", "summary": "A dog waits.", "true_story": False, "series": "legend", "sources": ""}


def test_critic_ok_needs_every_item_at_least_8():
    assert script.critic_ok(SCORES_OK["scores"])
    assert not script.critic_ok(SCORES_LOW["scores"])
    assert not script.critic_ok({})


def test_film_runs_the_writers_room(room):
    fake = room()
    sc = script.write(STORY, "long")
    assert [fake.count(t) for t in ("bible", "outline", "script_long", "critic", "revise")] == [1, 1, 1, 1, 0]
    assert sc.chapters[0] == "Prologue" and sc.chapters[-1] == "Epilogue" and len(sc.chapters) == 5
    assert sc.bible["theme"] == "loyalty" and sc.critic["hook"] == 9


def test_critic_revises_until_ok(room):
    fake = room(critic=(SCORES_LOW, SCORES_OK))
    sc = script.write(STORY, "long")
    assert fake.count("revise") == 1 and sc.critic["hook"] == 9


def test_critic_stops_after_two_rounds_keeps_best(room):
    worse = {"scores": {**SCORES_OK["scores"], "hook": 4, "pacing": 5}, "notes": ["x"]}
    fake = room(critic=(SCORES_LOW, worse, worse))
    sc = script.write(STORY, "long")
    assert fake.count("revise") == 2 and sc.critic["hook"] == 6  # the first draft was the best


def test_film_has_keeper_and_hill(room):
    room()
    sc = script.write(STORY, "long")
    assert "keeper" in sc.cast and "hill" in sc.locations and "station" in sc.locations
    assert any("keeper" in b.cast for b in sc.beats if b.chapter == 0)
    assert any("keeper" in b.cast for b in sc.beats if b.chapter == len(sc.chapters) - 1)


def test_unknown_camera_and_location_get_defaults():
    res = {"beats": [{"id": "b01", "words": "a b", "cast": [], "image": "x", "motion": "y", "camera": "dolly zoom",
                      "location": "moon"}]}
    b = script._beats_from(res, 0, locations={"station": {}})[0]
    assert b.camera == "parallax" and b.location == ""


def test_old_script_json_still_loads():
    d = {"title": "T", "kind": "short", "narration": "a b", "cast": {}, "music": "m",
         "beats": [{"id": "b01", "words": "a b", "cast": [], "image": "x", "motion": "y"}]}
    sc = Script.from_dict(json.loads(json.dumps(d)))
    assert sc.beats[0].camera == "parallax" and sc.locations == {}


def test_series_alternates(tmp_path, fake_llm, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    store.mark(v, "story", title="The Crane Wife", series="legend")
    monkeypatch.setattr(story, "outliers", lambda: [])
    monkeypatch.setattr(story, "wiki_extract", lambda t: "Balto was a sled dog. " * 40)
    seen = []
    idea = lambda t, true: {"title": t, "summary": "s", "true_story": true, "wikipedia": t if true else "",
                            "emotional": 8, "visual": 8, "long_fit": 8}  # noqa: E731
    fake_llm(story=lambda p: seen.append(p) or {"ideas": [idea("Momotaro", False), idea("Balto", True)]},
             same_story={"duplicates": []})
    got = story.pick("long", store)
    assert got["series"] == "true" and got["title"] == "Balto" and "TRUE" in seen[0]


def test_short_from_film_segment(fake_llm):
    beats = [Beat(id=f"c2b{i:02d}", words=words(15, i * 15), cast=["hachi"], image="x", motion="m", chapter=1,
                  location="station") for i in range(10)]
    film = Script(title="Hachiko", kind="long", narration=" ".join(b.words for b in beats),
                  cast={"hachi": {"desc": "a cream Akita dog", "label": "the dog"}, "keeper": script.KEEPER},
                  beats=beats, music=["host", "strings"], locations={"station": {"desc": "Shibuya"}, "hill": script.HILL})
    fake_llm(beats=beats_for, lint={"problems": []})
    sc = script.from_segment(film, 2, 8, teaser_of="film1")
    assert sc.kind == "short" and sc.narration == " ".join(b.words for b in beats[2:9])
    assert set(sc.cast) == {"hachi"} and set(sc.locations) == {"station"} and sc.music == "strings"
    assert sc.teaser_of == "film1" and all(len(b.words.split()) <= 12 for b in sc.beats)


def test_factcheck_chapter_labels_are_not_narrated(room):
    def fc(p):
        return {"claims": [], "chapters": [f"Chapter {i + 1}: " + words(90 if i in (0, 4) else 450, 10000 * i)
                                           for i in range(5)]}
    fake = room()
    fake.handlers["factcheck"] = fc
    sc = script.write({**STORY, "true_story": True, "sources": "x"}, "long")
    assert "Chapter" not in sc.narration and not any(b.words.startswith("Chapter") for b in sc.beats)


def test_beat_words_given_as_a_list_are_joined():
    res = {"beats": [{"id": "b01", "words": ["The", "grueling", "relay"], "cast": [], "image": "x", "motion": "y"}]}
    assert script._beats_from(res, 0)[0].words == "The grueling relay"
