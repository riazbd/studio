"""The studio's eyes (Qwen2.5-VL-7B on the Kaggle GPU). For each scene, one question sees every candidate picture (and
the cast's reference portraits) and chooses: no painted weather, text, broken anatomy, wrong-looking characters or
walking poses. A second, separate question reads the chosen picture's physics for the engine. Two small answers are
far more reliable from a 7B model than one huge one, and a scene whose answer still cannot be read never stops the
step: it gets the least bad picture (flagged) and an empty description, which the engine treats as a still scene."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
from vlm_local import ask_local  # noqa: E402
from scene_understand import SCHEMA_PROMPT  # noqa: E402
from fake_check import FAKE_PROMPT  # noqa: E402

JUDGE = """You are the art director of an illustrated story film.
The intended picture: "{want}"
{cast}
The first {n} images are CANDIDATES 0..{last} for this scene{refs}.

For each candidate check these faults:
- painted falling rain/snow/lightning (the engine adds weather)
- text, letters, signs or logos
- a paper border or frame
- broken anatomy (extra/missing fingers or limbs, malformed or merged faces or bodies)
- a person caught mid-walk, run or jump (a still picture cannot move)
- painted steam or smoke wisps
Also score: characters match their reference portraits and fixed looks (hair, face, clothes) 1-10; matches the
intended picture 1-10; beauty and composition 1-10.
Choose the best candidate with none of the faults, or -1 if every candidate has a fault. Name the least bad one too.

Answer with this JSON only, nothing else:
{"candidates": [{"i": 0, "faults": [], "likeness_1_10": 7, "match_1_10": 7, "beauty_1_10": 7}], "chosen": 0, "least_bad": 0}"""


def log(*a):
    print("vision", *a, flush=True)


def _ask(images, prompt, tokens):
    """Greedy first; if the answer cannot be read, two sampled tries. None when all three fail."""
    for i, sample in enumerate((False, True, True)):
        try:
            return ask_local(images, prompt, max_new_tokens=tokens, sample=sample)
        except Exception as e:
            log(f"answer {i + 1}/3 unreadable: {str(e)[:150]}")
    return None


def _norm_boxes(d):
    for r in (d or {}).get("regions", []) or []:
        b = r.get("box")
        if isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b) and max(b) > 1.5:
            r["box"] = [min(1.0, max(0.0, v / 1000)) for v in b]
    for l in (d or {}).get("light_sources", []) or []:
        for c in ("x", "y"):
            if isinstance(l.get(c), (int, float)) and l[c] > 1.5:
                l[c] = min(1.0, l[c] / 1000)
    return d


def _index(v, n):
    return v if isinstance(v, int) and not isinstance(v, bool) and -1 <= v < n else None


def judge_scene(scene, cands, cast, refs):
    """cands: candidate image paths; refs: {name: portrait path}. Never raises for an unreadable answer."""
    looks = {c["name"]: c["look"] for c in cast or []}
    who = [n for n in (scene.get("characters") or []) if n in looks]
    cast_txt = ("Characters in this picture and their fixed looks: " + "; ".join(f"{n}: {looks[n]}" for n in who)) if who else "No named character needs to appear."
    ref_names = [n for n in who if n in refs]
    refs_txt = (f"; the images after them are reference portraits of {', '.join(ref_names)} (in that order)") if ref_names else ""
    prompt = (JUDGE.replace("{want}", scene.get("image", "")[:900]).replace("{cast}", cast_txt)
              .replace("{n}", str(len(cands))).replace("{last}", str(len(cands) - 1)).replace("{refs}", refs_txt))
    r = _ask(list(cands) + [refs[n] for n in ref_names], prompt, 900) or {}
    chosen = _index(r.get("chosen"), len(cands))
    least = _index(r.get("least_bad"), len(cands))
    if chosen is None:                     # no readable verdict: take the least bad (or the first), flagged
        r["unread"] = True
        chosen = -1
    if least is None or least < 0:
        least = 0
    r["chosen"], r["least_bad"] = chosen, least
    pick = cands[chosen if chosen >= 0 else least]
    desc = _ask([pick], SCHEMA_PROMPT, 2500)
    if desc is None:
        log("physics description unreadable; the scene stays still")
    r["desc"] = _norm_boxes(desc or {})
    return r


def fake_check(clips):
    """clips: list of (name, small mp4) -> {name: verdict}. Advisory: one frame per clip, the GPU only."""
    verdicts = {}
    for name, mp4 in clips:
        tmp = mp4.replace(".mp4", "_frame.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2", "-i", mp4,
                        "-vf", "scale=854:480", "-frames:v", "1", "-q:v", "2", tmp], check=True)
        r = _ask([tmp], FAKE_PROMPT, 800) or {}
        verdicts[name] = {"faults": r.get("faults") or [], "realism_1_10": r.get("realism_1_10") or 0,
                          "pass": r.get("pass") if isinstance(r.get("pass"), bool) else None}
    return verdicts
