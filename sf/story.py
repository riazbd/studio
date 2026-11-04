"""Story picker: an LLM brainstorm informed by what's popular, deduped against everything made, plus teasers."""
import json
import re
from datetime import datetime, timedelta, timezone

import requests

from sf import jsonio, llm, runtime
from sf.script import prompt

STOP = set("a an the of and or to in on at for with who that this was is his her their by from how why when what "
           "story tale legend true years year".split())
OUTLIER_QUERIES = ["anime story", "ghibli style story animation", "animated true story", "loyal dog true story animated",
                   "folktale animation"]
UA = {"User-Agent": "StoryFactory/0.1 (story research)"}


def _toks(title: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", title.lower()) if w not in STOP and len(w) > 1}


def is_duplicate(title: str, made: list[str], threshold: float = 0.6) -> bool:
    a = _toks(title)
    for m in made:
        b = _toks(m)
        if a and b and len(a & b) / min(len(a), len(b)) >= threshold:
            return True
    return False


def _made(store) -> list[str]:
    return [v.steps["story"]["title"] for v in store.all() if "story" in v.steps]


def outliers() -> list[str]:
    """Titles of high-view animated story videos from the last 60 days, refreshed once a day."""
    c = runtime.cfg()
    if not c.youtube_key:
        return []
    cache = c.data_dir / "outliers.json"
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cached = jsonio.read(cache, {})
    if cached.get("day") == today:
        return cached["titles"]
    after = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%dT00:00:00Z")
    titles = []
    for q in OUTLIER_QUERIES:
        try:
            r = requests.get("https://www.googleapis.com/youtube/v3/search", timeout=30, headers=UA,
                             params={"part": "snippet", "q": q, "type": "video", "order": "viewCount",
                                     "publishedAfter": after, "maxResults": 15, "key": c.youtube_key})
            if r.status_code == 200:
                titles += [i["snippet"]["title"] for i in r.json().get("items", [])]
        except requests.RequestException:
            continue
    titles = list(dict.fromkeys(titles))
    jsonio.write(cache, {"day": today, "titles": titles})
    return titles


def wiki_extract(title: str) -> str:
    """Plain-text Wikipedia article (first ~8k chars), or '' if there's no such article."""
    if not title:
        return ""
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", headers=UA, timeout=30,
                         params={"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                                 "titles": title, "format": "json"})
        pages = r.json()["query"]["pages"]
    except (requests.RequestException, KeyError, ValueError):
        return ""
    text = next(iter(pages.values())).get("extract", "")
    return text[:8000]


SHORTS_PER_FILM = 2


def film_to_cut(store):
    """The newest film with a script and fewer than SHORTS_PER_FILM Shorts cut from it."""
    vids = store.all()
    films = [v for v in vids if v.kind == "long" and "script" in v.steps and v.status != "failed"]
    for f in reversed(films):
        n = sum(v.kind == "short" and v.status != "failed" and v.steps.get("story", {}).get("teaser_of") == f.id
                for v in vids)
        if n < SHORTS_PER_FILM:
            return f
    return None


def _taken(store, film_id: str) -> list[tuple[int, int]]:
    return [tuple(v.steps["story"]["segment"]) for v in store.all()
            if v.kind == "short" and v.status != "failed" and v.steps.get("story", {}).get("teaser_of") == film_id
            and v.steps["story"].get("segment")]


def _valid(i: int, j: int, n_words: list[int], allowed: set[int], taken, lo: int, hi: int) -> bool:
    return (0 <= i <= j < len(n_words) and all(k in allowed for k in range(i, j + 1))
            and lo <= sum(n_words[i:j + 1]) <= hi and all(j < a or i > b for a, b in taken))


def _fallback(n_words: list[int], allowed: set[int], taken, lo: int, hi: int) -> tuple[int, int] | None:
    for i in sorted(allowed):
        total = 0
        for j in range(i, len(n_words)):
            if j not in allowed:
                break
            total += n_words[j]
            if total > hi:
                break
            if total >= lo and _valid(i, j, n_words, allowed, taken, lo, hi):
                return i, j
    return None


def segment_short(store) -> dict | None:
    """Pick a stand-alone 35-55 s run of a film's story chapters (never the prologue or epilogue) for a Short."""
    from sf.script import WORDS, Script
    film = film_to_cut(store)
    if film is None:
        return None
    sc = Script.from_dict(json.loads((store.workdir(film) / "script.json").read_text(encoding="utf-8")))
    last = max(b.chapter for b in sc.beats)
    allowed = {k for k, b in enumerate(sc.beats) if 0 < b.chapter < last} or set(range(len(sc.beats)))
    n_words = [len(b.words.split()) for b in sc.beats]
    taken = _taken(store, film.id)
    lo, hi = WORDS["short"]
    hook = ""
    try:
        res = llm.complete(prompt("segment", title=sc.title, lo=lo, hi=hi,
                                  taken=", ".join(f"{a}-{b}" for a, b in taken) or "none",
                                  beats="\n".join(f"{k}: {sc.beats[k].words}" for k in sorted(allowed))),
                           json_schema={}, temperature=0.4)
        i, j, hook = int(res["start"]), int(res["end"]), str(res.get("hook", ""))
        pick = (i, j) if _valid(i, j, n_words, allowed, taken, lo, hi) else None
    except (llm.LLMError, KeyError, ValueError, TypeError):
        pick = None
    pick = pick or _fallback(n_words, allowed, taken, lo, hi)
    if pick is None:
        return None
    return {"title": sc.title, "summary": hook, "true_story": sc.true_story, "family": "", "series": "",
            "teaser_of": film.id, "segment": list(pick), "sources": ""}


SERIES_RULES = {
    "true": "SERIES for this film: True Tales. Every idea must be a TRUE story (true_story true) with an English "
            "Wikipedia article about it.",
    "legend": "SERIES for this film: Old Legends. Every idea must be a legend, folktale or fable (true_story false); "
              "spread them across many cultures.",
}


def next_series(store) -> str:
    """Films alternate between the two series, so the channel never looks templated."""
    films = [v for v in store.all() if v.kind == "long" and v.steps.get("story", {}).get("series")]
    return "legend" if films and films[-1].steps["story"]["series"] == "true" else "true"


def pick(kind: str, store) -> dict:
    if kind == "short":  # Shorts are trailers cut from a film, never separate productions
        seg = segment_short(store)
        if seg is None:
            raise llm.LLMError("no film to cut a Short from yet")
        return seg
    made = _made(store)
    series = next_series(store) if kind == "long" else ""
    fmt = ("a vertical Short of 40-60 seconds" if kind == "short"
           else "a hand-painted animated film of 10-14 minutes in chapters, so the story needs real depth")
    res = llm.complete(prompt("story", format=fmt, made="\n".join(made[-300:]) or "(nothing yet)",
                              series_rule=SERIES_RULES.get(series, ""),
                              outliers="\n".join(outliers()[:60]) or "(no data)"), json_schema={"ideas": []})
    res = llm.keyed(res, "ideas")
    ideas = [i for i in res.get("ideas", []) if i.get("title") and not is_duplicate(i["title"], made)
             and (not series or bool(i.get("true_story")) == (series == "true"))]
    if ideas and made:
        dup = llm.complete(prompt("same_story", made="\n".join(made[-300:]),
                                  ideas="\n".join(f"{n}. {i['title']}: {i.get('summary', '')}"
                                                  for n, i in enumerate(ideas))),
                           json_schema={"duplicates": []}, temperature=0.1)
        dup = llm.keyed(dup, "duplicates")
        drop = set(dup.get("duplicates", []))
        ideas = [i for n, i in enumerate(ideas) if n not in drop]

    def score(i):
        s = float(i.get("emotional", 5)) + float(i.get("visual", 5))
        return s + (1.5 * float(i.get("long_fit", 5)) if kind == "long" else 0)

    for idea in sorted(ideas, key=score, reverse=True):
        sources = ""
        if idea.get("true_story") or idea.get("wikipedia"):
            sources = wiki_extract(idea.get("wikipedia", ""))
            if idea.get("true_story") and len(sources) < 300 * (kind == "long") + 1:
                continue  # a true story we can't source is not told
        return {"title": idea["title"], "summary": idea.get("summary", ""), "true_story": bool(idea.get("true_story")),
                "family": idea.get("family", ""), "teaser_of": None, "sources": sources, "series": series,
                "wikipedia": idea.get("wikipedia", "")}
    raise llm.LLMError("no usable story idea in this brainstorm: " + json.dumps([i.get("title") for i in ideas]))
