import json

import pytest

from sf import llm, story
from sf.config import Config
from sf.script import Beat, Script
from sf.state import VideoStore

LONG_SOURCE = "Balto was a sled dog who led the final leg of the 1925 serum run to Nome. " * 6


def cand(title, true=False, **kw):
    return {"title": title, "summary": "s", "true_story": true, "family": "loyal animals", "wikipedia": "",
            "emotional": 8, "visual": 8, "long_fit": 5, **kw}


@pytest.fixture
def no_series(monkeypatch):
    monkeypatch.setattr(story, "next_series", lambda store: "")
    monkeypatch.setattr(story, "outliers", lambda: [])


def test_story_dedupe():
    made = ["The Dog Who Waited 10 Years (Hachiko)"]
    assert story.is_duplicate("Hachiko the loyal dog", made)
    assert not story.is_duplicate("The Crane Wife", made)


def test_pick_skips_made_stories(tmp_path, fake_llm, no_series):
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    store.mark(v, "story", title="The Dog Who Waited 10 Years (Hachiko)")
    fake_llm(story={"ideas": [cand("Hachiko the loyal dog", emotional=10), cand("The Crane Wife")]},
             same_story={"duplicates": []})
    assert story.pick("long", store)["title"] == "The Crane Wife"


def test_llm_same_story_check_drops_paraphrase(tmp_path, fake_llm, no_series):
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    store.mark(v, "story", title="The Dog Who Waited 10 Years (Hachiko)")
    fake_llm(story={"ideas": [cand("Shibuya's faithful Akita", emotional=10), cand("The Crane Wife")]},
             same_story={"duplicates": [0]})
    assert story.pick("long", store)["title"] == "The Crane Wife"


def test_pick_drops_true_story_without_source(tmp_path, fake_llm, no_series, monkeypatch):
    monkeypatch.setattr(story, "wiki_extract", lambda t: "" if t == "Nope" else LONG_SOURCE)
    fake_llm(story={"ideas": [cand("Fake hero", true=True, wikipedia="Nope", emotional=10),
                              cand("Balto", true=True, wikipedia="Balto")]},
             same_story={"duplicates": []})
    got = story.pick("long", VideoStore(tmp_path / "v"))
    assert got["title"] == "Balto" and "sled dog" in got["sources"] and got["teaser_of"] is None


def test_pick_accepts_a_bare_list_of_ideas(tmp_path, fake_llm, no_series):
    fake_llm(story=[cand("The Crane Wife")], same_story={"duplicates": []})
    assert story.pick("long", VideoStore(tmp_path / "v"))["title"] == "The Crane Wife"


def test_outliers_cached_daily(rt, monkeypatch):
    calls = []

    class R:
        status_code = 200

        def json(self):
            return {"items": [{"snippet": {"title": "The Loyal Fox | Anime Story"}}]}

    def fake_get(url, params=None, timeout=None, headers=None):
        calls.append(params["q"])
        return R()

    rt.set(cfg=Config(youtube_key="k", data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    monkeypatch.setattr(story.requests, "get", fake_get)
    first = story.outliers()
    n = len(calls)
    assert "The Loyal Fox | Anime Story" in first and n >= 1
    assert story.outliers() == first and len(calls) == n


# ---------- Shorts cut from a film ----------

def words(n, start):
    return " ".join(f"w{i}" for i in range(start, start + n))


def film_store(tmp_path, chapters=(2, 6, 6, 2), per_beat=15):
    """A film with a 2-beat prologue, two 6-beat chapters and a 2-beat epilogue."""
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    beats, k = [], 0
    for c, n in enumerate(chapters):
        for i in range(n):
            beats.append(Beat(id=f"c{c + 1}b{i + 1:02d}", words=words(per_beat, k), cast=[], image="x", motion="m",
                              chapter=c))
            k += per_beat
    sc = Script(title="Balto", kind="long", narration=" ".join(b.words for b in beats), cast={}, beats=beats,
                chapters=["Prologue", "The Run", "Nome", "Epilogue"], true_story=True)
    (store.workdir(v) / "script.json").write_text(json.dumps(sc.to_dict()))
    store.mark(v, "story", title="Balto", series="true")
    store.mark(v, "script", title="Balto")
    return store, v


def test_segment_excludes_prologue_epilogue(tmp_path, fake_llm):
    store, film = film_store(tmp_path)
    fake_llm(segment={"start": 0, "end": 7, "hook": "x"})  # asks for the prologue: rejected, fallback used
    seg = story.segment_short(store)
    i, j = seg["segment"]
    assert seg["teaser_of"] == film.id and 2 <= i <= j <= 13
    assert 90 <= 15 * (j - i + 1) <= 130


def test_llm_segment_is_used_when_valid(tmp_path, fake_llm):
    store, _ = film_store(tmp_path)
    fake_llm(segment={"start": 8, "end": 13, "hook": "The storm hit at midnight."})
    seg = story.segment_short(store)
    assert seg["segment"] == [8, 13]
    assert seg["summary"] == "The storm hit at midnight."


def test_second_segment_does_not_overlap(tmp_path, fake_llm):
    store, film = film_store(tmp_path, chapters=(2, 8, 8, 2))
    sv = store.new("short")
    store.mark(sv, "story", title="Balto", teaser_of=film.id, segment=[2, 8])
    fake_llm(segment={"start": 4, "end": 10, "hook": "x"})  # overlaps the first Short: fallback
    i, j = story.segment_short(store)["segment"]
    assert i > 8 or j < 2


def test_short_pick_needs_a_film(tmp_path, fake_llm):
    with pytest.raises(llm.LLMError, match="film"):
        story.pick("short", VideoStore(tmp_path / "v"))
