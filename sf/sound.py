"""Sound design plan for a film: an ambience bed per scene and a few spot effects, picked from the Sonniss
library index (sf.sfx) by the LLM, with the best word match as the fallback."""
import json

from sf import llm, sfx
from sf.script import prompt

SPOT_DELAY = 0.3   # a spot effect lands just after its shot starts
MAX_SPOT_S = 12.0


def scenes(beats: list[dict], windows) -> list[dict]:
    """Runs of beats in one place; the cue is the first ambience line of the run (or the place name)."""
    out = []
    for b, (s, e) in zip(beats, windows):
        key = b.get("location") or b.get("ambience") or ""
        if out and out[-1]["key"] == key:
            out[-1]["end"] = e
            out[-1]["cue"] = out[-1]["cue"] or b.get("ambience", "")
            continue
        out.append({"key": key, "start": s, "end": e, "cue": b.get("ambience") or b.get("location", "")})
    return [sc for sc in out if sc["cue"]]


def plan(beats: list[dict], windows, index: list[dict]) -> dict:
    scs = scenes(beats, windows)
    bed_opts = [sfx.search(index, sc["cue"], k=8, bed=True) for sc in scs]
    spot_beats = [(b, s) for b, (s, _) in zip(beats, windows) if b.get("sfx")]
    spot_opts = [[e for e in sfx.search(index, b["sfx"], k=8) if e["dur"] <= MAX_SPOT_S][:6] for b, _ in spot_beats]
    picks = {"beds": [0] * len(scs), "spots": [0] * len(spot_beats)}
    if any(bed_opts) or any(spot_opts):
        lines = []
        for i, (sc, opts) in enumerate(zip(scs, bed_opts)):
            lines.append(f"Scene {i}: {sc['cue']}")
            lines += [f"  {k}: {e['file'].split('_', 2)[-1]} ({e['dur']:.0f} s)" for k, e in enumerate(opts)]
        for i, ((b, _), opts) in enumerate(zip(spot_beats, spot_opts)):
            lines.append(f"Spot {i} (shot: {b.get('image', '')[:80]}): {b['sfx']}")
            lines += [f"  {k}: {e['file'].split('_', 2)[-1]} ({e['dur']:.1f} s)" for k, e in enumerate(opts)]
        try:
            res = llm.complete(prompt("sound", cues="\n".join(lines)), json_schema={}, temperature=0.2)
            for key in ("beds", "spots"):
                got = res.get(key) if isinstance(res, dict) else None
                if isinstance(got, list) and len(got) == len(picks[key]):
                    picks[key] = [int(x) for x in got]
        except (llm.LLMError, ValueError, TypeError) as e:
            print("sound picks unavailable, using best matches:", e)
    beds = [{"file": opts[p]["file"], "start": sc["start"], "end": sc["end"]}
            for sc, opts, p in zip(scs, bed_opts, picks["beds"]) if opts and 0 <= p < len(opts)]
    spots = [{"file": opts[p]["file"], "at": round(s + SPOT_DELAY, 2)}
             for (_, s), opts, p in zip(spot_beats, spot_opts, picks["spots"]) if opts and 0 <= p < len(opts)]
    return {"beds": beds, "spots": spots}


def dumps(p: dict) -> str:
    return json.dumps(p, indent=1)
