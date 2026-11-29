"""Offline checks for the story length guard: a short rewrite gets one expansion pass, a long one none.

Run: python tests/test_story_length.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import gem, story

BRIEF = {"title": "T", "logline": "L", "question": "Q", "reveal": "R", "beats": [], "cast": [], "world": {}}
calls = []


def words(n):
    return "Title\n\n" + "word " * n


def short_then_expand(prompt, **kw):
    if "continuity and realism editor" in prompt:
        calls.append("check")
        return words(2601)
    if "choose which of two drafts" in prompt:
        calls.append("pick")
        return {"better": "B", "why": "w"}
    if "Expand it" in prompt:
        calls.append("expand")
        return words(2600)
    if "toughest story editor" in prompt:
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
    if "continuity and realism editor" in prompt:
        return words(900)                     # a summary, not the story: must be refused
    if "choose which of two drafts" in prompt:
        return {"better": "A"}
    return words(2700)


gem.text = check_shrinks
_, _, final = story.write(BRIEF, words="2600-2900")
assert len(final.split()) > 2600
print("PASS a continuity check that loses the story is ignored")

print("\nALL STORY LENGTH TESTS PASSED")
