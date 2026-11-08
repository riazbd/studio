import base64
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from studio.core import runtime
from studio.core.errors import QuotaExhausted
from studio.providers import youtube_public as yp

NOW = datetime(2026, 11, 8, tzinfo=timezone.utc)


class Reply:
    def __init__(self, data=None, status=200, content=b""):
        self.data, self.status_code, self.content, self.text = data, status, content, content.decode() if content else ""

    def json(self):
        return self.data


@pytest.fixture(autouse=True)
def quick(rt, monkeypatch):
    runtime.set(cfg=replace(runtime.cfg(), youtube_key="K"), ledger=runtime.ledger())
    monkeypatch.setattr(yp.time, "sleep", lambda s: None)


def result(channel):
    return {"videoRenderer": {"videoId": "v", "ownerText": {"runs": [{"navigationEndpoint": {"browseEndpoint": {"browseId": channel}}}]}}}


def page(channels, token=None):
    items = [result(c) for c in channels] + ([{"continuationItemRenderer": {"continuationEndpoint": {"continuationCommand": {"token": token}}}}] if token else [])
    return {"contents": {"sectionListRenderer": {"contents": [{"itemSectionRenderer": {"contents": items}}]}}}


def test_search_reads_the_websites_own_search_and_spends_no_api_quota(monkeypatch):
    posts = []

    def post(url, json, headers, timeout):
        posts.append(json)
        return Reply(page([f"UC{len(posts)}a", f"UC{len(posts)}b"], token="more" if len(posts) < 3 else None))
    monkeypatch.setattr(yp.requests, "post", post)
    monkeypatch.setattr(yp.requests, "get", lambda *a, **k: pytest.fail("the API was asked"))
    got = yp.search_channels("why this place", NOW - timedelta(days=90))
    assert got == {"UC1a", "UC1b", "UC2a", "UC2b", "UC3a", "UC3b"}
    assert posts[0]["query"] == "why this place" and posts[1] == {"context": posts[0]["context"], "continuation": "more"}


def test_the_site_search_stops_at_as_many_videos_as_the_api_gave(monkeypatch):
    monkeypatch.setattr(yp, "SEARCH_RESULTS", 3)
    calls = []
    monkeypatch.setattr(yp.requests, "post", lambda url, json, headers, timeout: calls.append(1) or Reply(page(["UCa", "UCb"], token="more")))
    yp.search_channels("x", NOW)
    assert len(calls) == 2


def test_the_filter_asks_for_newest_first_videos_of_four_to_twenty_minutes_this_year():
    raw = base64.b64decode(yp.site_filter("date", NOW - timedelta(days=90), NOW))
    assert raw == bytes([0x08, 2, 0x12, 6, 0x08, 5, 0x10, 1, 0x18, 3])
    assert base64.b64decode(yp.site_filter("viewCount", NOW - timedelta(days=5), NOW))[1] == 3


def test_when_the_website_fails_the_api_is_the_fallback(monkeypatch):
    monkeypatch.setattr(yp.requests, "post", lambda url, json, headers, timeout: Reply(status=403))
    calls = []

    def get(url, params, headers, timeout):
        calls.append(params)
        return Reply({"items": [{"snippet": {"channelId": f"c{len(calls)}"}}], "nextPageToken": "more"})
    monkeypatch.setattr(yp.requests, "get", get)
    got = yp.search_channels("x", datetime(2026, 8, 1, tzinfo=timezone.utc))
    assert got == {"c1", "c2", "c3"} and calls[0]["order"] == "date" and calls[0]["publishedAfter"].startswith("2026-08-01")
    assert "key" not in calls[0]


def test_an_api_out_of_quota_after_the_website_failed_means_wait(monkeypatch):
    monkeypatch.setattr(yp.requests, "post", lambda url, json, headers, timeout: Reply(status=500))
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Reply(status=429))
    with pytest.raises(QuotaExhausted):
        yp.search_channels("x", NOW)


CHANNEL = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<title>Economics Explained</title><published>2012-09-09T09:28:37+00:00</published>
<entry><yt:videoId>x</yt:videoId><published>2026-11-01T15:56:04+00:00</published></entry></feed>"""
UPLOADS = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/">
<published>2021-10-13T07:10:08+00:00</published>
<entry><yt:videoId>v1</yt:videoId><title>Why ports matter</title><published>2026-10-27T15:00:01+00:00</published>
<media:group><media:community><media:statistics views="11959852"/></media:community></media:group></entry>
<entry><yt:videoId>v2</yt:videoId><title>No count</title><published>2026-10-20T15:00:01+00:00</published></entry></feed>"""


