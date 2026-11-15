"""The film's music, effects and loudness (research, 9 Nov 2026): the first film had a voice and nothing else."""
import math
import wave

import numpy as np
import pytest

from studio.core import jsonio
from studio.production import sound

TAGS = {"a.mp3": {"mood": "tense", "fits": True, "lufs": -12.0}, "b.mp3": {"mood": "dark", "fits": True, "lufs": -14.0},
        "c.mp3": {"mood": "hopeful", "fits": True, "lufs": -15.0}, "d.mp3": {"mood": "upbeat", "fits": False, "lufs": -10.0},
        "e.mp3": {"mood": "calm", "fits": True, "lufs": -18.0}}


def test_the_music_opens_tense_closes_hopeful_and_never_repeats_in_one_film():
    got = sound.beds([{"start": 0}, {"start": 60}, {"start": 150}], 240, TAGS, {})
    assert [b["file"] for b in got] == ["a.mp3", "b.mp3", "c.mp3"]
    assert [(b["start"], b["end"]) for b in got] == [(0, 60), (60, 150), (150, 240)]


def test_a_track_that_does_not_fit_a_documentary_is_never_chosen():
    assert all(b["file"] != "d.mp3" for b in sound.beds([{"start": 0}, {"start": 30}, {"start": 60}, {"start": 90}], 120, TAGS, {}))


def test_the_least_used_track_of_a_mood_is_chosen_first():
    tags = {"a.mp3": TAGS["a.mp3"], "a2.mp3": {**TAGS["a.mp3"]}}
    assert sound.beds([{"start": 0}], 60, tags, {"a.mp3": 3})[0]["file"] == "a2.mp3"


def test_a_chapter_too_short_for_its_own_music_keeps_the_music_playing():
    got = sound.beds([{"start": 0}, {"start": 5}, {"start": 40}], 45, TAGS, {})
    assert [(b["start"], b["end"]) for b in got] == [(0, 40), (40, 45)] or [(b["start"], b["end"]) for b in got] == [(0, 45)]


def test_no_fitting_music_means_no_music_not_a_stopped_film():
    assert sound.beds([{"start": 0}], 60, {"d.mp3": TAGS["d.mp3"]}, {}) == []


def test_effects_follow_what_arrives_on_screen_and_hard_cuts_stay_silent():
    shots = [{"kind": "portrait", "start": 0, "end": 4, "overlays": [{"type": "label", "at": 1.0}]},
             {"kind": "map", "start": 4, "end": 8, "overlays": [{"type": "chart", "at": 5.0, "bars": [{}, {}, {}]}]},
             {"kind": "archive", "start": 8, "end": 12, "dissolve": True, "overlays": [{"type": "headline", "at": 9.0}, {"type": "counter", "at": 10.0}]}]
    got = sound.cues(shots)
    names = [n for _, n in got]
    assert (1.0, "pop") in got and (4.05, "whoosh") in got and [t for t, n in got if n == "thock"] == [5.0, 6.0, 7.0]
    assert (6.75, "swell") in got and (9.0, "swish") in got and names.count("tick") == 8
    assert not any(abs(t - 8) < .01 for t, _ in got)


def test_every_effect_stays_far_under_the_voice():
    for name, x in sound.kit().items():
        assert 20 * math.log10(np.max(np.abs(x))) <= -24.9, name


