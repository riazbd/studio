import json
from pathlib import Path

from sf import producer, review, script
from sf.script import Beat, Script
from sf.state import VideoStore


def beat(kind, animate=True, i=0):
    return {"id": f"b{i:02d}", "words": "a b c d", "cast": ["x"], "image": "X stands", "motion": "m",
            "animate": animate, "motion_kind": kind}


def test_only_safe_motion_is_animated():
    got = script._beats_from({"beats": [beat("fx", i=1), beat("subtle", i=2), beat("action", i=3),
                                        beat("", i=4), beat("fx", animate=False, i=5)]}, 0)
    assert [b.animate for b in got] == [True, True, False, False, False]
    assert got[2].motion_kind == "action" and got[3].motion_kind == "action"  # unknown counts as action


def test_balance_never_forces_animation():
    beats = [Beat(id=f"b{i}", words="a b c", cast=[], image="x", motion="m", animate=False) for i in range(20)]
    script._balance_animate(beats)
    assert not any(b.animate for b in beats)


def test_bad_clips_become_stills_without_a_rerender(rt, tmp_path, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    beats = [Beat(id=f"b{i}", words="a b c", cast=[], image="x", motion="snow falls", animate=i < 2,
                  motion_kind="fx" if i < 2 else "action", camera="parallax") for i in range(3)]
    sc = Script(title="T", kind="long", narration="a b c " * 3, cast={}, beats=beats)
    (store.workdir(v) / "script.json").write_text(json.dumps(sc.to_dict()))
    store.mark(v, "keys", files={b.id: str(tmp_path / f"{b.id}.png") for b in beats})
    store.mark(v, "voice", seconds=9.0, windows=[(0, 3), (3, 6), (6, 9)])
    calls = []
    monkeypatch.setattr("sf.render_local.upload_files", lambda vid, files: None)
    monkeypatch.setattr("sf.render_local.motion", lambda vid, tasks, kind, stills: calls.append(
        [t["output_filename"] for t in tasks]) or {"done": [t["output_filename"] for t in tasks]})
    monkeypatch.setattr("sf.render_local.download", lambda vid, rel, dest: Path(dest))
    removed = []
    monkeypatch.setattr("sf.render_local.remove", lambda vid, rel: removed.append(rel))
    monkeypatch.setattr("sf.render_local.depth", lambda vid, keys: {"done": [k[:-4] for k in keys]})
    monkeypatch.setattr(review, "clip_check", lambda path, intent: {"score": 3 if "b1" in str(path) else 9,
                                                                    "problems": ["face melts"]})
    res = producer.step_motion(store, v)
    assert calls == [["b0", "b1"]]  # one render, no second pass for the bad clip
    assert res["clips"] == ["b0"] and res["stills"] == ["b1"] and "clips/b1.mp4" in removed
    assert set(res["depth"]) == {"b1", "b2"}


def test_redo_checks_rerendered_clips(rt, tmp_path, monkeypatch):
    store = VideoStore(tmp_path / "v")
    v = store.new("long")
    beats = [Beat(id="b0", words="a b c", cast=[], image="x", motion="snow falls", animate=True, motion_kind="fx",
                  camera="parallax")]
    sc = Script(title="T", kind="long", narration="a b c", cast={}, beats=beats)
    (store.workdir(v) / "script.json").write_text(json.dumps(sc.to_dict()))
    store.mark(v, "cast", refs={}, locations={})
    store.mark(v, "keys", files={"b0": str(tmp_path / "b0.png")})
    store.mark(v, "voice", seconds=3.0, windows=[(0, 3)])
    monkeypatch.setattr("sf.keys.make", lambda *a, **k: {"b0": tmp_path / "b0_new.png"})
    for name in ("upload_files", "cut"):
        monkeypatch.setattr(f"sf.render_local.{name}", lambda *a, **k: {})
    removed, depth = [], []
    monkeypatch.setattr("sf.render_local.remove", lambda vid, rel: removed.append(rel))
    monkeypatch.setattr("sf.render_local.motion", lambda vid, tasks, kind, stills: {"done": ["b0"]})
    monkeypatch.setattr("sf.render_local.download", lambda vid, rel, dest: Path(dest))
    monkeypatch.setattr("sf.render_local.depth", lambda vid, keys: depth.extend(keys) or {"done": keys})
    monkeypatch.setattr(review, "clip_check", lambda path, intent: {"score": 2})
    producer._redo(store, v, ["b0"])
    assert removed.count("clips/b0.mp4") == 2 and depth == ["b0.png"]  # dropped, then shown as a parallax still
