"""The studio's eyes. For each scene, one local model sees every candidate picture (and the cast's reference
portraits): it rejects painted weather, text, broken anatomy, wrong-looking characters and walking poses, chooses the
best, and reads the chosen picture's physics for the engine. A finished clip is watched for anything fake (advisory:
the owner is told)."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
from vlm_local import ask_local  # noqa: E402
from scene_understand import SCHEMA_PROMPT  # noqa: E402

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
{"candidates": [{"i": 0, "faults": ["..."], "likeness_1_10": n, "match_1_10": n, "beauty_1_10": n}],
 "chosen": i or -1, "least_bad": i, "desc": {"THE_PHYSICS_SCHEMA"}}

THE PHYSICS SCHEMA (for "desc"):
{THE_PHYSICS_SCHEMA}"""


def _norm_boxes(d):
    for r in (d or {}).get("regions", []):
        b = r.get("box")
        if isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b) and max(b) > 1.5:
            r["box"] = [min(1.0, max(0.0, v / 1000)) for v in b]
    for key in ("light_sources",):
        for l in (d or {}).get(key, []) or []:
            for c in ("x", "y"):
                if isinstance(l.get(c), (int, float)) and l[c] > 1.5:
                    l[c] = min(1.0, l[c] / 1000)
    return d


def judge_scene(scene, cands, cast, refs):
    """cands: candidate image paths; refs: {name: portrait path} of the characters in this scene."""
    looks = {c["name"]: c["look"] for c in cast}
    who = [n for n in scene.get("characters") if n in looks]
    cast_txt = ("Characters in this picture and their fixed looks: " + "; ".join(f"{n}: {looks[n]}" for n in who)) if who else "No named character needs to appear."
    ref_names = [n for n in who if n in refs]
    refs_txt = (f"; the images after them are reference portraits of {', '.join(ref_names)} (in that order)") if ref_names else ""
    prompt = JUDGE.replace("{THE_PHYSICS_SCHEMA}", SCHEMA_PROMPT)
    prompt = prompt.replace("{want}", scene["image"][:900]).replace("{cast}", cast_txt)
    prompt = prompt.replace("{n}", str(len(cands))).replace("{last}", str(len(cands) - 1)).replace("{refs}", refs_txt)
    images = list(cands) + [refs[n] for n in ref_names]
    r = ask_local(images, prompt, max_new_tokens=1500)
    r["desc"] = _norm_boxes(r.get("desc") or {})
    return r


def fake_check(clips):
    """clips: list of (name, small mp4) watched in one call -> {name: verdict}. One frame per clip is the advisory
    look; the verdict keys by the clip's name."""
    verdicts = {}
    for name, mp4 in clips:
        tmp = mp4.replace(".mp4", "_frame.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2", "-i", mp4,
                        "-vf", "scale=854:480", "-frames:v", "1", "-q:v", "2", tmp], check=True)
        prompt = ("You will see this short cozy animated shot, made from ONE painted still image. The motion "
                   "(rain, snow, wind, water, clouds, light, particles) is added by a physics engine.\n\n" +
                  '\n\nAnswer JSON only: {"faults": ["..."], "realism_1_10": n, "pass": true|false}.')
        r = ask_local([tmp], prompt, max_new_tokens=800)
        verdicts[name] = {"faults": r.get("faults") or [], "realism_1_10": r.get("realism_1_10") or 0,
                          "pass": bool(r.get("pass"))}
    return verdicts
