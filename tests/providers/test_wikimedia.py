"""Wikimedia refuses a client that asks too fast (429). A refusal is not "no picture": the lab pilot of 10 Nov 2026
found Deutsche Mark and Bundesbank pictureless only because the API had said "too many requests"."""
import pytest

from studio.providers import commons, wikimedia, wikipedia


class Reply:
    def __init__(self, status, data=None, headers=None):
        self.status_code, self._data, self.headers = status, data, headers or {}

    def json(self):
        return self._data


def test_a_refusal_is_waited_out_and_asked_again(monkeypatch):
    replies, waits = [Reply(429, headers={"Retry-After": "3"}), Reply(503), Reply(200, {"ok": 1})], []
    monkeypatch.setattr(wikimedia.requests, "get", lambda url, **kw: replies.pop(0))
    monkeypatch.setattr(wikimedia.time, "sleep", waits.append)
    assert wikimedia.get("https://en.wikipedia.org/w/api.php").json() == {"ok": 1}
    assert waits[0] == 3 and len(waits) == 2


def test_a_refusal_that_lasts_stops_the_step_to_try_later_rather_than_finding_nothing(monkeypatch):
    monkeypatch.setattr(wikimedia.requests, "get", lambda url, **kw: Reply(429, headers={"Retry-After": "9999"}))
    waits = []
    monkeypatch.setattr(wikimedia.time, "sleep", waits.append)
    with pytest.raises(wikimedia.Throttled):
        wikipedia.lead_images("Deutsche Mark")
    with pytest.raises(wikimedia.Throttled):
        commons.file_info("File:A.jpg")
    assert max(waits) <= wikimedia.LONGEST_WAIT


def test_every_request_says_who_is_asking(monkeypatch):
    seen = {}
    monkeypatch.setattr(wikimedia.requests, "get", lambda url, **kw: seen.update(kw) or Reply(200, {}))
    wikimedia.get("https://commons.wikimedia.org/w/api.php", params={"a": 1})
    assert "https://" in seen["headers"]["User-Agent"] and seen["params"] == {"a": 1}


def test_the_lead_image_stands_when_wikidata_cannot_be_read(monkeypatch):
    def get(url, **kw):
        if url == wikipedia.WIKIDATA:
            raise wikimedia.requests.ConnectionError("down")
        return Reply(200, {"query": {"pages": {"1": {"pageprops": {"page_image_free": "50_DM_1996.jpg", "wikibase_item": "Q16068"}}}}})
    monkeypatch.setattr(wikimedia.requests, "get", get)
    assert wikipedia.lead_images("Deutsche Mark") == ["File:50 DM 1996.jpg"]
