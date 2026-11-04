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


def _teaser(kind: str, store) -> dict | None:
    """1-2 teaser Shorts per long story: the latest long video from the last 8 days, never two teasers in a row."""
    if kind != "short":
        return None
    vids = store.all()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat()
    longs = [v for v in vids if v.kind == "long" and "story" in v.steps and v.created >= cutoff]
    if not longs:
        return None
    lv = longs[-1]
    shorts = [v for v in vids if v.kind == "short" and "story" in v.steps]
    if shorts and shorts[-1].steps["story"].get("teaser_of"):
        return None
    if sum(v.steps["story"].get("teaser_of") == lv.id for v in shorts) >= 2:
        return None
    s = lv.steps["story"]
    return {"title": s["title"], "summary": s.get("summary", ""), "true_story": s.get("true_story", False),
            "family": s.get("family", ""), "sources": s.get("sources", ""), "teaser_of": lv.id}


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
    teaser = _teaser(kind, store)
    if teaser:
        return teaser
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
