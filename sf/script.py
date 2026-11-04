"""Narration and beat plan for one video, validated before anything is rendered.

    python -m sf.script --kind short --dry     # live smoke test: pick a story, print a plan
"""
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from string import Template

from sf import llm
from sf.timeline import tokens  # noqa: F401 - re-exported for callers

PROMPTS = Path(__file__).parent / "prompts"
WORDS = {"short": (90, 130), "long": (1100, 1600)}
BEAT_WORDS = {"short": (2, 12), "long": (4, 28)}
ANIMATE_FRAC = (0.25, 0.45)
# one Wan clip is at most 81 frames (~5 s, ~6.6 s with stretch and hold); longer beats get a slow pan instead
MAX_ANIMATED_WORDS = 14
FRAMINGS = {"close", "medium", "wide"}
# Words the image and video models draw literally when they're meant as metaphors (the spike drew a spider).
FIGURATIVE = re.compile(r"\b(spider\w*|snak(?:e|es|ed|ing)|bleed\w*|bled|explod\w*|swallow\w*|devour\w*)\b", re.I)
SHORT_FORMAT = ("This is a vertical Short: each beat covers 3 to 9 words (2 to 3 seconds), split at natural phrase "
                "breaks, so a new picture appears every 2 to 3 seconds.")
LONG_FORMAT = ("This is one chapter of a long horizontal video: each beat covers 9 to 20 words (4 to 8 seconds). "
               "Mark about one beat in three \"animate\": true; an animated beat covers at most 14 words. "
               "Use beat ids $prefix01, $prefix02, ...")


class PlanError(ValueError):
    def __init__(self, msg, problems=()):
        super().__init__(msg)
        self.problems = list(problems)


@dataclass
class Beat:
    id: str
    words: str
    cast: list[str]
    image: str
    motion: str
    animate: bool = True
    framing: str = "medium"
    chapter: int = 0


@dataclass
class Script:
    title: str
    kind: str
    narration: str
    cast: dict[str, dict]  # key -> {"desc": ..., "label": ...}
    beats: list[Beat]
    music: str | list[str] = ""  # one caption for a Short, one per chapter for a long video
    chapters: list[str] = field(default_factory=list)
    true_story: bool = False
    teaser_of: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Script":
        return cls(**{**d, "beats": [Beat(**b) for b in d["beats"]]})


def prompt(name: str, **values) -> str:
    return Template((PROMPTS / f"{name}.txt").read_text(encoding="utf-8")).safe_substitute(**values)


# ---------- validation ----------

def _check_beats(beats: list[Beat], narration: str, cast: dict, kind: str) -> None:
    joined = " ".join(b.words for b in beats)
    if tokens(joined) != tokens(narration):
        a, b = tokens(joined), tokens(narration)
        i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        raise PlanError(f"beat words don't match the narration at word {i}: beats say {' '.join(a[i:i + 6])!r}, "
                        f"narration says {' '.join(b[i:i + 6])!r}")
    lo, hi = BEAT_WORDS[kind]
    for bt in beats:
        n = len(tokens(bt.words))
        if not lo <= n <= hi:
            raise PlanError(f"beat {bt.id} has {n} words; {kind} beats need {lo}-{hi}")
        for name in bt.cast:
            if name not in cast:
                raise PlanError(f"beat {bt.id} uses unknown cast member {name!r}")
        if bt.framing not in FRAMINGS:
            raise PlanError(f"beat {bt.id} framing {bt.framing!r} is not close/medium/wide")
        for m in FIGURATIVE.finditer(f"{bt.image} {bt.motion}"):
            stem = m.group(1).lower()[:5]
            if stem not in narration.lower():
                raise PlanError(f"beat {bt.id} uses {m.group(1)!r}, which a model draws literally",
                                [{"beat": bt.id, "phrase": m.group(1), "fix": ""}])
    for i in range(len(beats) - 2):
        run = beats[i:i + 3]
        if all(b.framing == "close" for b in run) and set.intersection(*(set(b.cast) for b in run)):
            raise PlanError(f"beats {run[0].id}-{run[2].id}: three close shots of the same character in a row")


