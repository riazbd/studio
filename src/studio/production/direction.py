"""A film's own creative direction (visuals v4; the owner, 15 Nov 2026: "every video must receive its own creative
direction"). The scene planner sees a minute of narration at a time, so on its own it fills a fixed menu of kinds the
same way in every film: 34 of 179 scenes of one film were icon discs joined by a verb. Before any scene is planned, one
call reads the whole story and the channel it is for, and decides what this story should look like: the real things
it keeps returning to (searched as photographs), a colour grade, the kinds of scene it favours and needs little, and
how it opens. Every minute's planner is given that direction. Code keeps only what the planner can draw, and never
lets a film take the grade of the film before it.

Since 15 Nov 2026 (the owner: "the creative director must become the central creative intelligence") it also reads
what the film is really about and directs each chapter: the feeling, how the narrator delivers it, the music under it
and how it is shown. It runs right after the script, so the voice is read to it (voice.run), the music follows it
(sound.beds) and every minute's planner sees its chapter's approach."""
import re

from studio.core import jsonio, lessons
from studio.core.timing import _flat
from studio.production import kinds
from studio.providers import llm

MODELS = ("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite")
GRADES = ("natural", "warm", "cool", "archival", "mono")  # what the film's photographs are graded with (page/reel.html)
MOTIFS, MOTIF = 8, 60  # things to search for, and characters of each
PAST = 3  # earlier films the director is shown, to make this one its own
NARRATION = 12000  # characters of the story read
MUSIC = ("tense", "dark", "calm", "hopeful", "upbeat")  # the moods the channel's music library is tagged with (sound.MOODS)
DELIVERY = 60  # characters of a chapter's delivery line: Gemini TTS drifts into another voice on long direction blocks
FEELING, APPROACH = 60, 200
SAY, SAYS = 40, 15  # characters of a word and its respelling, and how many the director names
PACES = (0.85, 1.15)  # the narrator's speed against the channel's own, from the slowest revelation to the liveliest transition
PACE_STEP = 0.08  # most a chapter's pace moves from the one before: no sudden change of speed between chapters
LANDS, LAND = 2, 60  # lines of a chapter that need room to land, and characters of the words that find each

DIRECT = """You are the creative director of a YouTube channel: {channel}. {audience}
Read this film's whole narration and decide how this particular story should look on screen. Not a template: what a
documentary editor who loves this subject would show. The film can show: its own photographs of real things (searched
by your motifs), video of real activity the story describes (a port, a factory, a crowd, animals), people the story
names, maps where geography matters, charts of real numbers, the source documents themselves, dated timelines, two
sides compared, and short title cards. Choose the few this story needs; not every film uses every one. Generic icons,
stock clip-art and decorative cards are never used.

Return JSON:
{{"story": "two sentences: what this film is really about, and what the viewer should feel and remember at the end",
 "look": "one sentence: the visual idea of this film",
 "motifs": ["3 to {most} real things this story keeps returning to that a photograph can show: buildings, objects, products, places, crowds, documents. Each as a Wikimedia Commons search of 2 to 5 plain words"],
 "grade": "one of {grades}",
 "favour": ["the scene kinds this story needs most, from: {kinds}"],
 "rarely": ["kinds it needs little"],
 "opening": "what the first seconds show",
 "notes": "two or three sentences of direction for the editor who places each scene",
 "say": [{{"word": "a name or word in the narration an English narrator may mispronounce (foreign, accented, unusual)", "as": "how it is said, in plain English respelling with the stressed syllable in capitals, e.g. koh-LOHN"}}],
 "chapters": [one per chapter below, in order: {{"feeling": "what the viewer should feel, 1 to 4 words",
   "voice": "how the narrator delivers this chapter, 3 to 8 plain words, e.g. quiet and grave, or curious, leaning in",
   "music": "one of {music}", "energy": 1 to 5, "visual": "one sentence: how this chapter is shown",
   "pace": 0.85 to 1.15, "land": ["the first 3 to 6 words of at most two sentences of this chapter that are revelations or turning points"]}}]}}
Let the feeling move with the story: not every chapter tense, not every chapter calm. The narrator stays one person;
only the delivery changes.
Pace is the narrator's speed against the channel's normal pace (1.0), chosen for what the chapter does,
never to fit a length: plain explanation or conversation 1.0 to 1.08; dense technical detail 0.9 to 1.0; a revelation, suspense or a
closing statement 0.85 to 1.0; a light, energetic transition 1.05 to 1.15. Neighbouring chapters stay close. "land" names
only lines that change what the viewer understands; most chapters have none or one.

{past}
Title: {title}
Chapters: {chapters}
Narration:
{narration}"""


