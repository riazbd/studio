"""Stock video from Pixabay. Its licence forbids mass downloading, so only what a video actually uses should ever be fetched."""
import time

import requests

from studio.core import runtime

API = "https://pixabay.com/api/videos/"
TRIES = 4


class PixabayError(RuntimeError):
    pass


HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}  # the CDN refuses plain clients


def _get(**params) -> dict:
    """Pixabay wants the key in the URL, and a request error prints its URL, so the exception itself never travels on."""
    why = ""
    for attempt in range(TRIES):
        try:
            r = requests.get(API, params={"key": runtime.cfg().pixabay_key, **params}, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            why = type(e).__name__
            time.sleep(2 ** (attempt + 1))
    raise PixabayError(f"Pixabay: {why} after {TRIES} tries")


def search(query: str, per_page: int = 10) -> list[dict]:
    out = []
    for h in _get(q=query[:100], per_page=per_page, safesearch="true", video_type="film").get("hits", []):
        v = h["videos"]
        best = v.get("large") if v.get("large", {}).get("url") else v["medium"]
        out.append({"id": h["id"], "page": h["pageURL"], "tags": h.get("tags", ""), "seconds": h.get("duration", 0), "author": h.get("user", ""),
                    "url": best["url"], "width": best.get("width", 0), "height": best.get("height", 0), "thumb": v["medium"].get("thumbnail", "")})
    return out
