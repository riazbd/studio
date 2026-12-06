"""The researcher. Every episode is a real, documented mystery at least 50 years old, so before a word is written:
  1. Gemini proposes ten candidates; those too recent, without a substantial Wikipedia article, or already told are
     dropped, and the one YouTube shows the most appetite for is chosen;
  2. its Wikipedia article and the most-mentioned linked articles are fetched (the dossier, capped);
  3. Gemini turns the dossier into a fact sheet (timeline, people, places, facts with their source, documented quotes,
     what is unknown, the theories), which is the writer's only source of facts.
Requests carry a generic User-Agent and nothing about the owner or the channel."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import gem

UA = "studio-research/1.0"
WIKI = "https://en.wikipedia.org/w/api.php"
MIN_ARTICLE = 12000          # characters: a stub cannot carry a 20-minute true story
MAX_CHARS = 60000            # the whole dossier, so the fact sheet prompt stays well inside the model's reach
MIN_AGE = 50                 # years: no recent crimes, no living victims


class NoTopic(RuntimeError):
    pass


_last = [0.0]
GAP = 1.0                    # seconds between requests: Wikipedia throttles bursts (429)


def _get(url, params, timeout=60):
    q = url + "?" + urllib.parse.urlencode(params)
    for attempt in range(6):
        time.sleep(max(0.0, _last[0] + GAP - time.time()))
        _last[0] = time.time()
        try:
            req = urllib.request.Request(q, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            if attempt == 5 or e.code not in (429, 500, 502, 503, 504):
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(120, int(wait)) if wait.isdigit() else 5 * 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 5:
                raise
            time.sleep(5 * 2 ** attempt)


def wiki_url(title):
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))


def wiki_text(title):
    """The article's plain text ('' if there is no such article); redirects are followed."""
    r = _get(WIKI, {"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title,
                    "format": "json"})
    for p in r.get("query", {}).get("pages", {}).values():
        return p.get("extract", "") or ""
    return ""


def wiki_links(title):
    out, cont = [], {}
    while True:
        r = _get(WIKI, {"action": "query", "prop": "links", "plnamespace": 0, "pllimit": "max", "redirects": 1,
                        "titles": title, "format": "json", **cont})
        for p in r.get("query", {}).get("pages", {}).values():
            out += [l["title"] for l in p.get("links", [])]
        if "continue" not in r or len(out) > 2000:
            return out
        cont = r["continue"]


def _core(title):
    """The distinctive part of an article title: 'Disappearance of the Sodder children' -> 'Sodder children',
    'Dyatlov Pass incident' -> 'Dyatlov Pass', 'Mary Celeste (ship)' -> 'Mary Celeste'."""
    t = re.sub(r"\s*\(.*?\)\s*$", "", title)
    t = re.sub(r"^(the )?((disappearance|death|deaths|murder|murders|killing|loss|sinking|wreck|case|mystery) of )(the )?",
               "", t, flags=re.I)
    t = re.sub(r" (incident|mystery|case|affair|disappearance|hoax|murders?)$", "", t, flags=re.I)
    return t.strip() or title


def top_links(title, text, k=3):
    """The linked articles the story leans on most: named at least three times in its text, and themselves talking
    about the story (named in them at least twice): the captain's article, not the port city's."""
    counts = []
    for t in wiki_links(title):
        if re.fullmatch(r"\d+s?|.*\b(List of|Category)\b.*", t):
            continue
        n = len(re.findall(r"\b" + re.escape(t) + r"\b", text))
        if n >= 3:
            counts.append((n, t))
    out = []
    for _, t in sorted(counts, reverse=True)[:10]:
        if len(re.findall(re.escape(_core(title)), wiki_text(t), re.I)) >= 2:
            out.append(t)
            if len(out) == k:
                break
    return out


def yt_demand(q):
    """How much YouTube's audience already watches this topic: the most-viewed video's views. With an API key (on the
    owner's machine) it is asked directly; on Kaggle, through the channel's own YouTube sign-in."""
    from . import config
    key = config.env().get("YOUTUBE_API_KEY")
    if key:
        base = "https://www.googleapis.com/youtube/v3/"
        ask = lambda path, p: _get(base + path, dict(p, key=key))
    else:
        from . import youtube
        ask = lambda path, p: youtube._api("GET", path, p)
    s = ask("search", {"part": "snippet", "q": q, "type": "video", "maxResults": 15})
    ids = [i["id"]["videoId"] for i in s.get("items", [])]
    if not ids:
        return {"top_views": 0, "n": 0, "titles": []}
    v = ask("videos", {"part": "snippet,statistics", "id": ",".join(ids)})
    rows = sorted(((int(x["statistics"].get("viewCount", 0)), x["snippet"]["title"]) for x in v.get("items", [])),
                  reverse=True)
    return {"top_views": rows[0][0] if rows else 0, "n": sum(1 for n, _ in rows if n >= 100_000),
            "titles": [t for _, t in rows[:5]]}


