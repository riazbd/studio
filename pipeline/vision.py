"""The studio's eyes: Gemini, four scenes per call so an episode's ~36 scenes take ~9 calls of the day's allowance and
no GPU time. Gemini sees every candidate picture of each scene (and the cast's reference portraits), rejects painted
weather, text, broken anatomy, wrong-looking characters and walking poses, chooses the best, and reads the chosen
picture's physics for the engine. A scene whose answer is missing or unreadable is asked again on its own; if that
still fails it gets the least bad picture (flagged) and an empty description, which the engine treats as a still
scene. Only a spent allowance (QuotaWait) stops the step, and then it resumes from judged.json."""
import os
import sys

from . import gem
from .config import VISION_MODEL

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spike"))
from scene_understand import SCHEMA_PROMPT  # noqa: E402

BATCH = 4

RULES = """You are the art director and physics supervisor of an illustrated story film. Below are several SCENES. Each
scene has an intended picture and CANDIDATE images, labelled "<scene> candidate <i>". Reference portraits of the cast,
if any, are labelled by name. Judge each scene on its own.

For each candidate check these faults:
- painted falling rain/snow/lightning (must be absent: the engine adds weather)
- text, letters, signs or logos; a paper border or frame
- broken anatomy (extra/missing fingers or limbs, malformed or merged faces or bodies)
- a person caught mid-walk, run or jump (a still picture cannot move)
- painted steam or smoke wisps (the engine animates those; painted ones freeze)
Score: characters match their reference portraits and fixed looks (hair colour and cut, face, clothes) 1-10; matches
the intended picture 1-10; beauty and composition 1-10.
Choose the best candidate with none of the faults (or -1 if every candidate has a fault) and name the least bad one.
For the chosen candidate (or, if -1, the least bad one) write "desc" for the physics engine with the schema below.
All boxes and points are fractions 0..1 of the picture's width and height.

Answer JSON only, one key per scene name:
{"scene_001": {"candidates": [{"i": 0, "faults": ["..."], "likeness_1_10": 7, "match_1_10": 7, "beauty_1_10": 7}],
               "chosen": 0, "least_bad": 0, "desc": {...the physics schema...}}, ...}

THE PHYSICS SCHEMA (for "desc"):
"""


def log(*a):
    print("vision", *a, flush=True)


REPAINT = """A painter turned the picture description below into paintings, and every painting was rejected for these
faults:
{faults}

DESCRIPTION:
{image}

Rewrite the description so the painter cannot make those faults again. The painter letters anything that usually
carries writing, so remove such things or make them plain: clothes are plain and unmarked (no name tag, badge, patch
or logo), vehicles have no number plate, lettering or grille badge, walls are bare or carry only unframed texture (no
poster, map, notice, calendar or framed picture), papers and books are closed or face down or left out, no signs,
labels, screens or clocks with numbers. For broken anatomy, hide the hands or show the person from further away. Keep
the scene's people, place, moment, light and mood; keep every named character and their look. Answer with the new
description only, one paragraph."""

PLAIN = (" Everything in the picture is plain and unmarked: plain clothes with no name tag, badge or patch, bare walls "
         "with no poster, map or notice, papers and books closed or face down, no signs or labels anywhere.")


