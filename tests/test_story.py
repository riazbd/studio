from sf import story
from sf.config import Config
from sf.state import VideoStore


def cand(title, true=False, **kw):
    return {"title": title, "summary": "s", "true_story": true, "family": "loyal animals", "wikipedia": "",
            "emotional": 8, "visual": 8, "long_fit": 5, **kw}


def test_story_dedupe():
    made = ["The Dog Who Waited 10 Years (Hachiko)"]
    assert story.is_duplicate("Hachiko the loyal dog", made)
    assert not story.is_duplicate("The Crane Wife", made)


def test_pick_skips_made_stories(tmp_path, fake_llm, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = store.new("short")
    store.mark(v, "story", title="The Dog Who Waited 10 Years (Hachiko)")
    monkeypatch.setattr(story, "outliers", lambda: [])
    fake_llm(story={"ideas": [cand("Hachiko the loyal dog", emotional=10), cand("The Crane Wife")]},
             same_story={"duplicates": []})
    assert story.pick("short", store)["title"] == "The Crane Wife"


def test_llm_same_story_check_drops_paraphrase(tmp_path, fake_llm, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = store.new("short")
    store.mark(v, "story", title="The Dog Who Waited 10 Years (Hachiko)")
    monkeypatch.setattr(story, "outliers", lambda: [])
    fake_llm(story={"ideas": [cand("Shibuya's faithful Akita", emotional=10), cand("The Crane Wife")]},
             same_story={"duplicates": [0]})
    assert story.pick("short", store)["title"] == "The Crane Wife"


def test_pick_drops_true_story_without_source(tmp_path, fake_llm, monkeypatch):
    monkeypatch.setattr(story, "outliers", lambda: [])
    monkeypatch.setattr(story, "wiki_extract", lambda t: "" if t == "Nope" else "Balto was a sled dog.")
    fake_llm(story={"ideas": [cand("Fake hero", true=True, wikipedia="Nope", emotional=10),
                              cand("Balto", true=True, wikipedia="Balto")]},
             same_story={"duplicates": []})
    got = story.pick("short", VideoStore(tmp_path / "v"))
    assert got["title"] == "Balto" and "sled dog" in got["sources"] and got["teaser_of"] is None


def test_teaser_short_for_current_long(tmp_path, fake_llm, monkeypatch):
    store = VideoStore(tmp_path / "v")
    lv = store.new("long")
    store.mark(lv, "story", title="Balto", summary="The serum run.", true_story=True, sources="x")
    monkeypatch.setattr(story, "outliers", lambda: [])
    got = story.pick("short", store)
    assert got["teaser_of"] == lv.id and got["title"] == "Balto"
    sv = store.new("short")
    store.mark(sv, "story", **got)
    # the next Short is a normal story again (no two teasers in a row)
    fake_llm(story={"ideas": [cand("The Crane Wife")]}, same_story={"duplicates": []})
    assert story.pick("short", store)["teaser_of"] is None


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


def test_pick_accepts_a_bare_list_of_ideas(tmp_path, fake_llm, monkeypatch):
    monkeypatch.setattr(story, "outliers", lambda: [])
    fake_llm(story=[cand("The Crane Wife")], same_story={"duplicates": []})
    assert story.pick("short", VideoStore(tmp_path / "v"))["title"] == "The Crane Wife"
