import base64

import pytest

from studio.core import runtime
from studio.core.errors import LLMError, QuotaExhausted
from studio.providers import drawing


class Reply:
    def __init__(self, data):
        self.data, self.headers, self.status_code, self.text = data, {"content-type": "application/json"}, 200, ""

    def json(self):
        return self.data


def test_a_drawing_costs_its_tiles_out_and_its_references_in():
    """Pricing page, 12 Nov 2026: 26.05 neurons an output 512x512 tile, 5.37 an input one."""
    assert drawing.cost(512, 512) == 27
    assert drawing.cost(1536, 864) == 157  # 5.06 tiles counted as 6: about 63 a day in the free 10,000
    assert drawing.cost(1536, 864, refs=1) > drawing.cost(1536, 864)


def test_a_drawing_is_written_and_its_neurons_counted(tmp_path, monkeypatch):
    sent = {}

    def post(url, headers, files, timeout):
        sent.update(url=url, files=files)
        return Reply({"success": True, "result": {"image": base64.b64encode(b"png").decode()}})
    monkeypatch.setattr(drawing.requests, "post", post)
    before = runtime.ledger().cf_left()
    ref = tmp_path / "style.png"
    ref.write_bytes(b"ref")
    spent = drawing.draw("a buffet", tmp_path / "a.png", seed=7, refs=[ref])
    assert (tmp_path / "a.png").read_bytes() == b"png"
    assert drawing.MODEL in sent["url"] and sent["files"]["prompt"][1] == "a buffet" and sent["files"]["seed"][1] == "7"
    assert "input_image_0" in sent["files"]
    assert before - runtime.ledger().cf_left() == spent


def test_no_allowance_left_waits_for_tomorrow_and_never_asks(tmp_path, monkeypatch):
    monkeypatch.setattr(drawing.requests, "post", lambda *a, **k: pytest.fail("asked with no allowance"))
    runtime.ledger().spend_cf(runtime.ledger().cf_left())
    with pytest.raises(QuotaExhausted):
        drawing.draw("a buffet", tmp_path / "a.png")


def test_cloudflare_saying_the_day_is_spent_closes_the_day(tmp_path, monkeypatch):
    monkeypatch.setattr(drawing.requests, "post", lambda *a, **k: Reply({"success": False, "errors": [{"code": 4006, "message": "daily free allocation"}]}))
    with pytest.raises(QuotaExhausted):
        drawing.draw("a buffet", tmp_path / "a.png")
    assert runtime.ledger().cf_left() == 0


def test_an_answer_without_a_picture_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(drawing.requests, "post", lambda *a, **k: Reply({"success": True, "result": {}}))
    with pytest.raises(LLMError):
        drawing.draw("a buffet", tmp_path / "a.png")
    assert not (tmp_path / "a.png").exists()
