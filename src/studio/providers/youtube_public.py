"""Public YouTube data, read without spending API quota: nobody signs in, and nothing here touches a channel of ours.

On 8 November 2026 a fresh niche test used up the whole day's Data API quota and the studio sat waiting. The same public
numbers come free from places YouTube serves to everyone:
  search      the search the website itself uses (youtubei), with the same filters the API had; the API is only the fallback
  a channel   its RSS feed: the feed's own date is the day the channel was made
  its uploads the RSS feed of its long-form playlist (UULF + the channel id), which leaves out Shorts and live streams
The API key is now spent only when the website's search fails."""
import base64
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from studio.core import runtime
from studio.core.errors import QuotaExhausted

API = "https://www.googleapis.com/youtube/v3"
SITE_SEARCH = "https://www.youtube.com/youtubei/v1/search?prettyPrint=false"
FEED = "https://www.youtube.com/feeds/videos.xml"
CLIENT = {"clientName": "WEB", "clientVersion": "2.20251101.00.00", "hl": "en", "gl": "US"}
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
           "Accept-Language": "en-US,en;q=0.9"}
SEARCH_PAGES = 3  # the API fallback: search.list has its own bucket of 100 calls a day
SEARCH_RESULTS = 150  # as many videos as the API's three pages of fifty
SITE_PAGES = 10
BATCH = 50
TRIES = 4
PAUSE = 0.2  # between feed reads: a polite pace, so YouTube has no reason to slow us down
_NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
_SORT = {"relevance": 0, "date": 2, "viewCount": 3}


class PublicDataError(RuntimeError):
    pass


def _get(path: str, **params) -> dict:
    """The key goes in a header: a request error prints its URL, and error messages end up in logs and on Telegram."""
    why = ""
    for attempt in range(TRIES):
        try:
            r = requests.get(f"{API}/{path}", params=params, headers={"X-Goog-Api-Key": runtime.cfg().youtube_key}, timeout=30)
        except requests.RequestException as e:
            why = type(e).__name__
        else:
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429 or (r.status_code == 403 and "quota" in r.text.lower()):
                raise QuotaExhausted(f"YouTube {path} quota is used up for today")
            if r.status_code < 500:
                raise PublicDataError(f"YouTube {path}: HTTP {r.status_code}")
            why = f"HTTP {r.status_code}"
        time.sleep(2 ** (attempt + 1))
    raise PublicDataError(f"YouTube {path}: {why} after {TRIES} tries")


