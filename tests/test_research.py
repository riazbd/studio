"""Offline checks for the researcher: topic choice, the source cap, the fact sheet. No network: Wikipedia, YouTube and
Gemini are stubbed.

Run: python tests/test_research.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import gem, research

research.GAP = 0

ARTICLES = {
    "Old Mystery": "x" * 20000,
    "Recent Case": "x" * 20000,
    "Thin Stub": "x" * 3000,
    "Popular Mystery": "x" * 30000,
    "Used Before": "x" * 30000,
}
DEMAND = {"Old Mystery": 50_000, "Popular Mystery": 2_000_000, "Used Before": 9_000_000, "Recent Case": 9_000_000}

research.wiki_text = lambda title: ARTICLES.get(title, "")
research.yt_demand = lambda q: {"top_views": DEMAND.get(q, 0), "n": 5, "titles": []}


def proposer(prompt, **kw):
    return {"candidates": [
        {"name": "Old Mystery", "wiki_title": "Old Mystery", "year": 1920, "hook": "h"},
        {"name": "Recent Case", "wiki_title": "Recent Case", "year": 2001, "hook": "h"},
        {"name": "Thin Stub", "wiki_title": "Thin Stub", "year": 1890, "hook": "h"},
        {"name": "Missing Page", "wiki_title": "Missing Page", "year": 1900, "hook": "h"},
        {"name": "Popular Mystery", "wiki_title": "Popular Mystery", "year": 1948, "hook": "h"},
        {"name": "Used Before", "wiki_title": "Used Before", "year": 1930, "hook": "h"},
    ]}


gem.text = proposer
t = research.pick_topic(["Used Before: an old story"], year=2026)
assert t["wiki_title"] == "Popular Mystery", t
assert t["demand"]["top_views"] == 2_000_000
print("PASS the most-watched eligible topic is chosen; too recent, missing, thin and used ones are dropped")

# nothing eligible -> a clear error, not a silent bad pick
gem.text = lambda prompt, **kw: {"candidates": [{"name": "Recent Case", "wiki_title": "Recent Case", "year": 2001}]}
try:
    research.pick_topic([], year=2026)
    raise SystemExit("FAIL: an ineligible list must raise")
except research.NoTopic:
    print("PASS no eligible topic raises NoTopic")

# the dossier is capped
research.wiki_links = lambda title: ["Link A", "Link B", "Link C", "Link D"]
ARTICLES.update({"Link A": "a" * 40000, "Link B": "b" * 40000, "Link C": "c" * 40000, "Link D": "d" * 40000})
d = research.dossier({"wiki_title": "Popular Mystery", "name": "Popular Mystery"}, linked=lambda title, text: ["Link A", "Link B", "Link C", "Link D"])
total = sum(len(s["text"]) for s in d["sources"])
assert total <= research.MAX_CHARS, total
assert d["sources"][0]["title"] == "Popular Mystery" and d["sources"][0]["url"].startswith("https://en.wikipedia.org/wiki/")
assert len(d["sources"]) <= 4
print("PASS the dossier keeps the main article first and stays under", research.MAX_CHARS, "characters")

# the fact sheet is the writer's only source of facts
seen = {}


def sheet(prompt, **kw):
    seen["p"] = prompt
    return {"facts": [{"claim": "c", "source": "Popular Mystery"}], "timeline": [], "people": [], "places": [],
            "quotes": [], "unknowns": [], "theories": []}


gem.text = sheet
fs = research.fact_sheet(d)
assert fs["facts"] and "aaaa" in seen["p"], "the sources must be in the prompt"
assert fs["sources"] == [{"title": s["title"], "url": s["url"]} for s in d["sources"]]
print("PASS the fact sheet is built from the fetched sources and lists them")

# linked articles count only if they talk about the story themselves (a city's article does not)
research.wiki_links = lambda title: ["Big City", "Captain Smith", "Ship Owner"]
ARTICLES.update({"Big City": "Popular Mystery " * 1 + "c" * 5000, "Captain Smith": "Popular Mystery " * 4,
                 "Ship Owner": "Popular Mystery " * 3})
text = "Big City " * 9 + "Captain Smith " * 5 + "Ship Owner " * 3
assert research.top_links("Popular Mystery", text) == ["Captain Smith", "Ship Owner"], research.top_links("Popular Mystery", text)
print("PASS linked articles that never discuss the story are skipped")

assert research._core("Disappearance of the Sodder children") == "Sodder children"
assert research._core("Dyatlov Pass incident") == "Dyatlov Pass"
assert research._core("Mary Celeste (ship)") == "Mary Celeste"
print("PASS the story's distinctive name is found in a title")

# on Kaggle there is no API key: demand is read through the channel's own YouTube sign-in
import importlib
real = importlib.reload(research)
research.GAP = 0
from pipeline import config, youtube
config.env = lambda: {}
calls = []


def fake_api(method, path, params=None, body=None, base=None):
    calls.append(path)
    if path == "search":
        return {"items": [{"id": {"videoId": "v1"}}, {"id": {"videoId": "v2"}}]}
    return {"items": [{"statistics": {"viewCount": "300000"}, "snippet": {"title": "A"}},
                      {"statistics": {"viewCount": "90"}, "snippet": {"title": "B"}}]}


youtube._api = fake_api
dm = research.yt_demand("Mary Celeste")
assert calls == ["search", "videos"] and dm["top_views"] == 300000 and dm["n"] == 1, (calls, dm)
print("PASS without an API key, demand is read through the channel's sign-in")

# the User-Agent never names the owner or the channel
assert research.UA == "studio-research/1.0"
print("ALL RESEARCH TESTS PASSED")
