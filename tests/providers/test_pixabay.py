from dataclasses import replace

from studio.core import runtime
from studio.providers import pixabay


class Reply:
    def raise_for_status(self):
        pass

    def json(self):
        return {"hits": [{"id": 7, "pageURL": "https://pixabay.com/videos/7", "tags": "port, ship", "duration": 14, "user": "ann",
                          "videos": {"large": {"url": "", "width": 0}, "medium": {"url": "m.mp4", "width": 1920, "thumbnail": "t.jpg"}}}]}


def test_a_hit_keeps_the_credit_and_falls_back_when_the_large_file_is_absent(rt, monkeypatch):
    runtime.set(cfg=replace(runtime.cfg(), pixabay_key="K"), ledger=runtime.ledger())
    seen = {}

    def get(url, params, timeout):
        seen.update(params)
        return Reply()
    monkeypatch.setattr(pixabay.requests, "get", get)
    v = pixabay.search("container port " * 20)[0]
    assert v["url"] == "m.mp4" and v["thumb"] == "t.jpg" and v["author"] == "ann" and v["page"].endswith("/7")
    assert seen["key"] == "K" and len(seen["q"]) <= 100


def test_a_failure_never_prints_the_key(rt, monkeypatch):
    import pytest
    runtime.set(cfg=replace(runtime.cfg(), pixabay_key="SECRETKEY"), ledger=runtime.ledger())

    def get(url, params, timeout):
        raise pixabay.requests.exceptions.ConnectionError(f"url with key={params['key']}")
    monkeypatch.setattr(pixabay.requests, "get", get)
    monkeypatch.setattr(pixabay.time, "sleep", lambda s: None)
    with pytest.raises(pixabay.PixabayError) as e:
        pixabay.search("port")
    assert "SECRETKEY" not in str(e.value)
