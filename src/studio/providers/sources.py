"""Beyond one encyclopedia page: a web search finds real sources, and each is read here directly, so a fact can be checked against the words actually on the page."""
import html
import re
from urllib.parse import urlparse

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
SKIP = ("reddit.", "quora.", "youtube.", "facebook.", "x.com", "twitter.", "tiktok.", "instagram.", "pinterest.", "wikipedia.", "linkedin.", "medium.com")
MAX_HITS = 10
BACKENDS = ("bing", "yahoo", "yandex", "duckduckgo", "brave", "mojeek")
MAX_CHARS = 40_000
ARCHIVE = "https://archive.org/wayback/available"
REFUSED = (401, 403, 429)
_DROP = re.compile(r"<(script|style|noscript|svg|nav|footer|header|aside|form)\b.*?</\1>", re.I | re.S)
_BREAK = re.compile(r"</?(p|div|li|h[1-6]|br|tr|article|section|blockquote)\b[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _web(question: str) -> list[dict]:
    """No key and no account; Gemini's grounded search has no free quota on these projects. On 8 November 2026 DuckDuckGo
    stopped answering the server while Bing, Yahoo and Yandex still did, so each engine is tried in turn."""
    from ddgs import DDGS

    for backend in BACKENDS:
        try:
            hits = DDGS().text(question, max_results=MAX_HITS, region="us-en", backend=backend)
        except Exception:  # noqa: BLE001  # the library raises many kinds; all mean try the next engine
            continue
        if hits:
            return hits
    return []


def search(question: str) -> list[dict]:
    """Real pages about the question. A failed search means fewer sources, never a stopped film."""
    try:
        hits = _web(question)
    except Exception:  # noqa: BLE001  # the library raises many kinds; all mean the same thing here
        return []
    out, seen = [], set()
    for h in hits:
        url = h.get("href")
        site = (urlparse(url or "").hostname or "").removeprefix("www.")
        if url and url not in seen and not any(x in site for x in SKIP):
            seen.add(url)
            out.append({"url": url, "site": site, "title": h.get("title", "")})
    return out


def _plain(page: str) -> str:
    text = _BREAK.sub("\n", _DROP.sub(" ", page))
    text = html.unescape(_TAG.sub("", text))
    return "\n".join(re.sub(r"\s+", " ", ln).strip() for ln in re.split(r"\n\s*\n", text) if ln.strip())


def _read(url: str) -> tuple[int, dict | None]:
    try:
        r = requests.get(url, headers=HEADERS, timeout=45, allow_redirects=True)
    except requests.RequestException:
        return 0, None
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return r.status_code, None
    m = _TITLE.search(r.text)
    text = _plain(r.text)
    if len(text) < 20:
        return r.status_code, None
    return 200, {"url": r.url, "title": html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else "", "text": text[:MAX_CHARS]}


def _archived(url: str) -> dict | None:
    """The Wayback Machine's latest copy, as the site served it ("id_" leaves out the archive's own banner)."""
    try:
        r = requests.get(ARCHIVE, params={"url": url}, headers=HEADERS, timeout=30)
        snap = (r.json() or {}).get("archived_snapshots", {}).get("closest") if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None
    if not snap or not snap.get("available") or str(snap.get("status")) != "200":
        return None
    _, page = _read(f"https://web.archive.org/web/{snap['timestamp']}id_/{url}")
    return {**page, "url": url} if page else None


def fetch(url: str) -> dict | None:
    """Title and plain words of a page, or None when it can't be read as a web page. Sites that turn robots away
    (403, 401, 429) are read from the Web Archive's copy, and the fact still cites the site itself."""
    status, page = _read(url)
    if page is None and status in REFUSED:
        return _archived(url)
    return page