def _tone(path, seconds, freq, amp):
    t = np.arange(int(seconds * sound.RATE)) / sound.RATE
    x = (np.sin(2 * np.pi * freq * t) * amp * (np.sin(2 * np.pi * 1.3 * t) > -.3)).astype(np.float32)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sound.RATE)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def test_the_mix_lands_on_youtubes_loudness_with_music_under_the_voice(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    lib = tmp_path / "music"
    lib.mkdir()
    _tone(lib / "bed.wav", 20, 220, .5)
    (lib / "bed.mp3").write_bytes((lib / "bed.wav").read_bytes())  # ffmpeg reads by content, not by name
    jsonio.write(lib / "tags.json", {"bed.mp3": {"mood": "tense", "fits": True, "lufs": sound.measure(lib / "bed.wav")["lufs"]}})
    monkeypatch.setattr(sound, "library", lambda slug: lib)
    wd = tmp_path / "film"
    (wd / "audio").mkdir(parents=True)
    _tone(wd / "audio" / "voice.wav", 30, 300, .3)
    plan = {"seconds": 30, "chapters": [{"start": 0}], "shots": [{"kind": "map", "start": 0, "end": 30, "overlays": [{"type": "label", "at": 2}]}]}
    got = sound.mix(wd, wd / "audio" / "voice.wav", plan, "c", 30.8)
    m = sound.measure(wd / "audio" / "mix.wav")
    assert got == {"music": ["bed.mp3"], "effects": 2}
    assert abs(m["lufs"] - -14) <= 1.0 and m["tp"] <= -0.5 and abs(m["seconds"] - 30.8) < .1
    assert jsonio.read(lib / "used.json", {}) == {"bed.mp3": 1}


def test_drawn_scenes_sound_on_what_arrives_in_them():
    shots = [{"kind": "counter", "start": 0, "end": 4, "value": 24, "overlays": []},
             {"kind": "bars", "start": 4, "end": 8, "bars": [{}, {}, {}], "overlays": []},
             {"kind": "timeline", "start": 8, "end": 12, "events": [{"at": 9.0}, {"at": 10.5}], "overlays": []},
             {"kind": "flow", "start": 12, "end": 16, "overlays": []},
             {"kind": "versus", "start": 16, "end": 20, "overlays": []},
             {"kind": "title", "start": 20, "end": 24, "overlays": []},
             {"kind": "line", "start": 24, "end": 28, "overlays": []},
             {"kind": "ranking", "start": 28, "end": 32, "items": [{}, {}, {}], "overlays": []},
             {"kind": "icons", "start": 32, "end": 36, "actors": [{}, {}], "overlays": []},
             {"kind": "document", "start": 36, "end": 40, "overlays": []}]
    got = sound.cues(shots)
    lead = sound.LEAD  # a drawn scene's clock runs ahead of the film's, and its sounds with it
    at = lambda name, lo, hi: [t for t, n in got if n == name and lo - lead <= t < hi - lead]
    near = lambda xs: [round(x - lead, 3) for x in xs]
    assert len(at("tick", 0, 4)) == 8
    assert at("thock", 4, 8) == near([4.4, 4.95, 5.5])
    assert at("pop", 8, 12) == near([9.0, 10.5])
    assert at("whoosh", 12, 16) == near([12.8])
    assert at("thock", 16, 20) == near([16.3, 17.0])
    assert at("swell", 18, 20) == near([18.75])
    assert at("swish", 24, 28) == near([24.4]) and len(at("thock", 28, 32)) == 3 and len(at("pop", 32, 36)) == 2 and at("swish", 36, 40) == near([36.0])


def test_a_drawn_scene_at_the_very_start_still_sounds():
    assert sound.cues([{"kind": "versus", "start": 0, "end": 4, "overlays": []}])[0] == (0.0, "thock")


def test_a_small_counter_pops_instead_of_counting():
    assert [n for _, n in sound.cues([{"kind": "counter", "start": 0, "end": 4, "value": 3, "overlays": []}])] == ["pop"]


def test_drawn_sounds_follow_each_elements_own_time():
    shots = [{"kind": "bars", "start": 0, "end": 6, "bars": [{"at": 0.0}, {"at": 2.0}, {"at": 4.0}], "overlays": []},
             {"kind": "icons", "start": 6, "end": 12, "actors": [{"at": 6.0}, {"at": 9.0}], "overlays": []}]
    got = sound.cues(shots)
    assert [t for t, n in got if n == "thock"] == [round(max(x - sound.LEAD, 0), 3) for x in (0.0, 2.0, 4.0)]  # the page runs LEAD ahead
    assert [t for t, n in got if n == "pop"] == [round(x - sound.LEAD, 3) for x in (6.0, 9.0)]


def test_tracks_the_owner_added_are_heard_and_used_without_anyone_tagging_them(tmp_path, monkeypatch):
    """14 Nov 2026: twelve tracks sat in the library and four films went out with no music: nothing ever tagged them."""
    pytest.importorskip("imageio_ffmpeg")
    lib = tmp_path / "music"
    lib.mkdir()
    _tone(lib / "bed.wav", 20, 220, .5)
    (lib / "bed.mp3").write_bytes((lib / "bed.wav").read_bytes())
    (lib / "bed.wav").unlink()
    monkeypatch.setattr(sound, "library", lambda slug: lib)
    monkeypatch.setattr(sound, "_listen", lambda clip: {"mood": "tense", "energy": 3, "fits": True})
    wd = tmp_path / "film"
    (wd / "audio").mkdir(parents=True)
    _tone(wd / "audio" / "voice.wav", 30, 300, .3)
    plan = {"seconds": 30, "chapters": [{"start": 0}], "shots": [{"kind": "map", "start": 0, "end": 30, "overlays": []}]}
    assert sound.mix(wd, wd / "audio" / "voice.wav", plan, "c", 30.8)["music"] == ["bed.mp3"]
    assert "bed.mp3" in jsonio.read(lib / "tags.json", {})


def test_music_nobody_could_listen_to_yet_never_stops_the_film(tmp_path, monkeypatch):
    pytest.importorskip("imageio_ffmpeg")
    lib = tmp_path / "music"
    lib.mkdir()
    _tone(lib / "bed.wav", 20, 220, .5)
    (lib / "bed.mp3").write_bytes((lib / "bed.wav").read_bytes())
    (lib / "bed.wav").unlink()
    monkeypatch.setattr(sound, "library", lambda slug: lib)

    def deaf(clip):
        raise sound.QuotaExhausted("no model could listen")
    monkeypatch.setattr(sound, "_listen", deaf)
    wd = tmp_path / "film"
    (wd / "audio").mkdir(parents=True)
    _tone(wd / "audio" / "voice.wav", 30, 300, .3)
    plan = {"seconds": 30, "chapters": [{"start": 0}], "shots": [{"kind": "map", "start": 0, "end": 30, "overlays": []}]}
    assert sound.mix(wd, wd / "audio" / "voice.wav", plan, "c", 30.8)["music"] == []


def test_the_directors_mood_for_each_chapter_comes_before_the_fixed_arc():
    """A film's music follows its own story (15 Nov 2026): a calm opening the director asked for is not made tense."""
    got = sound.beds([{"start": 0}, {"start": 60}, {"start": 150}], 240, TAGS, {}, moods=["calm", "hopeful", "tense"])
    assert [b["file"] for b in got] == ["e.mp3", "c.mp3", "a.mp3"]
    assert [b["file"] for b in sound.beds([{"start": 0}, {"start": 60}, {"start": 150}], 240, TAGS, {}, moods=["", "", ""])] == ["a.mp3", "b.mp3", "c.mp3"]


def test_a_mood_the_library_lacks_falls_to_the_nearest_feeling_not_to_the_films_default_arc():
    """The monarchs' opening asked for hopeful music; the library had none and the opening got the darkest track, as
    did the dollar's and the canal's (16 Nov 2026)."""
    tags = {"dark.mp3": {"mood": "dark", "fits": True}, "calm.mp3": {"mood": "calm", "fits": True}, "upbeat.mp3": {"mood": "upbeat", "fits": True}}
    got = sound.beds([{"start": 0.0}], 60.0, tags, {}, moods=("hopeful",))
    assert got[0]["file"] in ("calm.mp3", "upbeat.mp3")
    assert sound.beds([{"start": 0.0}], 60.0, {**tags, "t.mp3": {"mood": "tense", "fits": False}}, {}, moods=("tense",))[0]["file"] == "dark.mp3"
