from dataclasses import replace
from datetime import datetime, timezone

from studio.core import runtime
from studio.providers import youtube_public as yp


class Reply:
    status_code = 200

    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def key(rt):
    runtime.set(cfg=replace(runtime.cfg(), youtube_key="K"), ledger=runtime.ledger())


def test_search_follows_pages_up_to_the_limit_and_returns_channels(rt, monkeypatch):
    key(rt)
    calls = []

    def get(url, params, headers, timeout):
        calls.append(params)
        return Reply({"items": [{"snippet": {"channelId": f"c{len(calls)}"}}], "nextPageToken": "more"})
    monkeypatch.setattr(yp.requests, "get", get)
    got = yp.search_channels("why this place", datetime(2026, 8, 1, tzinfo=timezone.utc))
    assert got == {"c1", "c2", "c3"} and len(calls) == yp.SEARCH_PAGES
    assert calls[0]["order"] == "date" and calls[0]["publishedAfter"].startswith("2026-08-01")


def test_channels_are_asked_for_in_batches_of_fifty(rt, monkeypatch):
    key(rt)
    sizes = []

    def get(url, params, headers, timeout):
        ids = params["id"].split(",")
        sizes.append(len(ids))
        return Reply({"items": [{"id": i, "snippet": {"publishedAt": "2026-01-01T00:00:00Z"}, "contentDetails": {"relatedPlaylists": {"uploads": "U" + i}}} for i in ids]})
    monkeypatch.setattr(yp.requests, "get", get)
    got = yp.channels([f"c{i}" for i in range(120)])
    assert sizes == [50, 50, 20] and got[0]["uploads"] == "Uc0" and got[0]["created"].year == 2026


def test_an_upload_list_comes_back_with_views_and_length(rt, monkeypatch):
    key(rt)

    def get(url, params, headers, timeout):
        if "playlistItems" in url:
            return Reply({"items": [{"contentDetails": {"videoId": "v1"}}]})
        return Reply({"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-10-01T00:00:00Z"}, "statistics": {"viewCount": "42"},
                                 "contentDetails": {"duration": "PT1H2M3S"}}]})
    monkeypatch.setattr(yp.requests, "get", get)
    v = yp.recent_uploads("U1")[0]
    assert v["views"] == 42 and v["seconds"] == 3723 and v["title"] == "T"


def test_a_hidden_view_count_is_zero_not_a_crash(rt, monkeypatch):
    key(rt)

    def get(url, params, headers, timeout):
        if "playlistItems" in url:
            return Reply({"items": [{"contentDetails": {"videoId": "v1"}}]})
        return Reply({"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-10-01T00:00:00Z"}, "statistics": {}, "contentDetails": {"duration": "PT5M"}}]})
    monkeypatch.setattr(yp.requests, "get", get)
    assert yp.recent_uploads("U1")[0]["views"] == 0


def test_the_key_travels_in_a_header_so_no_error_message_can_print_it(rt, monkeypatch):
    key(rt)
    seen = {}

    def get(url, params, headers, timeout):
        seen.update(params=params, headers=headers)
        return Reply({"items": []})
    monkeypatch.setattr(yp.requests, "get", get)
    yp.channels(["c1"])
    assert "key" not in seen["params"] and seen["headers"]["X-Goog-Api-Key"] == "K"


def test_a_network_blip_is_tried_again(rt, monkeypatch):
    key(rt)
    tries = []

    def get(url, params, headers, timeout):
        tries.append(1)
        if len(tries) < 3:
            raise yp.requests.exceptions.SSLError("eof")
        return Reply({"items": []})
    monkeypatch.setattr(yp.requests, "get", get)
    monkeypatch.setattr(yp.time, "sleep", lambda s: None)
    assert yp.channels(["c1"]) == [] and len(tries) == 3


def test_a_network_that_stays_down_gives_up_with_a_clean_message(rt, monkeypatch):
    key(rt)

    def get(url, params, headers, timeout):
        raise yp.requests.exceptions.ConnectionError("no route, url had a secret")
    monkeypatch.setattr(yp.requests, "get", get)
    monkeypatch.setattr(yp.time, "sleep", lambda s: None)
    import pytest
    with pytest.raises(yp.PublicDataError) as e:
        yp.channels(["c1"])
    assert "secret" not in str(e.value)


def test_too_many_requests_means_wait_for_tomorrow_not_failure(rt, monkeypatch):
    import pytest

    from studio.core.errors import QuotaExhausted
    key(rt)

    class Busy:
        status_code = 429
        text = "rate limited"

    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Busy())
    with pytest.raises(QuotaExhausted):
        yp.search_channels("x", datetime(2026, 8, 1, tzinfo=timezone.utc))
