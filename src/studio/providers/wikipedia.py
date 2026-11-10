"""How many people look a subject up: free, keyless and needing no audit, so it is the demand signal we can always read."""
from datetime import datetime, timedelta
from urllib.parse import quote

import requests

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"
HEADERS = {"User-Agent": "Studio/2.0 (research tool; python-requests)"}  # Wikimedia refuses anonymous clients
MONTHS = 3
TEXT_API = "https://en.wikipedia.org/w/api.php"


def url(title: str) -> str:
    return f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'), safe='_')}"


def article(title: str) -> str:
    """The article as plain text; empty when there is no such page."""
    r = requests.get(TEXT_API, params={"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title}, headers=HEADERS, timeout=60)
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
    r = requests.get(f"{API}/{quote(title.replace(' ', '_'), safe='_')}/monthly/{first:%Y%m%d}/{end:%Y%m%d}", headers=HEADERS, timeout=30)
    if r.status_code != 200:
        return 0
    views = [i["views"] for i in r.json().get("items", [])]
    return round(sum(views) / len(views)) if views else 0


WIKIDATA = "https://www.wikidata.org/w/api.php"


def describe(title: str) -> str:
    """Who or what the article is about, in its editors' words ("German economist (1924–2024)"); empty when unknown."""
    try:
        r = requests.get(TEXT_API, params={"action": "query", "format": "json", "prop": "pageprops", "redirects": 1, "titles": title}, headers=HEADERS, timeout=60)
        pages = (r.json().get("query") or {}).get("pages") or {} if r.status_code == 200 else {}
        return str((next(iter(pages.values()), {}).get("pageprops") or {}).get("wikibase-shortdesc") or "") if pages else ""
    except (requests.RequestException, ValueError, KeyError):
        return ""


def portraits(title: str) -> list[str]:
    """The pictures editors chose for a person, best first, as "File:Name.jpg": the article's free lead image, then the
    images on their Wikidata item. Empty when there are none or the pages cannot be read. Never a search."""
    try:
        r = requests.get(TEXT_API, params={"action": "query", "format": "json", "prop": "pageprops", "redirects": 1, "titles": title}, headers=HEADERS, timeout=60)
        pages = (r.json().get("query") or {}).get("pages") or {} if r.status_code == 200 else {}
        props = next(iter(pages.values()), {}).get("pageprops") or {} if pages else {}
        out = [f"File:{props['page_image_free'].replace('_', ' ')}"] if props.get("page_image_free") else []
        if props.get("wikibase_item"):
            w = requests.get(WIKIDATA, params={"action": "wbgetclaims", "format": "json", "entity": props["wikibase_item"], "property": "P18"}, headers=HEADERS, timeout=60)
            claims = (w.json().get("claims") or {}).get("P18") or [] if w.status_code == 200 else []
            out += [f"File:{c['mainsnak']['datavalue']['value']}" for c in claims if c.get("mainsnak", {}).get("datavalue")]
    except (requests.RequestException, ValueError, KeyError):
        return []
    return list(dict.fromkeys(out))
