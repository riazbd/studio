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
MIN_PORTRAIT = 1000  # a portrait is drawn at most 880 px tall; Thatcher's lead image is 1099 px
WIDTH = 2200
FREE = ("public domain", "pd", "cc0", "cc by", "cc-by", "attribution", "no restrictions", "ogl", "copyrighted free use")
# share-alike carries its licence over to the film that uses the picture, so it is left out (research, 9 Nov 2026)
BAD = ("no derivatives", "-nd", "nc", "non-commercial", "-sa", "share alike", "sharealike")


def _plain(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def choose(pages: list[dict], portrait: bool = False) -> list[dict]:
    """The big enough, freely licensed pictures, in the search's own order: landscape, or any shape for a portrait."""
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
        low = licence.lower()
        if not any(f in low for f in FREE) or any(b in low for b in BAD):
            continue
        w, h = info.get("width", 0), info.get("height", 0)
        if (portrait and max(w, h) < MIN_PORTRAIT) or (not portrait and (w < MIN_WIDTH or w <= h)):
            continue
        artist = _plain((meta.get("Artist") or {}).get("value", ""))[:80]
        out.append({"title": p["title"], "credit": f"{artist or 'Wikimedia Commons'} / {licence}"})
    return out


def find_all(search: str, portrait: bool = False) -> list[dict]:
    """Candidates for a shot. A failed search means a different shot, never a stopped film."""
    try:
        r = requests.get(API, params={"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {search}", "gsrnamespace": 6, "gsrlimit": 40,
                                      "prop": "imageinfo", "iiprop": "size|extmetadata"}, headers=HEADERS, timeout=45)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    return choose(sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)), portrait)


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


def file_info(title: str) -> dict | None:
    """One file's size and licence, in the shape choose() reads; None when Commons does not hold it (a non-free image
    kept on Wikipedia itself) or cannot be reached."""
    try:
        r = requests.get(API, params={"action": "query", "format": "json", "titles": title, "prop": "imageinfo", "iiprop": "size|extmetadata"}, headers=HEADERS, timeout=45)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        return None
    pages = (r.json().get("query") or {}).get("pages") or {}
    page = next(iter(pages.values()), None) if pages else None
    return page if page and page.get("imageinfo") else None
