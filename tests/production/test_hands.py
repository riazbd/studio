"""Hands checked finger by finger (the owner, 16 Nov 2026: "AI changes the number of fingers"). A model finds each hand,
then reads each hand cut out and enlarged; a drawing passes only when every hand it shows is whole."""
from PIL import Image

from studio.core.errors import LLMError
from studio.production import hands
from studio.providers import llm


def picture(tmp_path):
    p = tmp_path / "d.png"
    Image.new("RGB", (400, 800), (90, 90, 90)).save(p)
    return p


def fake(monkeypatch, found, reads):
    asked = []

    def complete(prompt, image_paths=(), **k):
        asked.append((prompt, list(image_paths)))
        if prompt.startswith(hands.FIND_HEAD):
            return found
        return reads.pop(0) if len(reads) > 1 else reads[0]  # the last answer stands for every reader after it
    monkeypatch.setattr(llm, "complete", complete)
    return asked


def test_a_drawing_with_whole_hands_passes(tmp_path, monkeypatch):
    asked = fake(monkeypatch, {"hands": [{"box": [500, 200, 650, 400]}], "body": []},
                 [{"fingers": 5, "hidden": False, "wrong": False, "why": ""}])
    got = hands.check(picture(tmp_path))
    assert got["ok"] and got["hands"] == 1
    assert len(asked) == 1 + len(hands.MODELS) and asked[1][1][0].name.startswith("hand_")  # cut out, read by each model


def test_six_fingers_fail(tmp_path, monkeypatch):
    fake(monkeypatch, {"hands": [{"box": [500, 200, 650, 400]}], "body": []}, [{"fingers": 6, "hidden": False, "wrong": False, "why": ""}])
    got = hands.check(picture(tmp_path))
    assert not got["ok"] and "6" in got["why"]


def test_a_hand_the_reader_calls_wrong_fails_even_with_five(tmp_path, monkeypatch):
    fake(monkeypatch, {"hands": [{"box": [500, 200, 650, 400]}], "body": []}, [{"fingers": 5, "hidden": False, "wrong": True, "why": "two thumbs"}])
    assert not hands.check(picture(tmp_path))["ok"]


def test_fingers_hidden_behind_something_are_not_counted_short(tmp_path, monkeypatch):
    fake(monkeypatch, {"hands": [{"box": [500, 200, 650, 400]}], "body": []}, [{"fingers": 3, "hidden": True, "wrong": False, "why": ""}])
    assert hands.check(picture(tmp_path))["ok"]


def test_a_body_fault_fails_with_no_hands_at_all(tmp_path, monkeypatch):
    fake(monkeypatch, {"hands": [], "body": ["a third arm"]}, [])
    got = hands.check(picture(tmp_path))
    assert not got["ok"] and "third arm" in got["why"]


def test_no_model_is_no_pass(tmp_path, monkeypatch):
    def down(*a, **k):
        raise LLMError("down")
    monkeypatch.setattr(llm, "complete", down)
    assert not hands.check(picture(tmp_path))["ok"]


def test_the_best_of_several_drawings_is_the_first_that_passes(tmp_path, monkeypatch):
    a, b = picture(tmp_path), tmp_path / "e.png"
    Image.new("RGB", (400, 800)).save(b)
    verdicts = {a.name: {"ok": False, "why": "6 fingers"}, b.name: {"ok": True, "why": ""}}
    monkeypatch.setattr(hands, "check", lambda p: verdicts[p.name])
    assert hands.best([a, b]) == b
    verdicts[b.name] = {"ok": False, "why": "fused"}
    assert hands.best([a, b]) is None


def test_one_reader_seeing_a_fault_fails_the_hand_though_another_finds_it_whole(tmp_path, monkeypatch):
    fake(monkeypatch, {"hands": [{"box": [500, 200, 650, 400]}], "body": []},
         [{"fingers": 5, "hidden": False, "wrong": False, "why": ""}, {"fingers": 5, "hidden": False, "wrong": True, "why": "fused"}])
    assert not hands.check(picture(tmp_path))["ok"]
