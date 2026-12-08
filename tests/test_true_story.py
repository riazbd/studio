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

# every picture description is made plain before anything is painted, so a scene passes the vision check the first
# time (ep014: 9 of 43 scenes needed two or three more paintings, nearly all for lettering on papers, books, trucks)
def prepainter(prompt, **kw):
    if "SCENE 1:" in prompt:
        return {"scenes": [{"id": 1, "image": "Inside the office, Ann reads the open report with its typed title, a truck outside"},
                           {"id": 2, "image": "Outside the diner, Ann and Bob stand by the car with its number plate"}]}
    assert "number plate" in prompt and "closed" in prompt, prompt
    return {"scenes": [{"id": 1, "image": "Inside the office, Ann sits at a bare desk, the report closed and face down, "
                                          "a plain truck with no lettering or plate seen far off through the window"},
                       {"id": 2, "image": "Outside the diner, a plain car"}]}             # lost Ann and Bob: not used
gem.text = prepainter
p = story.plan({"cast": [{"name": "Ann"}, {"name": "Bob"}]}, "Title\n\n" + "word " * 60 + "\n\n" + "more " * 60)
imgs = [x["image"] for x in p["scenes"]]
assert "face down" in imgs[0] and "typed title" not in imgs[0], imgs[0]
assert "Ann and Bob" in imgs[1] and "plain and unmarked" in imgs[1], imgs[1]
print("PASS every picture description is made plain before painting; a rewrite that loses a person is not used")

gem.text = lambda prompt, **kw: {"youtube_title": "T | x", "description": "d", "tags": [], "hashtags": []}
meta = story.package("T", "story", 10, sources=SHEET["sources"])
assert meta["sources"] == SHEET["sources"]
d = final.describe(meta, [], "", "", "credits", "#tags")
assert "Sources" in d and "https://en.wikipedia.org/wiki/Main" in d
print("PASS the sources are listed in the description")
assert final.youtube_title({"title": "Q"}, {"sources": SHEET["sources"]}).endswith("A True Mystery")
print("ALL TRUE STORY TESTS PASSED")