def _profile(channel) -> tuple[str, str]:
    what = channel.niche or channel.format
    return f"{channel.name}, a channel of {what}", (f"Its viewers: {channel.audience}." if getattr(channel, "audience", "") else "")


def _past(past: list[dict]) -> str:
    if not past:
        return ""
    lines = [f"- {x.get('look', '')} (grade {x.get('grade', '')}; showed {', '.join(x.get('motifs') or []) or 'no photographs'})"
             + (f" The critic, after watching it: {x['critique']}" if x.get("critique") else "")
             + (f" What its viewers did: {x['viewers']}" if x.get("viewers") else "") for x in past[-PAST:]]
    return "The channel's last films looked like this. Make this one clearly its own:\n" + "\n".join(lines) + "\n"


def _words(raw, most: int, limit: int) -> list[str]:
    return [x.strip() for x in raw if isinstance(x, str) and 0 < len(x.strip()) <= limit][:most] if isinstance(raw, list) else []


def direct(channel, script: dict, past: list[dict]) -> dict:
    """The film's direction. An answer that cannot be read still gives one (the plan goes on); a spent quota waits."""
    name, audience = _profile(channel)
    narration = " ".join(s["text"] for s in _flat(script))[:NARRATION]
    titles = [c.get("title", "") for c in script.get("chapters") or []]
    ask = DIRECT.format(channel=name, audience=audience, most=MOTIFS, grades=", ".join(GRADES), kinds=", ".join(kinds.PLANNED),
                        past=_past(past) + lessons.brief(channel), title=script.get("title", ""), narration=narration, music=", ".join(MUSIC),
                        chapters="; ".join(f"{i + 1}. {t}" for i, t in enumerate(titles)))
    got = llm.complete(ask, json_schema={}, temperature=0.7, models=MODELS)
    got = got if isinstance(got, dict) else {}
    last = (past[-1].get("grade") if past else None)
    grade = got.get("grade") if got.get("grade") in GRADES else None
    if grade is None or grade == last:  # never the grade of the film before: films side by side must not look alike
        grade = next(g for g in GRADES if g != last)
    planned = lambda raw: [k for k in _words(raw, 12, 20) if k in kinds.PLANNED]  # noqa: E731
    return {"look": _words([got.get("look")], 1, 300)[0] if _words([got.get("look")], 1, 300) else "",
            "motifs": _words(got.get("motifs"), MOTIFS, MOTIF), "grade": grade, "favour": planned(got.get("favour")),
            "rarely": planned(got.get("rarely")), "opening": _words([got.get("opening")], 1, 200)[0] if _words([got.get("opening")], 1, 200) else "",
            "notes": _words([got.get("notes")], 1, 800)[0] if _words([got.get("notes")], 1, 800) else "",
            "story": _one(got.get("story"), 400), "chapters": _chapters(got.get("chapters"), len(titles)),
            "say": _said(_say(got.get("say"), narration), " ".join(s["text"] for s in _flat(script)))}


RESPELL = """An English narrator will read these words aloud in a documentary. For each, write how it is said, in plain
English respelling with the stressed syllable in capitals (Colón: koh-LOHN). Return JSON {{"say": [{{"word": "...", "as": "..."}}]}}.
Words: {words}"""


def accented(text: str) -> list[str]:
    """The words with letters beyond English, each once: the ones an English voice guesses at."""
    return list(dict.fromkeys(w for w in re.findall(r"[^\W\d_]+", text) if any(ord(c) > 127 for c in w)))


def _said(say: list[list[str]], narration: str) -> list[list[str]]:
    """The director's respellings, and one question for every accented word of the whole script it left out: it named
    Culebra and Gatun but not Colón, the word read as "Cologne" (16 Nov 2026)."""
    missing = [w for w in accented(narration) if w not in dict(say)][:SAYS]
    if not missing:
        return say
    got = llm.complete(RESPELL.format(words=", ".join(missing)), json_schema={}, temperature=0.0, models=MODELS)
    more = [x for x in _say((got or {}).get("say") if isinstance(got, dict) else None, narration) if x[0] in missing]
    return (say + more)[:SAYS]


def _say(raw, narration: str) -> list[list[str]]:
    """How the story's hard names are said ("Colón" was read as the German "Cologne", 16 Nov 2026): only words the
    narration holds, each with a short respelling."""
    out = []
    for x in raw if isinstance(raw, list) else []:
        word, said = (str(x.get("word", "")).strip(), str(x.get("as", "")).strip()) if isinstance(x, dict) else ("", "")
        if 0 < len(word) <= SAY and 0 < len(said) <= SAY and word in narration and [word, said] not in out:
            out.append([word, said])
    return out[:SAYS]


