"""Offline checks for the story length guard: a short rewrite gets one expansion pass, a long one none.

Run: python tests/test_story_length.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import config, gem, story

BRIEF = {"title": "T", "logline": "L", "question": "Q", "reveal": "R", "beats": [], "cast": [], "world": {}}
calls = []


def words(n):
    return "Title\n\n" + "word " * n


def short_then_expand(prompt, **kw):
    if "fact-checker" in prompt:
        calls.append("check")
        return words(2601)
    if "choose which of two drafts" in prompt:
        calls.append("pick")
        return {"better": "B", "why": "w"}
    if "Expand it" in prompt:
        calls.append("expand")
        return words(2600)
    if "toughest editor" in prompt:
        calls.append("notes")
        return "notes"
    if "Rewrite this story" in prompt:
        calls.append("rewrite")
        return words(1500)
    calls.append("draft")
    return words(2000)


gem.text = short_then_expand
draft, notes, final = story.write(BRIEF, words="2600-2900")
assert calls == ["draft", "draft", "pick", "notes", "rewrite", "expand", "check"], calls
assert len(final.split()) >= 2600
print("PASS a short rewrite gets one expansion pass")


def long_enough(prompt, **kw):
    if "choose which of two drafts" in prompt:
        return {"better": "A"}
    if "Expand it" in prompt:
        calls.append("expand")
        return words(2800)
    return words(2700)


calls.clear()
gem.text = long_enough
story.write(BRIEF, words="2600-2900")
assert "expand" not in calls
print("PASS a long enough story is left alone")


def check_shrinks(prompt, **kw):
    if "fact-checker" in prompt:
        return words(900)                     # a summary, not the story: must be refused
    if "choose which of two drafts" in prompt:
        return {"better": "A"}
    return words(2700)


gem.text = check_shrinks
_, _, final = story.write(BRIEF, words="2600-2900")
assert len(final.split()) > 2600
print("PASS a continuity check that loses the story is ignored")

# the fact check may cut unsupported claims; if that leaves the story far too short, it is written again later
def check_cuts_below(prompt, **kw):
    if "fact-checker" in prompt:
        return words(1700)                    # 0.89 of 1900: a real cut, but the film would be 11 minutes
    if "choose which of two drafts" in prompt:
        return {"better": "A"}
    return words(1900)


gem.text = check_cuts_below
try:
    story.write(BRIEF, words="2600-2900")
    raise SystemExit("FAIL: a story cut far below length by the fact check must not go to production")
except gem.QuotaWait:
    print("PASS a story the fact check leaves far too short is written again later")

from pipeline import config
assert config.TTS_VOICE == "Algenib"
print("PASS the narrator is Algenib (the owner's pick, 7 Dec 2026)")
print("\nALL STORY LENGTH TESTS PASSED")
