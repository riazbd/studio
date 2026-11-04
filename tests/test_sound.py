import json

import numpy as np
import soundfile as sf

from sf import cutter, producer, sound

SR = 16000


def tone(seconds, amp=0.5, f=440):
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * f * t)).astype(np.float32)


def test_duck_lowers_under_speech():
    voice = np.concatenate([np.zeros(SR), tone(1.0), np.zeros(2 * SR)])
    g = cutter.duck(voice, SR, depth=0.55)
    assert g[int(0.2 * SR)] > 0.98                      # silence before speech: full level
    assert abs(g[int(1.6 * SR)] - 0.45) < 0.05          # under speech
    assert g[int(3.5 * SR)] > 0.95                      # released after speech


def test_bed_leads_scene_by_half_second(tmp_path):
    lib = tmp_path / "sfx" / "lib"
    lib.mkdir(parents=True)
    sf.write(str(lib / "rain.ogg"), np.stack([tone(6.0, 0.3, 200)] * 2, axis=1), SR)
    (tmp_path / "sound.json").write_text(json.dumps({"beds": [{"file": "lib/rain.ogg", "start": 2.0, "end": 5.0}],
                                                     "spots": []}))
    voice = np.zeros(6 * SR, np.float32)
    mix = cutter.mix_audio(tmp_path, voice, SR, {"beats": []}, "long", [], 6.0, sfx_root=tmp_path / "sfx")
    first = np.argmax(np.abs(mix) > 1e-4) / SR
    assert 1.4 < first < 1.7 and np.abs(mix[int(5.8 * SR):]).max() < 1e-3


def test_missing_sound_json_mixes_like_before(tmp_path):
    voice = tone(1.0)
    mix = cutter.mix_audio(tmp_path, voice, SR, {"beats": []}, "short", [], 1.5)
    assert np.allclose(mix[:SR], voice / np.abs(voice).max() * 0.9, atol=1e-6) and not mix[SR + 10:].any()


def test_scenes_group_beats_by_location():
    beats = [{"id": "b1", "location": "station", "ambience": "busy station"},
             {"id": "b2", "location": "station", "ambience": ""},
             {"id": "b3", "location": "home", "ambience": "quiet room with a clock"}]
    windows = [(0.0, 4.0), (4.0, 9.0), (9.0, 12.0)]
    scenes = sound.scenes(beats, windows)
    assert [(s["start"], s["end"], s["cue"]) for s in scenes] == [(0.0, 9.0, "busy station"),
                                                                  (9.0, 12.0, "quiet room with a clock")]


def test_plan_falls_back_to_best_match_without_llm(fake_llm):
    index = [{"file": "lib/st.ogg", "tags": ["ambience", "train", "station"], "dur": 60},
             {"file": "lib/wh.ogg", "tags": ["train", "whistle"], "dur": 3}]
    beats = [{"id": "b1", "location": "station", "ambience": "train station", "sfx": "a train whistle"}]
    fake_llm(sound=lambda p: (_ for _ in ()).throw(ValueError("down")))
    plan = sound.plan(beats, [(1.0, 5.0)], index)
    assert plan["beds"] == [{"file": "lib/st.ogg", "start": 1.0, "end": 5.0}]
    assert plan["spots"] == [{"file": "lib/wh.ogg", "at": 1.3}]


def test_step_sound_skips_shorts(rt, tmp_path):
    from sf.state import VideoStore
    store = VideoStore(tmp_path / "v")
    v = store.new("short")
    assert producer.step_sound(store, v) == {"skipped": "short"}