def _one(raw, limit: int) -> str:
    got = _words([raw], 1, limit)
    return got[0] if got else ""


def _chapters(raw, n: int) -> list[dict]:
    """One direction per chapter of the script, in order; anything out of range is left empty, never guessed."""
    raw = raw if isinstance(raw, list) else []
    out = []
    for i in range(n):
        c = raw[i] if i < len(raw) and isinstance(raw[i], dict) else {}
        energy = c.get("energy")
        pace = c.get("pace")
        out.append({"feeling": _one(c.get("feeling"), FEELING), "voice": _one(c.get("voice"), DELIVERY),
                    "music": c.get("music") if c.get("music") in MUSIC else "",
                    "energy": energy if isinstance(energy, int) and not isinstance(energy, bool) and 1 <= energy <= 5 else 3,
                    "visual": _one(c.get("visual"), APPROACH),
                    "pace": round(min(max(float(pace), PACES[0]), PACES[1]), 2) if isinstance(pace, (int, float)) and not isinstance(pace, bool) and 0.7 <= pace <= 1.3 else 1.0,
                    "land": _words(c.get("land"), LANDS, LAND)})
    return out


def paces(d: dict, n: int) -> list[float]:
    """Each of n chapters' pace, moved at most PACE_STEP from the chapter before: the film keeps one coherent pace."""
    chapters = (d or {}).get("chapters") or []
    out = []
    for i in range(n):
        want = chapters[i].get("pace", 1.0) if i < len(chapters) and isinstance(chapters[i].get("pace"), (int, float)) else 1.0
        out.append(round(want if not out else min(max(want, out[-1] - PACE_STEP), out[-1] + PACE_STEP), 3))
    return out


def deliveries(d: dict, base: str, n: int) -> list[str]:
    """How the narrator reads each of n chapters: the channel's own voice, with the chapter's delivery after it."""
    chapters = (d or {}).get("chapters") or []
    return ["; ".join(x for x in (base, (chapters[i].get("voice") if i < len(chapters) else "")) if x) for i in range(n)]


def brief(d: dict) -> str:
    """The direction as the scene planner reads it."""
    lines = ["Creative direction for this film (follow it):"]
    if d.get("look"):
        lines.append(f"- The visual idea: {d['look']}")
    if d.get("motifs"):
        lines.append(f"- Real things it keeps returning to: {', '.join(d['motifs'])}")
    if d.get("favour"):
        lines.append(f"- Favour these kinds: {', '.join(d['favour'])}")
    if d.get("rarely"):
        lines.append(f"- Use these rarely: {', '.join(d['rarely'])}")
    if d.get("opening"):
        lines.append(f"- Opening: {d['opening']}")
    if d.get("story"):
        lines.append(f"- What the film is about: {d['story']}")
    if d.get("notes"):
        lines.append(f"- {d['notes']}")
    for i, c in enumerate(d.get("chapters") or []):
        if c.get("visual") or c.get("feeling"):
            lines.append(f"- Chapter {i + 1}: {c.get('feeling', '')}. {c.get('visual', '')}".strip())
    return "\n".join(lines)


def past(store, p) -> list[dict]:
    """The directions of the channel's other films, oldest first, each with the critic's advice after watching it."""
    out = []
    for q in sorted(store.all(), key=lambda q: (q.created, q.id)):
        d = jsonio.read(store.workdir(q) / "direction.json", None) if q.id != p.id else None
        if isinstance(d, dict):
            seen = jsonio.read(store.workdir(q) / "critique.json", None)
            watched = (jsonio.read(store.workdir(q) / "retention.json", None) or {}).get("lesson") or {}  # learning.retention
            said = " ".join(x for x in ((seen or {}).get("next_time", ""), ((seen or {}).get("heard") or {}).get("next_time", "")) if x) if isinstance(seen, dict) else ""
            out.append({**d, **({"critique": said} if said else {}),
                        **({"viewers": watched["text"]} if isinstance(watched, dict) and watched.get("text") else {})})
    return out


def run(store, p) -> dict:
    """The film's direction, decided once and kept beside its plan."""
    path = store.workdir(p) / "direction.json"
    kept = jsonio.read(path, None)
    if isinstance(kept, dict):
        return kept
    d = direct(store.channel, jsonio.read(store.workdir(p) / "script.json", {}) or {"chapters": []}, past(store, p))
    jsonio.write(path, d)
    return d