def _lint(sc: Script) -> None:
    shots = "\n".join(json.dumps({"beat": b.id, "words": b.words, "cast": b.cast, "image": b.image,
                                  "motion": b.motion}, ensure_ascii=False) for b in sc.beats)
    res = llm.complete(prompt("lint", shots=shots), json_schema={"problems": []}, temperature=0.2)
    problems = [p for p in llm.keyed(res, "problems").get("problems", []) if isinstance(p, dict) and p.get("phrase")]
    if problems:
        raise PlanError("prompt lint: " + "; ".join(f"{p.get('beat')}: {p['phrase']!r}" for p in problems), problems)


def validate(sc: Script, lint: bool = True) -> None:
    n = len(tokens(sc.narration))
    lo, hi = WORDS[sc.kind]
    if not lo <= n <= hi:
        raise PlanError(f"narration has {n} words; a {sc.kind} needs {lo}-{hi} words")
    _check_beats(sc.beats, sc.narration, sc.cast, sc.kind)
    if sc.kind == "long":
        frac = sum(b.animate for b in sc.beats) / len(sc.beats)
        if not ANIMATE_FRAC[0] <= frac <= ANIMATE_FRAC[1]:
            raise PlanError(f"{frac:.0%} of beats animate; long videos need 25-45%")
    if lint:
        _lint(sc)


# ---------- writing ----------

def _beats_from(res, chapter: int) -> list[Beat]:
    out = []
    for b in res["beats"]:
        out.append(Beat(id=str(b["id"]), words=str(b["words"]).strip(),
                        cast=[str(c).strip().lower() for c in (b.get("cast") or [])],
                        image=str(b["image"]), motion=str(b.get("motion", "")), animate=bool(b.get("animate", True)),
                        framing=str(b.get("framing", "medium")).lower(), chapter=chapter))
    return out


def _cast_text(cast: dict) -> str:
    return "\n".join(f"- {k.upper()}: {v['desc']}" for k, v in cast.items()) or "(no characters)"


def _plan_chunk(narration: str, cast: dict, kind: str, chapter: int, attempts: int = 3) -> list[Beat]:
    rules = SHORT_FORMAT if kind == "short" else Template(LONG_FORMAT).substitute(prefix=f"c{chapter + 1}b")
    feedback, last = "", None
    for _ in range(attempts):
        res = llm.complete(prompt("beats", format_rules=rules, narration=narration, cast=_cast_text(cast),
                                  feedback=feedback), json_schema={"beats": []}, temperature=0.7)
        res = llm.keyed(res, "beats")
        try:
            beats = _beats_from(res, chapter)
            _check_beats(beats, narration, cast, kind)
            return beats
        except (PlanError, KeyError, TypeError) as e:
            last = e
            feedback = f"\nYour previous attempt was rejected: {e}. Fix that.\n"
    raise PlanError(f"beat plan failed after {attempts} attempts: {last}")


def _apply_fixes(sc: Script, problems: list[dict]) -> bool:
    fixed = False
    by_id = {b.id: b for b in sc.beats}
    for p in problems:
        b, phrase, fix = by_id.get(p.get("beat")), p.get("phrase", ""), p.get("fix", "")
        if b and phrase and fix:
            for f in ("image", "motion"):
                if phrase in getattr(b, f):
                    setattr(b, f, getattr(b, f).replace(phrase, fix))
                    fixed = True
    return fixed


def _balance_animate(beats: list[Beat]) -> None:
    """Long videos: keep the LLM's choices but bring the animated share into 25-45% (target 35%)."""
    n = len(beats)
    for b in beats:
        if len(tokens(b.words)) > MAX_ANIMATED_WORDS:
            b.animate = False
    on = [b for b in beats if b.animate]
    lo, hi = int(n * ANIMATE_FRAC[0]) + 1, int(n * ANIMATE_FRAC[1])
    if len(on) > hi:
        keep = {id(on[round(i * len(on) / hi)]) for i in range(hi)}
        for b in on:
            b.animate = id(b) in keep
    elif len(on) < lo:
        off = [b for b in beats if not b.animate and len(tokens(b.words)) <= MAX_ANIMATED_WORDS]
        need = min(len(off), round(n * 0.35) - len(on))
        for i in range(need):
            off[round(i * len(off) / need)].animate = True


