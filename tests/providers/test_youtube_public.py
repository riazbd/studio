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

    def get(url, params, timeout):
        calls.append(params)
        return Reply({"items": [{"snippet": {"channelId": f"c{len(calls)}"}}], "nextPageToken": "more"})
    monkeypatch.setattr(yp.requests, "get", get)
    got = yp.search_channels("why this place", datetime(2026, 8, 1, tzinfo=timezone.utc))
    assert got == {"c1", "c2", "c3"} and len(calls) == yp.SEARCH_PAGES
    assert calls[0]["order"] == "date" and calls[0]["key"] == "K" and calls[0]["publishedAfter"].startswith("2026-08-01")


def test_channels_are_asked_for_in_batches_of_fifty(rt, monkeypatch):
    key(rt)
    sizes = []

    def get(url, params, timeout):
        ids = params["id"].split(",")
        sizes.append(len(ids))
        return Reply({"items": [{"id": i, "snippet": {"publishedAt": "2026-01-01T00:00:00Z"}, "contentDetails": {"relatedPlaylists": {"uploads": "U" + i}}} for i in ids]})
    monkeypatch.setattr(yp.requests, "get", get)
    got = yp.channels([f"c{i}" for i in range(120)])
    assert sizes == [50, 50, 20] and got[0]["uploads"] == "Uc0" and got[0]["created"].year == 2026


def test_an_upload_list_comes_back_with_views_and_length(rt, monkeypatch):
    key(rt)

    def get(url, params, timeout):
        if "playlistItems" in url:
            return Reply({"items": [{"contentDetails": {"videoId": "v1"}}]})
        return Reply({"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-10-01T00:00:00Z"}, "statistics": {"viewCount": "42"},
                                 "contentDetails": {"duration": "PT1H2M3S"}}]})
    monkeypatch.setattr(yp.requests, "get", get)
    v = yp.recent_uploads("U1")[0]
    assert v["views"] == 42 and v["seconds"] == 3723 and v["title"] == "T"


def test_a_hidden_view_count_is_zero_not_a_crash(rt, monkeypatch):
    key(rt)

    def get(url, params, timeout):
        if "playlistItems" in url:
            return Reply({"items": [{"contentDetails": {"videoId": "v1"}}]})
        return Reply({"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-10-01T00:00:00Z"}, "statistics": {}, "contentDetails": {"duration": "PT5M"}}]})
    monkeypatch.setattr(yp.requests, "get", get)
    assert yp.recent_uploads("U1")[0]["views"] == 0
