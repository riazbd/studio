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
WORDS = {"short": (90, 130), "long": (1400, 1900)}
BEAT_WORDS = {"short": (2, 12), "long": (4, 28)}
ANIMATE_FRAC = (0.0, 0.36)  # at most this share of a film is Wan video; the rest is slow camera moves on paintings
ANIMATE_TARGET = 0.3
# Wan melts and duplicates bodies in motion (owner, 2026-11-05: "faces melting, characters double and triple").
# Only motion that can't break a character is animated: effects in the world, or a blink / breath / sway.
SAFE_MOTION = {"fx", "subtle"}
# one Wan clip is at most 81 frames (~5 s, ~6.6 s with stretch and hold); longer beats get a slow pan instead
MAX_ANIMATED_WORDS = 14
FRAMINGS = {"close", "medium", "wide"}
CAMERAS = {"static", "push_in", "pull_out", "pan_left", "pan_right", "parallax"}
RUBRIC = ("hook", "clarity", "emotion", "spoken", "pacing", "fidelity", "originality")
CRITIC_ROUNDS = 2
# the host of every film: fixed descriptions, so the cast library reuses the same reference sheet forever
KEEPER = {"desc": "an old storyteller with a kind wrinkled face, a long white beard, small round spectacles, a deep "
                  "indigo hooded wool coat and a small brass lantern at his side", "label": "the old storyteller"}
HILL = {"desc": "a gentle green hilltop with one large round-crowned tree, a winding dirt path lined with small "
                "glowing paper lanterns, rolling hills below, a huge golden setting sun and a dusk sky fading to "
                "indigo"}
HOST_NOTES = {
    "Prologue": "This is the Prologue. It opens with the cold open (story scenes, the most gripping moment). The "
                "storyteller's host lines that follow are shown with KEEPER sitting under the tree at location "
                "\"hill\", lit by the sunset.",
    "Epilogue": "This is the Epilogue. Its last lines are the storyteller's closing thought: show KEEPER under the "
                "tree at location \"hill\"; the final shot is a wide shot of KEEPER and the tree as the sun sets.",
}
# Words the image and video models draw literally when they're meant as metaphors (the spike drew a spider).
FIGURATIVE = re.compile(r"\b(spider\w*|snak(?:e|es|ed|ing)|bleed\w*|bled|explod\w*|swallow\w*|devour\w*)\b", re.I)
SHORT_FORMAT = ("This is a vertical Short: each beat covers 3 to 9 words (2 to 3 seconds), split at natural phrase "
                "breaks, so a new picture appears every 2 to 3 seconds.")
LONG_FORMAT = ("This is one chapter of a long horizontal video: each beat covers 9 to 20 words (4 to 8 seconds). "
               "Mark at most one beat in three \"animate\": true (only \"fx\" or \"subtle\" motion); an "
               "animated beat covers at most 14 words. "
               "Use beat ids ${prefix}01, ${prefix}02, ...")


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
    location: str = ""
    expression: str = ""
    camera: str = "parallax"
    ambience: str = ""
    sfx: str = ""
    motion_kind: str = "action"  # fx | subtle | action; only fx and subtle are animated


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
    locations: dict[str, dict] = field(default_factory=dict)  # key -> {"desc": ...}
    bible: dict = field(default_factory=dict)
    critic: dict = field(default_factory=dict)  # the writers' room scores of the narration that was kept
    series: str = ""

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
            raise PlanError(f"{frac:.0%} of beats animate; films need {ANIMATE_FRAC[0]:.0%}-{ANIMATE_FRAC[1]:.0%}")
    if lint:
        _lint(sc)


# ---------- writing ----------

def _beats_from(res, chapter: int, locations: dict | None = None) -> list[Beat]:
    out = []
    for b in res["beats"]:
        cam = str(b.get("camera") or "parallax").lower().replace("-", "_").replace(" ", "_")
        loc = str(b.get("location") or "").strip().lower()
        kind = str(b.get("motion_kind") or "").strip().lower()
        kind = kind if kind in SAFE_MOTION else "action"
        w = b["words"]
        out.append(Beat(id=str(b["id"]), words=(" ".join(map(str, w)) if isinstance(w, list) else str(w)).strip(),
                        cast=[str(c).strip().lower() for c in (b.get("cast") or [])],
                        image=str(b["image"]), motion=str(b.get("motion", "")), animate=bool(b.get("animate", True)),
                        framing=str(b.get("framing", "medium")).lower(), chapter=chapter,
                        location=loc if locations and loc in locations else "",
                        expression=str(b.get("expression") or ""), camera=cam if cam in CAMERAS else "parallax",
                        ambience=str(b.get("ambience") or ""), sfx=str(b.get("sfx") or ""),
                        motion_kind=kind))
        out[-1].animate = out[-1].animate and kind in SAFE_MOTION
    return out


