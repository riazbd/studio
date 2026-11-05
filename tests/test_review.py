import pytest

from sf import producer, review
from sf.state import VideoStore

WINDOWS = [(0.0, 5.0), (5.0, 10.0), (10.0, 15.0)]


@pytest.mark.parametrize("text,sec", [("1:02", 62), ("00:01:05", 65), ("75", 75), ("0:07.5", 7.5), ("x", None)])
def test_parse_ts(text, sec):
    assert review.parse_ts(text) == sec


def test_beats_at_maps_timestamps():
    probs = [{"start": "00:09", "end": "00:11", "severity": "high", "issue": "dog changes breed"}]
    assert review.beats_at(probs, WINDOWS, lead=2.5, story=15.0) == ["b2"]


def test_beats_at_ignores_bumper_end_and_low_severity():
    probs = [{"start": "00:01", "severity": "high"}, {"start": "00:20", "severity": "high"},
             {"start": "00:04", "severity": "low"}, {"start": "00:14", "end": "00:16", "severity": "medium"}]
    ids = review.beats_at(probs, WINDOWS, lead=2.5, story=15.0, ids=["b1", "b2", "b3"])
    assert ids == ["b3"]


def film(store):
    v = store.new("long")
    store.mark(v, "voice", seconds=14.4, windows=WINDOWS)
    store.mark(v, "cut", seconds=37.5, lead=2.5, story=15.0)
    (store.workdir(v) / "final.mp4").write_bytes(b"x")
    return v


GOOD = {"scores": {"story": 8, "visuals": 8, "consistency": 8, "audio": 8, "pacing": 8}, "problems": []}


def test_review_redo_once(rt, tmp_path, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = film(store)
    seq = [{"scores": {**GOOD["scores"], "visuals": 6}, "problems": [{"start": "0:09", "severity": "high",
                                                                     "issue": "two dogs"}]}, GOOD]
    monkeypatch.setattr(review, "watch", lambda path, text, fps=None: seq.pop(0))
    monkeypatch.setattr(review, "auto_checks", lambda path, *a: {"black": [], "freeze": []})
    redone = []
    monkeypatch.setattr(producer, "_redo", lambda store, v, ids: redone.append(ids))
    monkeypatch.setattr(producer, "_beat_ids", lambda store, v: ["b1", "b2", "b3"])
    monkeypatch.setattr("sf.render_local.cleanup", lambda vid: None)
    res = producer.step_review(store, v)
    assert redone == [["b2"]] and res["scores"]["visuals"] == 8 and res["first"]["visuals"] == 6


def test_review_rejects_low_scores(rt, tmp_path, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = film(store)
    monkeypatch.setattr(review, "watch", lambda path, text, fps=None: {"scores": {**GOOD["scores"], "story": 4}, "problems": []})
    monkeypatch.setattr(review, "auto_checks", lambda path, *a: {"black": [], "freeze": []})
    monkeypatch.setattr(producer, "_beat_ids", lambda store, v: ["b1", "b2", "b3"])
    monkeypatch.setattr("sf.render_local.cleanup", lambda vid: None)
    with pytest.raises(review.Rejected):
        producer.step_review(store, v)


def test_review_unavailable_does_not_block(rt, tmp_path, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = film(store)

    def down(path, text, fps=None):
        raise review.LLMError("gemini down")
    monkeypatch.setattr(review, "watch", down)
    monkeypatch.setattr(review, "auto_checks", lambda path, *a: {"black": [], "freeze": []})
    monkeypatch.setattr(producer, "_beat_ids", lambda store, v: ["b1", "b2", "b3"])
    monkeypatch.setattr("sf.render_local.cleanup", lambda vid: None)
    assert producer.step_review(store, v)["skipped"].startswith("review unavailable")


def test_auto_checks_without_ffmpeg_do_not_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(review, "_ffmpeg", lambda: None)
    assert review.auto_checks(tmp_path / "x.mp4") == {"black": [], "freeze": [], "skipped": "no ffmpeg"}