PROPOSE = """You find stories for a narrated YouTube channel of TRUE mysteries for adults (dark, strange, haunting, but
never gory). Propose TEN real, well-documented mysteries or strange true events that happened at least {age} years ago
(before {cutoff}): disappearances, ships and expeditions, unexplained deaths, impostors, hoaxes, lost people found,
codes, cults, strange towns, last letters, unsolved cases. Vary the countries, centuries and kinds. Each must have its
own English Wikipedia article with enough documented detail to fill 20 minutes of storytelling. Prefer stories that
make a stranger need to know what happened. No living private people as suspects or victims.

ALREADY TOLD (never propose these or the same event under another name):
{history}

JSON: {{"candidates": [{{"name": "...", "wiki_title": "the exact English Wikipedia article title", "year": the year it
happened (a number), "hook": "one line that would make a stranger click"}}]}}"""


def pick_topic(history, year=None):
    """history: lines 'title: logline' (or topic names) already told -> the chosen candidate with its demand."""
    year = year or time.gmtime().tm_year
    told = "\n".join(f"- {h}" for h in history) or "(none yet)"
    r = gem.text(PROPOSE.format(age=MIN_AGE, cutoff=year - MIN_AGE + 1, history=told), temperature=1.0,
                 max_tokens=6000, json_mode=True)
    low = told.lower()
    ok = []
    for c in (r or {}).get("candidates", []) if isinstance(r, dict) else []:
        try:
            y, title = int(c.get("year")), str(c.get("wiki_title") or "").strip()
        except (TypeError, ValueError):
            continue
        if not title or y > year - MIN_AGE:
            continue
        if title.lower() in low or str(c.get("name", "")).lower() in low:
            continue
        n = len(wiki_text(title))
        if n < MIN_ARTICLE:
            continue
        ok.append(dict(c, year=y, wiki_title=title, chars=n, demand=yt_demand(c.get("name") or title)))
    if not ok:
        raise NoTopic("no proposed mystery passed the checks (age, article, not told before)")
    return max(ok, key=lambda c: c["demand"]["top_views"])


def dossier(topic, linked=None):
    """-> {"topic", "sources": [{"title", "url", "text"}]}: the main article first, then its key linked articles."""
    main = wiki_text(topic["wiki_title"])
    sources = [{"title": topic["wiki_title"], "url": wiki_url(topic["wiki_title"]), "text": main[:MAX_CHARS]}]
    room = MAX_CHARS - len(sources[0]["text"])
    for t in (linked or top_links)(topic["wiki_title"], main)[:3]:
        if room < 2000:
            break
        txt = wiki_text(t)[:room]
        if txt:
            sources.append({"title": t, "url": wiki_url(t), "text": txt})
            room -= len(txt)
    return {"topic": topic, "sources": sources}


SHEET = """You are the researcher for a narrated true-story film. From the SOURCES below (and nothing else), build the
fact sheet the writer will work from. Never add anything the sources do not say. Where sources disagree, say so.

SOURCES:
{sources}

JSON: {{"summary": "what happened, in five sentences",
 "timeline": [{{"when": "date or period", "what": "...", "source": "source title"}}],
 "people": [{{"name": "...", "role": "...", "age_then": "...", "look": "how the sources describe them; else 'not
   described' plus an era- and place-appropriate look for the illustrator, marked (illustrative)"}}],
 "places": [{{"name": "...", "look": "what it looked like then"}}],
 "facts": [{{"claim": "one documented fact, specific", "source": "source title"}}],
 "quotes": [{{"who": "...", "said": "words the sources quote exactly", "source": "source title"}}],
 "unknowns": ["what nobody knows to this day"],
 "theories": [{{"theory": "...", "for": "...", "against": "..."}}],
 "strangest_details": ["the details that make people's skin prickle, each documented"],
 "era_look": "the period's clothes, buildings, light, objects, for the illustrator"}}"""


def fact_sheet(d):
    src = "\n\n".join(f"=== SOURCE: {s['title']} ({s['url']}) ===\n{s['text']}" for s in d["sources"])
    fs = gem.text(SHEET.format(sources=src), temperature=0.2, max_tokens=16000, json_mode=True)
    if not isinstance(fs, dict) or not fs.get("facts"):
        raise RuntimeError("the fact sheet came back without facts")
    fs["sources"] = [{"title": s["title"], "url": s["url"]} for s in d["sources"]]
    fs["topic"] = {k: d["topic"].get(k) for k in ("name", "wiki_title", "year", "hook")}
    return fs
