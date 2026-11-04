from PIL import Image

from sf import meta, thumb
from sf.script import Beat, Script


def film(true=True):
    b = Beat(id="b01", words="w", cast=[], image="i", motion="m")
    return Script(title="Hachiko", kind="long", narration="n", cast={}, beats=[b], true_story=true,
                  chapters=["Prologue", "The Wait", "Epilogue"],
                  bible={"tradition": "Japanese folktale, told since the Edo period"})


META = {"titles": ["The Dog Who Waited", "He Waited 9 Years at One Station", "Hachiko"], "description": "A story.",
        "tags": ["hachiko"], "thumb_words": "HE WAITED"}


def test_best_title_chosen(fake_llm):
    fake = fake_llm(meta=META, pick_title={"best": 1, "scores": [6, 9, 5]})
    m = meta.write(film(), "long", [0.0, 30.0, 600.0])
    assert m["title"] == "He Waited 9 Years at One Station" and m["titles"] == META["titles"]
    assert fake.count("pick_title") == 1


def test_bad_pick_falls_back_to_first(fake_llm):
    fake_llm(meta=META, pick_title={"best": 7})
    assert meta.write(film(), "long")["title"] == "The Dog Who Waited"


def test_description_lists_sources(fake_llm):
    fake_llm(meta=META, pick_title={"best": 0})
    m = meta.write(film(), "long", [0.0, 30.0, 600.0], sources_url="https://en.wikipedia.org/wiki/Hachik%C5%8D")
    assert "Sources: https://en.wikipedia.org/wiki/Hachik%C5%8D" in m["description"]
    assert "0:00 Prologue" in m["description"] and "10:00 Epilogue" in m["description"]


def test_legend_description_names_tradition(fake_llm):
    fake_llm(meta=META, pick_title={"best": 0})
    m = meta.write(film(true=False), "long")
    assert "Retold from a Japanese folktale, told since the Edo period." in m["description"]


def test_thumb_uses_cinzel(tmp_path, monkeypatch):
    asked = []
    real = thumb._font
    monkeypatch.setattr(thumb, "_font", lambda px, name="poppins": asked.append(name) or real(px, "poppins"))
    key = tmp_path / "k.png"
    Image.new("RGB", (1344, 768), (90, 140, 200)).save(key)
    thumb.make(key, "he waited", tmp_path / "t.jpg", font="cinzel")
    assert asked and set(asked) == {"cinzel"}


def test_key_art_picked_by_vision(rt, tmp_path, fake_llm, monkeypatch):
    from sf import keys

    def fake_render(jobs, kind):
        out = {}
        for j in jobs:
            p = tmp_path / f"{j['id']}.png"
            Image.new("RGB", (1344, 768), (j["seed"], 40, 90)).save(p)
            out[j["id"]] = p.read_bytes()
        return out
    monkeypatch.setattr(keys, "render", fake_render)
    fake_llm(keyart={"image": "HACHI waits in the snow", "cast": ["hachi"], "location": "", "expression": ""},
             pick_thumb={"best": 2})
    sc = film()
    sc.cast = {"hachi": {"desc": "a cream Akita dog", "label": "the dog"}}
    p = keys.key_art(sc, tmp_path / "v", {"hachi": tmp_path / "keyart_7.png"}, {})
    assert p.name == "keyart_31.png"
