"""Stock video from Pixabay. Its licence forbids mass downloading, so only what a video actually uses should ever be fetched."""
import requests

from studio.core import runtime

API = "https://pixabay.com/api/videos/"


def search(query: str, per_page: int = 10) -> list[dict]:
    r = requests.get(API, params={"key": runtime.cfg().pixabay_key, "q": query[:100], "per_page": per_page, "safesearch": "true", "video_type": "film"}, timeout=30)
    r.raise_for_status()
    out = []
    for h in r.json().get("hits", []):
        v = h["videos"]
        best = v.get("large") if v.get("large", {}).get("url") else v["medium"]
        out.append({"id": h["id"], "page": h["pageURL"], "tags": h.get("tags", ""), "seconds": h.get("duration", 0), "author": h.get("user", ""),
                    "url": best["url"], "width": best.get("width", 0), "thumb": v["medium"].get("thumbnail", "")})
    return out