def _draft(story: dict, kind: str) -> dict:
    teaser = ("This Short teases a long video on the channel: tell the single most moving moment of the story, and "
              "make the last sentence \"The full story is on the channel.\"" if story.get("teaser_of") else "")
    d = llm.complete(prompt(f"script_{kind}", title=story["title"], summary=story.get("summary", ""),
                            true_story=story.get("true_story", False), teaser=teaser,
                            sources=(story.get("sources") or "none, this is a folktale or original tale")[:8000]),
                     json_schema={}, temperature=0.9)
    if kind == "long":
        chapters = d["chapters"]
        d["narration"] = " ".join(c["narration"].strip() for c in chapters)
    if story.get("true_story"):
        fc = llm.complete(prompt("factcheck", narration=_chapter_text(d, kind), sources=story.get("sources", "")),
                          json_schema={}, temperature=0.2)
        if kind == "long" and len(fc.get("chapters") or []) == len(d["chapters"]):
            for c, text in zip(d["chapters"], fc["chapters"]):
                c["narration"] = text.strip()
            d["narration"] = " ".join(c["narration"] for c in d["chapters"])
        elif kind == "short" and fc.get("narration"):
            d["narration"] = fc["narration"].strip()
    return d


def _chapter_text(d: dict, kind: str) -> str:
    if kind == "short":
        return d["narration"]
    return "\n\n".join(f"Chapter {i + 1}: {c['narration']}" for i, c in enumerate(d["chapters"]))


def _resize(d: dict, kind: str, n: int) -> dict:
    lo, hi = WORDS[kind]
    target = (lo + hi) // 2
    text = d["narration"] if kind == "short" else json.dumps([c["narration"] for c in d["chapters"]], ensure_ascii=False)
    change = f"remove about {n - target} words" if n > hi else f"add about {target - n} words"
    res = llm.complete(prompt("resize", kind=kind, n=n, lo=lo + 5, hi=hi - 5, target=target, text=text, change=change),
                       json_schema={}, temperature=0.5)
    if kind == "short":
        d["narration"] = str(res.get("narration", d["narration"])).strip()
    elif len(res.get("chapters") or []) == len(d["chapters"]):
        for c, t in zip(d["chapters"], res["chapters"]):
            c["narration"] = str(t).strip()
        d["narration"] = " ".join(c["narration"] for c in d["chapters"])
    return d


def write(story: dict, kind: str) -> Script:
    d = _draft(story, kind)
    lo, hi = WORDS[kind]
    for _ in range(4):
        n = len(tokens(d["narration"]))
        if lo <= n <= hi:
            break
        d = _resize(d, kind, n)
    else:
        n = len(tokens(d["narration"]))
        if not lo <= n <= hi:
            raise PlanError(f"narration has {n} words; a {kind} needs {lo}-{hi} words")
    cast = {k.lower(): v if isinstance(v, dict) else {"desc": str(v), "label": "the " + k}
            for k, v in d["cast"].items()}
    if kind == "short":
        beats = _plan_chunk(d["narration"], cast, kind, 0)
        music, chapters = d.get("music", ""), []
    else:
        beats = [b for i, c in enumerate(d["chapters"]) for b in _plan_chunk(c["narration"], cast, kind, i)]
        _balance_animate(beats)
        music, chapters = [c.get("music", "") for c in d["chapters"]], [c["title"] for c in d["chapters"]]
    sc = Script(title=d.get("title") or story["title"], kind=kind, narration=d["narration"], cast=cast, beats=beats,
                music=music, chapters=chapters, true_story=bool(story.get("true_story")),
                teaser_of=story.get("teaser_of"))
    try:
        validate(sc)
    except PlanError as e:
        if not (e.problems and _apply_fixes(sc, e.problems)):
            raise
        validate(sc, lint=False)
    return sc


if __name__ == "__main__":
    import argparse

    from sf import runtime, story as story_mod
    from sf.state import VideoStore

    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", default="short")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    st = story_mod.pick(a.kind, VideoStore(runtime.cfg().data_dir / "videos"))
    print(json.dumps(st, indent=1, ensure_ascii=False)[:1500])
    print(json.dumps(write(st, a.kind).to_dict(), indent=1, ensure_ascii=False))
