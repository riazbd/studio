"""Offline checks for repainting a rejected scene: the painter is never sent back with the same description that
produced the fault. ep013 (7 Dec 2026): eight scenes were rejected for writing (a name tag on a vest, a memo, posters),
repainted from the same words, and came back with the same writing, round after round.

Run: python tests/test_repaint.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import gem, runner, vision  # noqa: E402

IMAGE = "Arthur in his forestry vest with a name tag reads the company memo at his desk, posters on the wall."


class Ep:
    def __init__(self):
        self.dir = tempfile.mkdtemp()
        self.pushed = []
        json.dump({"scenes": [{"id": 1, "image": IMAGE, "characters": []},
                              {"id": 2, "image": "A quiet river at dusk.", "characters": []}], "cast": []},
                  open(self.path("plan.json"), "w"))
        for n in ("scene_001_s1.png", "scene_001_s2.png", "scene_002_s1.png"):
            open(self.path("cands/" + n), "wb").close()

    def path(self, rel):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def pull(self, *a):
        pass

    def push(self, *rels):
        self.pushed += rels

    def save_json(self, rel, obj):
        json.dump(obj, open(self.path(rel), "w"))
        self.push(rel)

    def load_json(self, rel, default=None):
        p = os.path.join(self.dir, rel)
        return json.load(open(p)) if os.path.exists(p) else default


FAULTS = ["text on Arthur's vest name tag", "legible text on the memo"]


def judge(items, cast, refs):
    out = {}
    for name, s, cands in items:
        if name == "scene_001":
            out[name] = {"chosen": -1, "least_bad": 0, "desc": {},
                         "candidates": [{"i": i, "faults": FAULTS} for i in range(len(cands))]}
        else:
            out[name] = {"chosen": 0, "least_bad": 0, "desc": {}, "candidates": [{"i": 0, "faults": []}]}
    return out, None


vision.judge_batch = judge
asked = []


def rewriter(prompt, **kw):
    asked.append(prompt)
    return "Arthur in a plain unmarked forestry vest sits at his desk, looking out at the rain, the bare log wall behind him."


gem.text = rewriter

# owner, 9 Dec 2026: every picture is painted once. The check picks the best of a scene's paintings and never sends
# it back to be painted again; when every painting has a fault, the least bad is used and the scene is flagged
ep = Ep()
out = runner.step_vision(ep, {"round": 0})
assert out["redo"] == [] and out["flagged"] == ["scene_001"], out
assert os.path.exists(ep.path("images/scene_001.png")) and os.path.exists(ep.path("images/scene_002.png"))
assert json.load(open(ep.path("plan.json")))["scenes"][0]["image"] == IMAGE and asked == []
print("PASS painted once: a scene whose paintings all have faults gets the least bad, never a second painting")

# the repaint machinery below stays for when repaints are allowed again
runner.REPAINTS = 2
ep = Ep()
out = runner.step_vision(ep, {"round": 0})
assert out["redo"] == ["scene_001"], out
plan = json.load(open(ep.path("plan.json")))
assert plan["scenes"][0]["image"].startswith("Arthur in a plain unmarked forestry vest"), plan["scenes"][0]["image"]
assert plan["scenes"][1]["image"] == "A quiet river at dusk.", "a chosen scene keeps its description"
assert "plan.json" in ep.pushed, "the new description must reach the painter"
assert any("name tag" in a and IMAGE in a for a in asked), "the rewriter sees the faults and the old description"
print("PASS a rejected scene is repainted from a description without what caused the fault")

# the rewriter is unavailable (quota spent): the description still changes, with every writing-bearing thing named off
def down(prompt, **kw):
    raise gem.QuotaWait(0, "spent")


gem.text = down
ep = Ep()
runner.step_vision(ep, {"round": 0})
img = json.load(open(ep.path("plan.json")))["scenes"][0]["image"]
assert img != IMAGE and img.startswith(IMAGE) and "unmarked" in img, img
print("PASS without the rewriter, the description gains a plain, unmarked clause")

# a rewrite that lost the scene (empty, or a one-liner) is refused
gem.text = lambda prompt, **kw: "A man."
ep = Ep()
runner.step_vision(ep, {"round": 0})
img = json.load(open(ep.path("plan.json")))["scenes"][0]["image"]
assert img.startswith(IMAGE), img
print("PASS a rewrite that loses the scene is refused")

# new stories never ask for the things the painter letters
from pipeline import story  # noqa: E402
for w in ("name tag", "badge", "poster", "book cover"):
    assert w in story.SCENES, w
print("PASS the scene writer keeps name tags, badges, posters and book covers out of pictures")
print("ALL REPAINT TESTS PASSED")