def test_a_channels_birthday_comes_from_its_feed_and_its_uploads_are_the_long_form_playlist(monkeypatch):
    seen = []
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: seen.append(params) or Reply(content=CHANNEL))
    got = yp.channels(["UCZ4AMrDcNrfy3X6nsU8-rPg"])
    assert got == [{"id": "UCZ4AMrDcNrfy3X6nsU8-rPg", "created": datetime(2012, 9, 9, 9, 28, 37, tzinfo=timezone.utc), "uploads": "UULFZ4AMrDcNrfy3X6nsU8-rPg"}]
    assert seen == [{"channel_id": "UCZ4AMrDcNrfy3X6nsU8-rPg"}]


def test_a_channel_the_network_loses_is_left_out_not_the_run(monkeypatch):
    def get(url, params, headers, timeout):
        if params["channel_id"] == "UClost":
            raise yp.requests.exceptions.ConnectionError("no route")
        return Reply(content=CHANNEL)
    monkeypatch.setattr(yp.requests, "get", get)
    assert [c["id"] for c in yp.channels(["UClost", "UCfine"])] == ["UCfine"]


def test_uploads_come_with_titles_dates_and_views_and_a_hidden_count_is_zero(monkeypatch):
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Reply(content=UPLOADS))
    a, b = yp.recent_uploads("UULFx")
    assert (a["id"], a["title"], a["views"], a["seconds"]) == ("v1", "Why ports matter", 11959852, None)
    assert a["published"] == datetime(2026, 10, 27, 15, 0, 1, tzinfo=timezone.utc) and b["views"] == 0


def test_a_channel_with_no_long_videos_has_no_feed_and_no_uploads(monkeypatch):
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Reply(status=404))
    assert yp.recent_uploads("UULFx") == []


def test_feeds_that_keep_slowing_us_down_mean_wait_not_fail(monkeypatch):
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Reply(status=429))
    with pytest.raises(QuotaExhausted):
        yp.recent_uploads("UULFx")


def test_a_feed_that_stays_down_gives_up_with_a_clean_message(monkeypatch):
    def get(url, params, headers, timeout):
        raise yp.requests.exceptions.ConnectionError("no route, url had a secret")
    monkeypatch.setattr(yp.requests, "get", get)
    with pytest.raises(yp.PublicDataError) as e:
        yp.recent_uploads("UULFx")
    assert "secret" not in str(e.value)


def test_a_video_from_the_long_form_playlist_counts_as_long():
    assert yp.is_long({"seconds": None}, 180) and yp.is_long({"seconds": 600}, 180) and not yp.is_long({"seconds": 40}, 180)


def test_the_census_reads_fifty_videos_with_lengths_from_the_long_form_playlist(monkeypatch):
    seen = []

    def get(url, params, headers, timeout):
        seen.append((url.rsplit("/", 1)[-1], params))
        if "playlistItems" in url:
            return Reply({"items": [{"contentDetails": {"videoId": "v1"}}]})
        return Reply({"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-10-01T00:00:00Z"}, "statistics": {},
                                 "contentDetails": {"duration": "PT1H2M3S"}}]})
    monkeypatch.setattr(yp.requests, "get", get)
    v = yp.deep_uploads("UCabc")[0]
    assert v["seconds"] == 3723 and v["views"] == 0 and seen[0][1]["playlistId"] == "UULFabc"


def test_with_the_api_out_of_quota_the_census_takes_the_free_feed(monkeypatch):
    def get(url, params, headers, timeout):
        return Reply(status=403, content=b"quotaExceeded") if "googleapis" in url else Reply(content=UPLOADS)
    monkeypatch.setattr(yp.requests, "get", get)
    assert [v["id"] for v in yp.deep_uploads("UCabc")] == ["v1", "v2"]


def test_search_suggestions_are_read_free_and_a_failure_gives_none(monkeypatch):
    monkeypatch.setattr(yp.requests, "get", lambda url, params, headers, timeout: Reply(["black wednesday", ["black wednesday explained", 3]]))
    assert yp.suggestions("black wednesday") == ["black wednesday explained"]

    def down(*a, **k):
        raise yp.requests.ConnectionError("x")
    monkeypatch.setattr(yp.requests, "get", down)
    assert yp.suggestions("x") == []
