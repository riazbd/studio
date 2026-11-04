import shutil
import wave
import zipfile

import pytest

from sf import sfx


def test_tags_from_ucs_name():
    t = sfx.tags("Sonniss - GDC/Publisher/AMBForst_Morning Birds Light Wind_ACME_01.wav")
    assert {"ambience", "forest", "morning", "birds", "bird", "wind"} <= set(t)
    assert "acme" in t  # harmless; search scores overlap, extra words don't hurt


def test_tags_split_camel_and_numbers():
    t = sfx.tags("TrainSteamWhistle02.wav")
    assert {"train", "steam", "whistle"} <= set(t)


def test_keep_filters_unwanted():
    assert sfx.keep(sfx.tags("RAIN_Heavy On Roof_01.wav"))
    assert not sfx.keep(sfx.tags("GUNAuto_Rifle Burst_01.wav"))
    assert not sfx.keep(sfx.tags("UI_Click Menu_01.wav"))


INDEX = [
    {"file": "a.flac", "tags": ["ambience", "forest", "night", "crickets"], "dur": 60.0},
    {"file": "b.flac", "tags": ["train", "steam", "whistle"], "dur": 4.0},
    {"file": "c.flac", "tags": ["ambience", "train", "station", "crowd"], "dur": 75.0},
]


def test_search_ranks_by_overlap():
    got = sfx.search(INDEX, "busy 1930s train station")
    assert [g["file"] for g in got][:2] == ["c.flac", "b.flac"]


def test_search_bed_prefers_long_ambience():
    got = sfx.search(INDEX, "train", bed=True)
    assert got[0]["file"] == "c.flac"


def test_search_no_match_empty():
    assert sfx.search(INDEX, "spaceship laser") == []
    assert sfx.search([], "forest") == []


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
def test_process_zip_keeps_only_story_sounds(tmp_path):
    def tone(path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes(bytes([0, 16]) * 8000)
    z = tmp_path / "part.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for name in ("Lib/RAIN_On Roof_01.wav", "Lib/GUN_Rifle_01.wav", "Lib/readme.txt"):
            src = tmp_path / "x.wav"
            tone(src)
            zf.write(src, name)
    out = sfx.process_zip(z, tmp_path / "lib", "p00")
    assert [e["file"].split("_", 2)[0] for e in out] == ["lib/p00"] and len(out) == 1
    assert "rain" in out[0]["tags"] and out[0]["dur"] == pytest.approx(1.0, abs=0.1)
