"""How many people look a subject up: free, keyless and needing no audit, so it is the demand signal we can always read."""
from datetime import datetime, timedelta
from urllib.parse import quote

import requests

from studio.providers import wikimedia

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"
MONTHS = 3
TEXT_API = "https://en.wikipedia.org/w/api.php"
MEDIA_API = "https://en.wikipedia.org/api/rest_v1/page/media-list/"
PHOTO_FILES = (".jpg", ".jpeg")  # an article's .png and .svg files are its charts, maps, flags and logos
LINK_PAGES = 3


def url(title: str) -> str:
    return f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'), safe='_')}"


def article(title: str) -> str:
    """The article as plain text; empty when there is no such page."""
    r = wikimedia.get(TEXT_API, params={"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title}, timeout=60)
    if r.status_code != 200:
        return ""
    pages = r.json().get("query", {}).get("pages", {})
    return next(iter(pages.values()), {}).get("extract", "") if pages else ""


def monthly_views(title: str, now: datetime) -> int:
    """The average of the last full months. No such page means no measured demand, not an error."""
    end = now.replace(day=1) - timedelta(days=1)
    first = end.replace(day=1)
    for _ in range(MONTHS - 1):
        first = (first - timedelta(days=1)).replace(day=1)
    r = wikimedia.get(f"{API}/{quote(title.replace(' ', '_'), safe='_')}/monthly/{first:%Y%m%d}/{end:%Y%m%d}", timeout=30)
    if r.status_code != 200:
        return 0
    views = [i["views"] for i in r.json().get("items", [])]
    return round(sum(views) / len(views)) if views else 0


WIKIDATA = "https://www.wikidata.org/w/api.php"


def describe(title: str) -> str:
    """Who or what the article is about, in its editors' words ("German economist (1924–2024)"); empty when unknown."""
    try:
        r = wikimedia.get(TEXT_API, params={"action": "query", "format": "json", "prop": "pageprops", "redirects": 1, "titles": title}, timeout=60)
        pages = (r.json().get("query") or {}).get("pages") or {} if r.status_code == 200 else {}
        return str((next(iter(pages.values()), {}).get("pageprops") or {}).get("wikibase-shortdesc") or "") if pages else ""
    except (requests.RequestException, ValueError, KeyError):
        return ""


def lead_images(title: str) -> list[str]:
    """The pictures editors chose for a person or a thing, best first, as "File:Name.jpg": the article's free lead
    image, then the images on their Wikidata item. Empty when there are none or the pages cannot be read (a page that
    cannot be read leaves the other's images standing). Never a search."""
    out, item = [], ""
    try:
        r = wikimedia.get(TEXT_API, params={"action": "query", "format": "json", "prop": "pageprops", "redirects": 1, "titles": title}, timeout=60)
        pages = (r.json().get("query") or {}).get("pages") or {} if r.status_code == 200 else {}
        props = next(iter(pages.values()), {}).get("pageprops") or {} if pages else {}
        out = [f"File:{props['page_image_free'].replace('_', ' ')}"] if props.get("page_image_free") else []
        item = str(props.get("wikibase_item") or "")
    except (requests.RequestException, ValueError, KeyError, AttributeError):
        pass
    if item:
        try:
            w = wikimedia.get(WIKIDATA, params={"action": "wbgetclaims", "format": "json", "entity": item, "property": "P18"}, timeout=60)
            claims = (w.json().get("claims") or {}).get("P18") or [] if w.status_code == 200 else []
            out += [f"File:{c['mainsnak']['datavalue']['value']}" for c in claims if c.get("mainsnak", {}).get("datavalue")]
        except (requests.RequestException, ValueError, KeyError, AttributeError):
            pass
    return list(dict.fromkeys(out))


def article_images(title: str) -> list[dict]:
    """The photographs editors put in an article, in its order, as {"file": "File:Name.jpg", "caption": ...}: their
    caption, else the file's own name. Empty when the article cannot be read. Never a search."""
    try:
        r = wikimedia.get(MEDIA_API + quote(title.replace(" ", "_"), safe="_"), timeout=60)
        items = (r.json() or {}).get("items") or [] if r.status_code == 200 else []
    except (requests.RequestException, ValueError):
        return []
    out = []
    for it in items:
        name = str(it.get("title") or "")
        if it.get("type") != "image" or not name.lower().endswith(PHOTO_FILES):
            continue
        name = name.replace("_", " ")
        caption = str((it.get("caption") or {}).get("text") or "").strip() or name.removeprefix("File:").rsplit(".", 1)[0]
        out.append({"file": name, "caption": caption})
    return out


def links(title: str) -> list[str]:
    """The articles an article links to, as its editors wrote them; empty when it cannot be read."""
    out, more = [], {}
    try:
        for _ in range(LINK_PAGES):
            r = wikimedia.get(TEXT_API, params={"action": "query", "format": "json", "prop": "links", "plnamespace": 0, "pllimit": "max",
                                               "redirects": 1, "titles": title, **more}, timeout=60)
            body = r.json() if r.status_code == 200 else {}
            for page in ((body.get("query") or {}).get("pages") or {}).values():
                out += [x["title"] for x in page.get("links") or [] if x.get("title")]
            more = {k: v for k, v in (body.get("continue") or {}).items() if k == "plcontinue"}
            if not more:
                break
    except (requests.RequestException, ValueError, KeyError):
        return []
    return list(dict.fromkeys(out))
