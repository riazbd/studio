"""Beyond one encyclopedia page: a web search finds real sources, and each is read here directly, so a fact can be checked against the words actually on the page."""
import html
import re
from urllib.parse import urlparse

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
SKIP = ("reddit.", "quora.", "youtube.", "facebook.", "x.com", "twitter.", "tiktok.", "instagram.", "pinterest.", "wikipedia.", "linkedin.", "medium.com")
MAX_HITS = 10
MAX_CHARS = 40_000
_DROP = re.compile(r"<(script|style|noscript|svg|nav|footer|header|aside|form)\b.*?</\1>", re.I | re.S)
_BREAK = re.compile(r"</?(p|div|li|h[1-6]|br|tr|article|section|blockquote)\b[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _web(question: str) -> list[dict]:
    from ddgs import DDGS  # no key and no account; Gemini's grounded search has no free quota on these projects

    return DDGS().text(question, max_results=MAX_HITS, region="us-en")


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


def fetch(url: str) -> dict | None:
    """Title and plain words of a page, or None when it can't be read as a web page."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=45, allow_redirects=True)
    except requests.RequestException:
        return None
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return None
    m = _TITLE.search(r.text)
    text = _plain(r.text)
    if len(text) < 20:
        return None
    return {"url": r.url, "title": html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else "", "text": text[:MAX_CHARS]}