def _when(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def site_filter(order: str, after: datetime, now: datetime | None = None) -> str:
    """The website's search filter, as its own protobuf: sort, upload date, videos only, 4 to 20 minutes (the API's medium)."""
    days = ((now or datetime.now(timezone.utc)) - after).days
    date = 2 if days <= 1 else 3 if days <= 7 else 4 if days <= 31 else 5  # today, this week, this month, this year
    inner = bytes([0x08, date, 0x10, 1, 0x18, 3])
    return base64.b64encode(bytes([0x08, _SORT.get(order, 0), 0x12, len(inner)]) + inner).decode()


def _walk(x, videos: list, tokens: list) -> None:
    """Video results and the next page's token, wherever the page nests them this year."""
    if isinstance(x, dict):
        v = x.get("videoRenderer")
        if isinstance(v, dict):
            runs = (v.get("ownerText") or v.get("longBylineText") or {}).get("runs") or [{}]
            channel = runs[0].get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId")
            if channel:
                videos.append(channel)
        c = x.get("continuationCommand")
        if isinstance(c, dict) and c.get("token"):
            tokens.append(c["token"])
        for y in x.values():
            _walk(y, videos, tokens)
    elif isinstance(x, list):
        for y in x:
            _walk(y, videos, tokens)


def _site_post(body: dict) -> dict:
    why = ""
    for attempt in range(TRIES):
        try:
            r = requests.post(SITE_SEARCH, json={"context": {"client": CLIENT}, **body}, headers=HEADERS, timeout=30)
        except requests.RequestException as e:
            why = type(e).__name__
        else:
            if r.status_code == 200:
                return r.json()
            why = f"HTTP {r.status_code}"
            if r.status_code < 500 and r.status_code != 429:
                break
        time.sleep(2 ** (attempt + 1))
    raise PublicDataError(f"YouTube site search: {why}")


def _site_search(query: str, after: datetime, order: str) -> set[str]:
    found, body = [], {"query": query, "params": site_filter(order, after)}
    for _ in range(SITE_PAGES):
        tokens = []
        _walk(_site_post(body), found, tokens)
        if len(found) >= SEARCH_RESULTS or not tokens:
            break
        body = {"continuation": tokens[-1]}
    return set(found[:SEARCH_RESULTS])


def _api_search(query: str, after: datetime, order: str) -> set[str]:
    found, token = set(), None
    for _ in range(SEARCH_PAGES):
        params = dict(part="snippet", q=query, type="video", order=order, videoDuration="medium", relevanceLanguage="en", maxResults=BATCH,
                      publishedAfter=after.strftime("%Y-%m-%dT%H:%M:%SZ"))
        if token:
            params["pageToken"] = token
        d = _get("search", **params)
        found |= {i["snippet"]["channelId"] for i in d.get("items", [])}
        token = d.get("nextPageToken")
        if not token:
            break
    return found


def search_channels(query: str, after: datetime, order: str = "date") -> set[str]:
    """Channels with a recent medium-length video on this subject. Sorted by date, not relevance: the ones nobody watches count too.
    The website's search costs no quota; the API is asked only when the website fails."""
    try:
        return _site_search(query, after, order)
    except PublicDataError:
        return _api_search(query, after, order)


def _feed(**params) -> ET.Element | None:
    """One RSS feed, or None when YouTube has none (a channel with no long videos). Rate limiting means wait, not fail."""
    why = ""
    for attempt in range(TRIES):
        time.sleep(PAUSE)
        try:
            r = requests.get(FEED, params=params, headers=HEADERS, timeout=30)
        except requests.RequestException as e:
            why = type(e).__name__
        else:
            if r.status_code == 200:
                try:
                    return ET.fromstring(r.content)
                except ET.ParseError:
                    why = "a broken feed"
            elif r.status_code in (400, 404):
                return None
            elif r.status_code == 429 and attempt == TRIES - 1:
                raise QuotaExhausted("YouTube feeds are slowing us down; carrying on later")
            else:
                why = f"HTTP {r.status_code}"
        time.sleep(2 ** (attempt + 1))
    raise PublicDataError(f"YouTube feed: {why} after {TRIES} tries")


def channels(ids: list[str]) -> list[dict]:
    """Each channel's birthday and its long-form uploads playlist. A channel the network loses is left out, not the run."""
    out = []
    for i in ids:
        try:
            root = _feed(channel_id=i)
        except PublicDataError:
            continue
        born = root.findtext("a:published", namespaces=_NS) if root is not None else None
        if born and i.startswith("UC"):
            out.append({"id": i, "created": _when(born), "uploads": "UULF" + i[2:]})
    return out


def recent_uploads(playlist: str) -> list[dict]:
    """The newest long videos (up to 15) with views. The playlist holds no Shorts, so the length is not needed: seconds is None."""
    root = _feed(playlist_id=playlist)
    if root is None:
        return []
    out = []
    for e in root.findall("a:entry", _NS):
        stats = e.find("media:group/media:community/media:statistics", _NS)
        vid, title, published = e.findtext("yt:videoId", namespaces=_NS), e.findtext("a:title", namespaces=_NS), e.findtext("a:published", namespaces=_NS)
        if vid and title is not None and published:
            out.append({"id": vid, "title": title, "published": _when(published),
                        "views": int(stats.get("views", 0)) if stats is not None else 0, "seconds": None})
    return out


_ISO = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def _length(iso: str) -> int:
    m = _ISO.fullmatch(iso or "")
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0) if m else 0


def deep_uploads(channel_id: str) -> list[dict]:
    """The newest 50 long videos with their lengths, for the topic census (2 API units a channel, about 600 a day).
    When the API is out of quota or fails, the free feed's 15 will do."""
    try:
        items = _get("playlistItems", part="contentDetails", playlistId="UULF" + channel_id[2:], maxResults=BATCH).get("items", [])
        ids = [i["contentDetails"]["videoId"] for i in items]
        if not ids:
            return []
        d = _get("videos", part="snippet,statistics,contentDetails", id=",".join(ids), maxResults=BATCH)
    except (QuotaExhausted, PublicDataError):
        return recent_uploads("UULF" + channel_id[2:])
    return [{"id": v["id"], "title": v["snippet"]["title"], "published": _when(v["snippet"]["publishedAt"]),
             "views": int(v.get("statistics", {}).get("viewCount", 0)), "seconds": _length(v.get("contentDetails", {}).get("duration"))}
            for v in d.get("items", [])]


def suggestions(query: str) -> list[str]:
    """What people type into YouTube's search box after these words: the free keyword research (no key, no quota).
    It gives no volumes; the order is YouTube's own ranking. Nothing when it fails: keywords are a help, never a stop."""
    try:
        r = requests.get("https://suggestqueries.google.com/complete/search", params={"client": "firefox", "ds": "yt", "hl": "en", "gl": "US", "q": query},
                         headers=HEADERS, timeout=20)
        got = r.json()[1] if r.status_code == 200 else []
    except (requests.RequestException, ValueError, IndexError):
        return []
    return [g for g in got if isinstance(g, str)]


def is_long(video: dict, short_seconds: int) -> bool:
    """A video from the long-form playlist carries no length (None) and is long by YouTube's own sorting."""
    return video.get("seconds") is None or video["seconds"] >= short_seconds
