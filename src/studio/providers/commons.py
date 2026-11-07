"""Real photographs and engravings from Wikimedia Commons, with the credit each licence asks for."""
import html
import io
import re
from urllib.parse import quote

import requests
from PIL import Image

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "Studio/2.0 (documentary research; https://story.riaznur.com) python-requests"}  # Commons refuses plain clients with 429
MIN_WIDTH = 1200
WIDTH = 2200
FREE = ("public domain", "pd", "cc0", "cc by", "cc-by", "attribution", "no restrictions")
BAD = ("no derivatives", "-nd", "nc", "non-commercial")


def _plain(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def choose(pages: list[dict]) -> dict | None:
    """The first wide enough, landscape, freely licensed picture in the search's own order."""
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
        low = licence.lower()
        if not any(f in low for f in FREE) or any(b in low for b in BAD):
            continue
        w, h = info.get("width", 0), info.get("height", 0)
        if w < MIN_WIDTH or w <= h:
            continue
        artist = _plain((meta.get("Artist") or {}).get("value", ""))[:80]
        return {"title": p["title"], "credit": f"{artist or 'Wikimedia Commons'} / {licence}"}
    return None


def find(search: str) -> dict | None:
    """{"title", "credit"}, or None. A failed search means a different shot, never a stopped film."""
    try:
        r = requests.get(API, params={"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {search}", "gsrnamespace": 6, "gsrlimit": 12,
                                      "prop": "imageinfo", "iiprop": "size|extmetadata"}, headers=HEADERS, timeout=45)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    return choose(pages)


def download(title: str, path) -> bool:
    name = title.split(":", 1)[-1].replace(" ", "_")
    try:
        r = requests.get(f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(name)}?width={WIDTH}", headers=HEADERS, timeout=120)
        if r.status_code != 200:
            return False
        Image.open(io.BytesIO(r.content)).convert("RGB").save(path, quality=92)
        return True
    except (requests.RequestException, OSError):
        return False