def rewrite(image, faults):
    """A rejected scene's description, rewritten so its faults cannot come back (the painter, given the same words,
    paints the same name tag again). Without the rewriter, or with a rewrite that lost the scene, a plain clause is
    added to the old words instead."""
    faults = [str(f) for f in faults if f]
    try:
        new = gem.text(REPAINT.format(faults="\n".join(f"- {f}" for f in faults) or "- (none named)", image=image),
                       temperature=0.4, max_tokens=2000)
        new = " ".join(str(new or "").split())
        if len(new.split()) >= max(12, len(image.split()) // 3):
            return new
        log("rewrite refused (it lost the scene):", new[:120])
    except Exception as e:
        log("rewrite unavailable:", str(e)[:160])
    return image.rstrip() + PLAIN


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


def _ask(items, cast, refs, backup=None):
    """items: [(name, scene, cands)] -> raw {name: verdict} from one call (Gemini, or NVIDIA's free vision model)."""
    looks = {c["name"]: c["look"] for c in cast or []}
    who = sorted({n for _, s, _ in items for n in (s.get("characters") or []) if n in looks and n in refs})
    parts = [{"text": RULES + SCHEMA_PROMPT}]
    for n in who:
        parts += [{"text": f"Reference portrait of {n}:"}, gem._jpeg(refs[n], 768)]
    for name, s, cands in items:
        chars = [n for n in (s.get("characters") or []) if n in looks]
        cast_txt = "; ".join(f"{n}: {looks[n]}" for n in chars) or "no named character needs to appear"
        parts.append({"text": f"\n=== SCENE {name} ===\nIntended picture: {s.get('image', '')[:900]}\n"
                              f"Characters and their fixed looks: {cast_txt}\n{len(cands)} candidates follow."})
        for i, c in enumerate(cands):
            parts += [{"text": f"{name} candidate {i}:"}, gem._jpeg(c, 1280)]
    parts.append({"text": "Now answer the JSON for scenes: " + ", ".join(n for n, _, _ in items)})
    if backup:
        out = gem._chat(backup, [{"role": "user", "content": gem.to_openai(parts, flat=backup == "mistral")}],
                        temperature=0.2, max_tokens=32000, timeout=900)   # it thinks first: 3-11k tokens of thought
        r = gem._json(out)
    else:
        body = {"contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 32000, "responseMimeType": "application/json"}}
        out = gem._call(VISION_MODEL, body)
        r = gem._json("".join(p.get("text", "") for p in out if not p.get("thought")))
    return r if isinstance(r, dict) else {}


def _clean(r, cands):
    if not isinstance(r, dict) or _index(r.get("chosen"), len(cands)) is None:
        return None
    least = _index(r.get("least_bad"), len(cands))
    r["least_bad"] = least if least is not None and least >= 0 else 0
    r["desc"] = _norm_boxes(r.get("desc") if isinstance(r.get("desc"), dict) else {})
    return r


_gemini_out = False          # Gemini's allowance is spent for this run: the rest goes to the backup


def _one(name, s, cands, cast, refs):
    """One scene on its own: Gemini unless it is spent, then NVIDIA. None if neither gives a readable verdict."""
    global _gemini_out
    order = [b for b in (None, "nvidia-vl", "mistral") if not (b is None and _gemini_out)
             and (b is None or gem.env().get(gem.PROVIDERS[b][1]))]
    for backup in order:
        for attempt in range(2 if backup else 1):      # a backup's answer is sampled: a broken one is asked again once
            try:
                r = _clean(_ask([(name, s, cands)], cast, refs, backup=backup).get(name), cands)
                if r is not None:
                    return r
            except gem.StepTimeout:
                raise
            except gem.QuotaWait:
                _gemini_out = True
                log("Gemini is spent for today; NVIDIA's vision model takes over")
                break
            except Exception as e:
                log(name, backup or "Gemini", "answer unusable:", str(e)[:200])
                if "refused the key" in str(e):
                    break
    return None


def judge_batch(items, cast, refs):
    """items: [(name, scene, cands)] -> ({name: verdict with chosen/least_bad/desc}, stop). Never fails on a bad
    answer or a spent allowance (NVIDIA's free vision model takes over). `stop` is only a StepTimeout met partway: the
    verdicts already read are still returned so the step can save them."""
    global _gemini_out
    got, raw = {}, {}
    if not _gemini_out:
        try:
            raw = _ask(items, cast, refs)
        except gem.StepTimeout as e:
            return got, e
        except gem.QuotaWait:
            _gemini_out = True
            log("Gemini is spent for today; NVIDIA's vision model takes over")
        except Exception as e:
            log("batch answer unusable:", str(e)[:200])
    alone = [(n, s, c) for n, s, c in items if _clean(raw.get(n), c) is None]
    solo, stop = {}, None
    if alone:                              # the scenes Gemini did not answer, side by side (a backup takes minutes each)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(len(alone)) as ex:
            futs = {n: ex.submit(_one, n, s, c, cast, refs) for n, s, c in alone}
        for n, f in futs.items():
            try:
                solo[n] = f.result()
            except gem.StepTimeout as e:
                stop = e
    for name, s, cands in items:
        r = _clean(raw.get(name), cands)
        if r is None:
            if name not in solo:           # its own call ran out of time: left for the next run
                continue
            r = solo[name]
        if r is None:
            log(name, "no readable verdict; least bad picture taken, scene stays still")
            r = {"chosen": -1, "least_bad": 0, "desc": {}, "unread": True}
        got[name] = r
    return got, stop