def _cast_text(cast: dict) -> str:
    return "\n".join(f"- {k.upper()}: {v['desc']}" for k, v in cast.items()) or "(no characters)"


def _locations_text(locations: dict) -> str:
    return "\n".join(f"- {k}: {v['desc']}" for k, v in locations.items()) or "(none)"


def _check_host(beats: list[Beat], title: str) -> None:
    if title in HOST_NOTES and not any("keeper" in b.cast for b in beats):
        raise PlanError(f"the {title} must show KEEPER (the storyteller) at location hill")


def _plan_chunk(narration: str, cast: dict, kind: str, chapter: int, attempts: int = 3,
                locations: dict | None = None, title: str = "") -> list[Beat]:
    rules = SHORT_FORMAT if kind == "short" else Template(LONG_FORMAT).substitute(prefix=f"c{chapter + 1}b")
    feedback, last = "", None
    for _ in range(attempts):
        res = llm.complete(prompt("beats", format_rules=rules, narration=narration, cast=_cast_text(cast),
                                  locations=_locations_text(locations or {}), chapter_note=HOST_NOTES.get(title, ""),
                                  feedback=feedback), json_schema={"beats": []}, temperature=0.7)
        res = llm.keyed(res, "beats")
        try:
            beats = _beats_from(res, chapter, locations)
            _check_beats(beats, narration, cast, kind)
            _check_host(beats, title)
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
    """Films: keep the LLM's safe-motion choices, at most 36% of beats; never force a beat to animate."""
    n = len(beats)
    for b in beats:
        if len(tokens(b.words)) > MAX_ANIMATED_WORDS:
            b.animate = False
    on = [b for b in beats if b.animate]
    hi = int(n * ANIMATE_FRAC[1])
    if len(on) > hi:
        keep = {id(on[round(i * len(on) / hi)]) for i in range(hi)}
        for b in on:
            b.animate = id(b) in keep


def from_segment(film: Script, i: int, j: int, teaser_of: str | None = None) -> Script:
    """A Short cut from a film: the narration of beats i..j, re-planned as fast vertical shots with the same cast
    and places (so the reference sheets are reused)."""
    seg = film.beats[i:j + 1]
    narration = " ".join(b.words for b in seg)
    names = {n for b in seg for n in b.cast}
    cast = {k: v for k, v in film.cast.items() if k in names}
    locations = {k: film.locations[k] for k in {b.location for b in seg} if k in film.locations}
    beats = _plan_chunk(narration, cast, "short", 0, locations=locations)
    music = film.music[min(seg[0].chapter, len(film.music) - 1)] if isinstance(film.music, list) and film.music \
        else film.music
    sc = Script(title=film.title, kind="short", narration=narration, cast=cast, beats=beats, music=music or "",
                true_story=film.true_story, teaser_of=teaser_of, locations=locations, bible=film.bible,
                series=film.series)
    try:
        validate(sc)
    except PlanError as e:
        if not (e.problems and _apply_fixes(sc, e.problems)):
            raise
        validate(sc, lint=False)
    return sc


LABEL = re.compile(r"^\s*(?:chapter\s+\d+(?:\s*\([^)]*\))?|prologue|epilogue)\s*[:.\-]\s*", re.I)


def strip_label(text: str) -> str:
    """'Chapter 2: January 1925...' -> 'January 1925...': labels the LLM copies from our prompts are not narrated."""
    return LABEL.sub("", text.strip(), count=1)


def critic_ok(scores: dict) -> bool:
    return bool(scores) and all(float(scores.get(k, 0)) >= 8 for k in RUBRIC)


