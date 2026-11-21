"""Gemini's eyes. For each scene, one call sees every candidate picture (and the cast's reference portraits): it rejects
painted weather, text, broken anatomy, wrong-looking characters and walking poses, chooses the best, and reads the
chosen picture's physics for the engine. A finished clip is watched for anything fake (advisory: the owner is told)."""
import json
import os
import sys

from . import gem

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
from scene_understand import SCHEMA_PROMPT  # noqa: E402
from fake_check import FAKE_PROMPT  # noqa: E402

JUDGE = """You are the art director and physics supervisor of an illustrated story film.
The intended picture: "{want}"
{cast}
The first {n} images are CANDIDATES 0..{last} for this scene{refs}.

PART 1. For each candidate decide:
- painted falling rain/snow/lightning (must be false: the engine adds weather), text/letters/signs/logos (must be false),
  paper border or frame (false), broken anatomy (extra/missing fingers or limbs, malformed or merged faces/bodies),
  a person caught mid-walk/run/jump (a still picture cannot move: must be false),
  painted steam/smoke wisps (the engine animates those; painted ones freeze: must be false),
  characters match their reference portraits and fixed looks (hair colour and cut, face, clothes), 1-10,
  matches the intended picture 1-10, beauty and composition 1-10.
PART 2. Choose the best candidate that has none of the faults (or -1 if every candidate has a fault).
PART 3. For the chosen candidate (or, if -1, the least bad one), describe it for the physics engine with the schema below.
All boxes and points are fractions 0..1 of the picture's width and height.

Answer JSON only:
{{"candidates": [{{"i": 0, "faults": ["..."], "likeness_1_10": n, "match_1_10": n, "beauty_1_10": n}}],
 "chosen": i or -1, "least_bad": i, "desc": {{ ...the physics schema... }}}}

THE PHYSICS SCHEMA (for "desc"):
{schema}"""


def _norm_boxes(d):
    for r in (d or {}).get("regions", []):
        b = r.get("box")
        if isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b) and max(b) > 1.5:
            r["box"] = [min(1.0, max(0.0, x / 1000)) for x in b]
    for key in ("light_sources",):
        for l in (d or {}).get(key, []):
            for c in ("x", "y"):
                if isinstance(l.get(c), (int, float)) and l[c] > 1.5:
                    l[c] = min(1.0, l[c] / 1000)
    return d


def judge_scene(scene, cands, cast, refs):
    """cands: candidate image paths; refs: {name: portrait path} of the characters in this scene."""
    looks = {c["name"]: c["look"] for c in cast}
    who = [n for n in scene.get("characters", []) if n in looks]
    cast_txt = ("Characters in this picture and their fixed looks: " + "; ".join(f"{n}: {looks[n]}" for n in who)) if who else "No named character needs to appear."
    ref_names = [n for n in who if n in refs]
    refs_txt = (f"; the images after them are reference portraits of {', '.join(ref_names)} (in that order)") if ref_names else ""
    prompt = JUDGE.format(want=scene["image"][:900], cast=cast_txt, n=len(cands), last=len(cands) - 1, refs=refs_txt,
                          schema=SCHEMA_PROMPT)
    r = gem.text(prompt, temperature=0.2, max_tokens=12000, json_mode=True, images=list(cands) + [refs[n] for n in ref_names])
    r["desc"] = _norm_boxes(r.get("desc") or {})
    return r


def fake_check(clips):
    """clips: list of (name, small mp4) watched in one call -> {name: verdict}."""
    names = [n for n, _ in clips]
    prompt = (f"You will see {len(clips)} separate clips, in this order: {', '.join(names)}. Judge EACH clip on its own.\n\n" + FAKE_PROMPT +
              '\n\nAnswer JSON only: {"<clip name>": {"faults": [...], "realism_1_10": n, "pass": true|false}, ...}')
    import base64
    parts = [{"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(open(p, "rb").read()).decode()}} for _, p in clips]
    body_prompt = prompt
    # gem.text takes one video; for several, call the low level with all parts
    cfg = {"temperature": 0.2, "maxOutputTokens": 8000, "responseMimeType": "application/json"}
    out = gem._call(gem.VISION_MODEL, {"contents": [{"role": "user", "parts": parts + [{"text": body_prompt}]}], "generationConfig": cfg})
    return gem._json("".join(p.get("text", "") for p in out if not p.get("thought")))
