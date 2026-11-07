"""Public YouTube data, read with an API key: nobody signs in, and nothing here touches a channel of ours."""
import re
import time
from datetime import datetime

import requests

from studio.core import runtime
from studio.core.errors import QuotaExhausted

API = "https://www.googleapis.com/youtube/v3"
SEARCH_PAGES = 3  # search.list has its own bucket of 100 calls a day
BATCH = 50
TRIES = 4
_ISO = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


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


def _seconds(iso: str) -> int:
    m = _ISO.fullmatch(iso or "")
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0) if m else 0


def search_channels(query: str, after: datetime, order: str = "date") -> set[str]:
    """Channels with a recent medium-length video on this subject. Sorted by date, not relevance: the ones nobody watches count too."""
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


def channels(ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), BATCH):
        d = _get("channels", part="snippet,contentDetails", id=",".join(ids[i:i + BATCH]), maxResults=BATCH)
        out += [{"id": c["id"], "created": _when(c["snippet"]["publishedAt"]), "uploads": c["contentDetails"]["relatedPlaylists"]["uploads"]} for c in d.get("items", [])]
    return out


def recent_uploads(playlist: str) -> list[dict]:
    items = _get("playlistItems", part="contentDetails", playlistId=playlist, maxResults=BATCH).get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    if not ids:
        return []
    d = _get("videos", part="snippet,statistics,contentDetails", id=",".join(ids), maxResults=BATCH)
    return [{"id": v["id"], "title": v["snippet"]["title"], "published": _when(v["snippet"]["publishedAt"]),
             "views": int(v.get("statistics", {}).get("viewCount", 0)), "seconds": _seconds(v.get("contentDetails", {}).get("duration"))}
            for v in d.get("items", [])]