def _film_text(d: dict) -> str:
    parts = [f"Prologue: {d['prologue']}"]
    parts += [f"Chapter {i + 1} ({c.get('title', '')}): {c['narration']}" for i, c in enumerate(d["chapters"])]
    return "\n\n".join(parts + [f"Epilogue: {d['epilogue']}"])


def _scores(res) -> dict:
    raw = res.get("scores") if isinstance(res, dict) else None
    out = {}
    for k in RUBRIC:
        try:
            out[k] = float((raw or {}).get(k, 0))
        except (TypeError, ValueError):
            out[k] = 0.0
    return out


def _film_draft(story: dict) -> dict:
    """Writers' room: bible -> outline -> draft -> critic and revise (at most CRITIC_ROUNDS), keeping the best."""
    true = bool(story.get("true_story"))
    sources = (story.get("sources") or "none: this is a legend or folktale")[:8000]
    bible = llm.complete(prompt("bible", title=story["title"], summary=story.get("summary", ""), true_story=true,
                                series=story.get("series", ""), sources=sources), json_schema={}, temperature=0.6)
    bible_s = json.dumps(bible, ensure_ascii=False)
    outline = llm.complete(prompt("outline", title=story["title"], bible=bible_s), json_schema={}, temperature=0.8)
    d = llm.complete(prompt("script_long", title=story["title"], bible=bible_s, true_story=true,
                            outline=json.dumps(outline, ensure_ascii=False)), json_schema={}, temperature=0.9)
    best, best_scores = d, None
    for rnd in range(CRITIC_ROUNDS + 1):
        res = llm.complete(prompt("critic", bible=bible_s, draft=_film_text(d)), json_schema={}, temperature=0.2)
        scores = _scores(res)
        if best_scores is None or min(scores.values()) > min(best_scores.values()):
            best, best_scores = d, scores
        if critic_ok(scores) or rnd == CRITIC_ROUNDS:
            break
        notes = "\n".join(f"- {n}" for n in (res.get("notes") or []))
        d = llm.complete(prompt("revise", bible=bible_s, notes=notes, draft=json.dumps(d, ensure_ascii=False)),
                         json_schema={}, temperature=0.7)
    d = dict(best)
    host = d.get("host_music") or (d["chapters"][0].get("music", "") if d["chapters"] else "")
    d["chapters"] = ([{"title": "Prologue", "narration": strip_label(d["prologue"]), "music": host}]
                     + [{**c, "narration": strip_label(c["narration"])} for c in d["chapters"]]
                     + [{"title": "Epilogue", "narration": strip_label(d["epilogue"]), "music": host}])
    d["narration"] = " ".join(c["narration"].strip() for c in d["chapters"])
    d["cast"] = {**{k.lower(): v for k, v in (bible.get("cast") or {}).items()}, "keeper": KEEPER}
    d["locations"] = {**{k.lower(): v for k, v in (bible.get("locations") or {}).items()
                         if isinstance(v, dict) and v.get("desc")}, "hill": HILL}
    d["bible"], d["critic"] = bible, best_scores
    if true:
        fc = llm.complete(prompt("factcheck", narration=_chapter_text(d, "long"), sources=story.get("sources", "")),
                          json_schema={}, temperature=0.2)
        if len(fc.get("chapters") or []) == len(d["chapters"]):
            for c, text in zip(d["chapters"], fc["chapters"]):
                c["narration"] = strip_label(str(text))
            d["narration"] = " ".join(c["narration"] for c in d["chapters"])
    return d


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
    d = _film_draft(story) if kind == "long" else _draft(story, kind)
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
        locs = d.get("locations", {})
        beats = [b for i, c in enumerate(d["chapters"])
                 for b in _plan_chunk(c["narration"], cast, kind, i, locations=locs, title=c["title"])]
        _balance_animate(beats)
        music, chapters = [c.get("music", "") for c in d["chapters"]], [c["title"] for c in d["chapters"]]
    sc = Script(title=d.get("title") or story["title"], kind=kind, narration=d["narration"], cast=cast, beats=beats,
                music=music, chapters=chapters, true_story=bool(story.get("true_story")),
                teaser_of=story.get("teaser_of"), locations=d.get("locations", {}), bible=d.get("bible", {}),
                critic=d.get("critic", {}), series=story.get("series", ""))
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
