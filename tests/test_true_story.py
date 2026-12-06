"""Offline checks for the true-story writer: research feeds the outline, the fact sheet reaches every writing pass, the
last pass is a fact check, pictures never ask for writing or steam, and the sources reach the description.

Run: python tests/test_true_story.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import final, gem, research, story

SENT = "FACT-SENTINEL-42"
SHEET = {"summary": "s", "facts": [{"claim": SENT, "source": "Main"}], "people": [{"name": "Ann", "look": "tall"}],
         "sources": [{"title": "Main", "url": "https://en.wikipedia.org/wiki/Main"}],
         "topic": {"name": "The Main Mystery", "wiki_title": "Main", "year": 1920}}
research.pick_topic = lambda history, year=None: {"name": "The Main Mystery", "wiki_title": "Main", "year": 1920,
                                                  "demand": {"top_views": 1}}
research.dossier = lambda topic: {"topic": topic, "sources": []}
research.fact_sheet = lambda d: SHEET
prompts = []


def outline(prompt, **kw):
    prompts.append(prompt)
    return {"title": "T", "logline": "L", "question": "Q", "reveal": "R", "beats": [{"what": "w"}],
            "cast": [{"name": "Ann", "role": "r", "look": "tall"}], "world": {"place": "p", "climate": "temperate"}}


gem.text = outline
c = story.concept(["Old: one"])
assert SENT in prompts[-1], "the outline must be built from the fact sheet"
assert c["facts"]["facts"][0]["claim"] == SENT and c["sources"] == SHEET["sources"]
assert c["topic"]["name"] == "The Main Mystery"
print("PASS the concept is researched: the outline is drawn from the fact sheet")

seen = {}


def writer(prompt, **kw):
    if "fact-checker" in prompt:
        seen["check"] = prompt
        return "T\n\n" + "word " * 2700
    if "choose which of two drafts" in prompt:
        return {"better": "A"}
    if "toughest editor" in prompt:
        seen["notes"] = prompt
        return "notes"
    if "Rewrite this story" in prompt:
        seen["rewrite"] = prompt
        return "T\n\n" + "word " * 2700
    seen["draft"] = prompt
    return "T\n\n" + "word " * 2700


gem.text = writer
story.write(c)
for k in ("draft", "rewrite", "check"):
    assert SENT in seen[k], f"the {k} pass must see the fact sheet"
assert "storyteller" in seen["draft"].lower() and "never invent" in seen["draft"].lower()
print("PASS every writing pass works from the fact sheet and the last pass is a fact check")

assert "never readable" in story.SCENES and "steam" in story.SCENES.lower()
print("PASS scene pictures never ask for readable writing or painted steam")

gem.text = lambda prompt, **kw: {"youtube_title": "T | x", "description": "d", "tags": [], "hashtags": []}
meta = story.package("T", "story", 10, sources=SHEET["sources"])
assert meta["sources"] == SHEET["sources"]
d = final.describe(meta, [], "", "", "credits", "#tags")
assert "Sources" in d and "https://en.wikipedia.org/wiki/Main" in d
print("PASS the sources are listed in the description")
assert final.youtube_title({"title": "Q"}, {"sources": SHEET["sources"]}).endswith("A True Mystery")
print("ALL TRUE STORY TESTS PASSED")
