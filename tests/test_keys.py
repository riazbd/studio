import base64
import io
import json

import pytest
from PIL import Image

from sf import cf_image, keys
from sf.config import Config
from sf.script import Beat, Script
from sf.style import style, style_env


def png(color=(200, 180, 160), size=(64, 112)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


class Resp:
    def __init__(self, status=200, data=None):
        self.status_code = status
        self._data = data if data is not None else {"success": True, "result": {"image": base64.b64encode(png()).decode()}}
        self.headers = {"content-type": "application/json"}
        self.text = json.dumps(self._data)

    def json(self):
        return self._data


FLAGGED = {"success": False, "errors": [{"code": 3030, "message": "AiError: Input or output has been flagged"}]}


def script_with(beats, kind="short"):
    cast = {"hachi": {"desc": "a cream Akita dog", "label": "the dog"},
            "girl": {"desc": "a young girl with a brown ponytail", "label": "the girl"}}
    return Script(title="T", kind=kind, narration="x", cast=cast, beats=beats)


def beat(id="b01", cast=("hachi",), image="HACHI sits by the gate at dusk"):
    return Beat(id=id, words="w", cast=list(cast), image=image, motion="m", framing="wide")


@pytest.fixture
def posts(monkeypatch):
    calls = []

    def fake_post(url, headers=None, files=None, json=None, timeout=None):
        calls.append(files)
        return Resp()
    monkeypatch.setattr(cf_image.requests, "post", fake_post)
    return calls


def test_refs_sent_as_multipart(tmp_path, posts):
    ref = tmp_path / "hachi_head.png"
    ref.write_bytes(png())
    out = cf_image.generate("HACHI sits", 11, [ref])
    assert Image.open(io.BytesIO(out)).size == (64, 112)
    sent = posts[0]
    assert [k for k in sent if k.startswith("input_image_")] == ["input_image_0"]
    assert sent["prompt"] == (None, "HACHI sits") and sent["seed"] == (None, "11")


def test_cf_spend_recorded(tmp_path, posts, rt):
    before = rt.ledger().cf_left()
    cf_image.generate("p", 1, [], w=576, h=1024)
    assert rt.ledger().cf_left() == before - cf_image.neurons(576, 1024, 0)


def test_cf_budget_exhausted_falls_back(tmp_path, posts, rt, monkeypatch):
    rt.ledger().spend_cf(rt.ledger().cf_left() - 100)
    sent = []
    monkeypatch.setattr(keys, "_modal_batch", lambda jobs: sent.extend(jobs) or {j["id"]: png() for j in jobs})
    monkeypatch.setattr(keys, "qa", lambda sc, items, refs, *_: {(i["beat"], i["n"]): 8 for i in items})
    sc = script_with([beat("b01", cast=[]), beat("b02", cast=[])])
    out = keys.make(sc, tmp_path, "short", refs={})
    assert posts == [] and set(out) == {"b01", "b02"} and len(sent) == 4
    assert all(p.exists() for p in out.values())


def test_flagged_output_retries_with_softened_prompt(tmp_path, rt, monkeypatch):
    prompts = []

    def fake_post(url, headers=None, files=None, json=None, timeout=None):
        prompts.append(files["prompt"][1])
        return Resp(400, FLAGGED)
    monkeypatch.setattr(cf_image.requests, "post", fake_post)
    fallback = []
    monkeypatch.setattr(keys, "_modal_batch", lambda jobs: fallback.extend(jobs) or {j["id"]: png() for j in jobs})
    monkeypatch.setattr(keys, "qa", lambda sc, items, refs, *_: {(i["beat"], i["n"]): 8 for i in items})
    ref = tmp_path / "girl_head.png"
    ref.write_bytes(png())
    sc = script_with([beat("b01", cast=["girl"], image="GIRL runs through a field")])
    keys.make(sc, tmp_path, "short", refs={"girl": ref}, candidates=1)
    assert len(prompts) == 2
    assert "girl" in prompts[0] and "girl" not in prompts[1].lower() and "young" not in prompts[1].lower()
    assert len(fallback) == 1


def test_people_free_beat_uses_env_style(tmp_path):
    sc = script_with([beat("b01", cast=[], image="an empty desk with a hat"), beat("b02", cast=["hachi"])])
    p0, refs0 = keys.beat_prompt(sc, sc.beats[0], {})
    p1, refs1 = keys.beat_prompt(sc, sc.beats[1], {"hachi": tmp_path / "h.png"})
    assert p0.endswith(style_env("short")) and refs0 == []
    assert p1.endswith(style("short")) and "the dog from reference image 1" in p1 and "HACHI" not in p1
    hand = keys.beat_prompt(sc, beat("b03", cast=[], image="a hand holds a letter"), {})[0]
    assert hand.endswith(style("short"))


def test_qa_picks_best_and_regenerates_low_scores(tmp_path, posts, monkeypatch):
    rounds = []

    def fake_qa(sc, items, refs, *_):
        rounds.append(len(items))
        return {(i["beat"], i["n"]): (4 if len(rounds) == 1 else 7 + i["n"] % 2) for i in items}
    monkeypatch.setattr(keys, "qa", fake_qa)
    sc = script_with([beat("b01", cast=[])])
    out = keys.make(sc, tmp_path, "short", refs={})
    assert rounds == [2, 2] and out["b01"].name.startswith("b01_")


def test_head_crop_people_and_animals(tmp_path):
    full = tmp_path / "full.png"
    Image.new("RGB", (100, 200)).save(full)
    person = keys.head_crop(full, "a kind professor with round glasses", tmp_path / "p.png")
    animal = keys.head_crop(full, "a fluffy cream-white Akita dog", tmp_path / "a.png")
    assert Image.open(person).size == (76, 90) and Image.open(animal).size == (76, 110)


def test_cast_refs_reuse_library(tmp_path, posts, rt, monkeypatch):
    monkeypatch.setattr(keys, "qa_cast", lambda name, desc, paths: 0)
    sc = script_with([beat()])
    first = keys.cast_refs(sc, tmp_path / "v1")
    n = len(posts)
    second = keys.cast_refs(sc, tmp_path / "v2")
    assert set(first) == {"hachi", "girl"} and len(posts) == n and second["hachi"].exists()


def test_existing_candidates_are_reused(tmp_path, posts, monkeypatch):
    monkeypatch.setattr(keys, "qa", lambda sc, items, refs, *_: {(i["beat"], i["n"]): 8 for i in items})
    sc = script_with([beat("b01", cast=[])])
    (tmp_path / "keys").mkdir()
    for seed in (11, 22):
        (tmp_path / "keys" / f"b01_{seed}.png").write_bytes(png())
    out = keys.make(sc, tmp_path, "short", refs={})
    assert posts == [] and out["b01"].exists()
