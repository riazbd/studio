from pathlib import Path

from PIL import Image

from sf import keys
from sf.script import Beat, Script


def sc_with(location="station", expression="hachi: ears down, sad eyes"):
    b = Beat(id="b01", words="w", cast=["hachi"], image="HACHI lies by the gate", motion="m",
             location=location, expression=expression)
    return Script(title="T", kind="long", narration="w", beats=[b],
                  cast={"hachi": {"desc": "a cream Akita dog", "label": "the dog"}},
                  locations={"station": {"desc": "Shibuya station, 1930s"}})


def test_beat_prompt_adds_location_ref_and_expression(tmp_path):
    sc = sc_with()
    text, used = keys.beat_prompt(sc, sc.beats[0], {"hachi": tmp_path / "h.png"}, {"station": tmp_path / "s.png"})
    assert used == [tmp_path / "h.png", tmp_path / "s.png"]
    assert "the dog from reference image 1" in text and "place looks like reference image 2" in text
    assert "the dog: ears down, sad eyes" in text


def test_beat_without_location_ref_is_unchanged(tmp_path):
    sc = sc_with(location="", expression="")
    text, used = keys.beat_prompt(sc, sc.beats[0], {"hachi": tmp_path / "h.png"}, {})
    assert used == [tmp_path / "h.png"] and "reference image 2" not in text


def test_location_refs_cached(rt, tmp_path, monkeypatch):
    calls = []

    def fake_render(jobs, kind):
        calls.append(len(jobs))
        out = {}
        for j in jobs:
            p = tmp_path / f"{j['id']}.png"
            Image.new("RGB", (64, 36), "blue").save(p)
            out[j["id"]] = p.read_bytes()
        return out
    monkeypatch.setattr(keys, "render", fake_render)
    monkeypatch.setattr(keys, "qa_cast", lambda name, desc, paths: 0)
    a = keys.location_refs(sc_with(), tmp_path / "v1")
    b = keys.location_refs(sc_with(), tmp_path / "v2")
    assert len(calls) == 1 and Path(a["station"]).exists() and Path(b["station"]).exists()
