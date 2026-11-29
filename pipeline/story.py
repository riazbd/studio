"""The writers' room. Every episode is a new, standalone story for adults: dark, psychological, philosophical, and
built to be listened to from the first line to the last (a hook, a question that pulls, reveals that keep coming, an
ending that changes what came before). Steps: concept (six pitches, the strongest chosen, outlined, cast) -> draft ->
a retention editor's notes -> rewrite -> scene plan -> YouTube packaging."""
import json
import re

from . import gem

RULES = """THE CHANNEL: illustrated, narrated stories for adults. Beautiful, calm, hand-painted pictures; underneath them, a
story that is dark, psychological and true: depression, burnout, grief, guilt, heartbreak, loneliness, a secret, a choice
that cannot be undone, the question of what a life is for. The contrast between the gentle pictures and the heavy story
is the signature.

WHAT MAKES OUR STORIES WORK (non-negotiable):
- A HOOK in the first two sentences: a concrete, strange, specific situation that raises a question the listener needs
  answered. Start inside the moment, never with weather, scenery or backstory.
- ONE CENTRAL QUESTION (a mystery, a secret, a dread, a decision) that pulls through the whole story and is answered only
  at the end. Plant it in the first 30 seconds.
- Something NEW every 60-90 seconds of listening: a reveal, a reversal, a discovery, a memory that changes the meaning of
  what we saw, a decision with a cost. Never two paragraphs in a row of mood without movement.
- A real person with a want, a wound and a contradiction; other people who want things too. Some dialogue (short,
  sharp, revealing). Stakes we can feel.
- A midpoint turn that changes what the story is about, a lowest point, and a final reveal or choice that is surprising
  yet inevitable and re-colours the whole story. The last line lands like a blow and stays.
- Psychological truth: how a mind actually lies to itself, avoids, bargains, remembers wrongly. Philosophy shown through
  choices, never lectured.
- Plain, precise, spoken English with rhythm. Concrete nouns, strong verbs. Vary sentence length. Written for the ear.
- REAL, not "written": it must feel like it truly happened to real people. Every date, age, span of years, distance,
  number and name agrees everywhere in the story. Every action is physically possible and happens in a sensible order.
  People talk like people (short lines, contractions, half-sentences, what they leave unsaid), never in speeches.
  Jargon only where a real person in that job would use it, and always clear from context. Feelings are shown by
  small, specific, true behaviour, not named.
- EASY TO FOLLOW BY EAR, heard once: one clear line of events; few people (2-4 who matter), each re-anchored by name and
  role when they return; a flashback says plainly when it happens ("Thirty years earlier, ..."). Never make the
  listener do arithmetic or hold three mysteries at once.

NEVER: a slow, atmospheric opening; vague melancholy; weather as filler; stacked adjectives; "a heavy silence", "the
weight of", "tea going cold", "rain against the window" and other worn images; therapy-speak; a moral or explanation at
the end; a dream reveal; anything preachy. No famous names, brands, or characters from existing films or studios.
SAFETY (YouTube policy): no description or depiction of suicide or self-harm methods, no gore or graphic violence, no
sexual content. Darkness lives in thought, memory, secrets and choices.
Narration: third person, past tense, one storyteller."""

CONCEPT = RULES + """

PAST EPISODES (do not repeat their premise, twist, setting or names):
{history}
Where numbers follow an episode (views; how much of the film viewers watched on average), they are this audience's
verdict: lean toward the kind of hook, wound and twist that kept them watching longest and away from what lost them,
without ever copying a past story.

1. Pitch SIX very different stories (different wounds, settings, eras, ages, twists). For each: a one-line logline that
   would make a stranger click, the central question, the final reveal.
2. Choose the one that would keep the most listeners to the very end and say why in one sentence.
3. Outline it as 12-16 beats. Each beat: what happens, what new thing the listener learns, and the question that pulls
   them into the next beat. Beat 1 is the hook.
4. The cast: every person who appears on screen, with a FIXED look for the illustrator (age, build, face, hair colour and
   cut, usual clothes and their colours) so they can be painted identically in every picture.
5. The world: one invented place (any country, any era that fits) with its landscape, buildings and climate.
JSON:
{{"pitches": [{{"logline": "...", "question": "...", "reveal": "..."}}], "chosen": n, "why": "...",
 "title": "a title that makes people click, under 60 characters, no clickbait lies",
 "logline": "...", "question": "...", "reveal": "...",
 "beats": [{{"what": "...", "learn": "...", "pull": "..."}}],
 "cast": [{{"name": "...", "role": "...", "look": "one precise visual sentence"}}],
 "world": {{"place": "...", "era": "...", "look": "...", "climate": "temperate|tropical_monsoon|tropical_wet|mediterranean|arid|subarctic_polar|highland"}}}}"""

DRAFT = RULES + """

THE STORY TO WRITE:
{concept}

Write the full narration: {words} words, following the beats. Short paragraphs (1-4 sentences). Output only the
narration, with the title on the first line."""

EDITOR = """You are the toughest story editor on a narrated-fiction YouTube channel. You judge with two numbers: how many listeners
are still there at the end, and whether the ending hits them in the chest. Here is a draft.

{draft}

Mark every place where a listener would drift or click away, and say exactly why (no movement, repetition, vagueness,
cliche, telling instead of showing, a reveal coming too late or too early, a line that sounds written rather than spoken,
a slow opening, a soft ending). Check: does the first sentence hook? Is the central question planted in 30 seconds? Is
there something new every 60-90 seconds? Is the ending surprising yet inevitable? Quote the lines. Then give the 10 most
important fixes, most important first."""

REWRITE = RULES + """

Rewrite this story, applying every fix the editor asked for. Keep what is strong; cut what is slack; sharpen the hook,
the reveals and the last line. {words} words, short paragraphs, title on the first line, narration only.

STORY:
{draft}

EDITOR'S NOTES:
{notes}"""

CHECK = """You are the continuity and realism editor for a narrated story that will be read aloud to a large audience. A single
slip (an age that does not add up, a year that changes, an impossible action, a line no real person would say) breaks
the spell for thousands of listeners.

STORY:
{story}

Fix, in place, with the smallest changes that work:
1. every contradiction: dates, ages, years ago, durations, numbers, distances, names, places, who knows what and when;
2. anything physically impossible or implausible (timing, how objects and bodies and machines really behave);
3. dialogue no real person would say aloud;
4. jargon a listener cannot follow, and sentences too knotted to understand when heard once.
Keep the plot, the reveals, the ending, the voice and the length. Output only the corrected story, title on the first
line, nothing else."""

PICK = """You choose which of two drafts of the same story goes to production on a narrated-fiction YouTube channel. Judge as a
listener hearing it read aloud: which one would you NOT stop listening to? Weigh, in order: the first 30 seconds (does a
question grab you?), how often something new is revealed, whether the characters feel like real people, the ending's
payoff, and freshness of the prose (no clichés). Ignore length.

DRAFT A:
{a}

DRAFT B:
{b}

Answer JSON only: {{"better": "A" or "B", "why": "one sentence"}}"""

EXPAND = RULES + """

The story below is too short for the channel's 20-minute narration. Expand it to {words} words without changing the
plot, the beats or the ending. Keep every strong line and deepen the scenes that already exist: let a key moment
breathe, add the character's physical actions, concrete detail of the place, short dialogue, and the thoughts behind a
choice. Do not pad with weather, mood or repetition, and do not add new turns. Title on the first line, narration only.

STORY:
{story}"""

SCENES = """You direct an illustrated, slowly animated narrated film. Each scene is ONE hand-painted still picture shown while
the narrator reads the scene's text; a physics engine later adds the motion (wind, rain, snow, water, clouds, light).

CAST (fixed looks): {cast}
WORLD: {world}

For EVERY scene below return JSON {{"scenes": [{{"id": n, "setting": "indoor|outdoor", "image": "...", "characters": ["names of
cast members in the picture"], "weather": "...", "time": "...", "season": "...", "delivery": "..."}}]}}

"setting": indoor if the camera is inside any room, hall, stairwell, cabin, cell or vehicle; outdoor otherwise. Rain and
wind are animated only outdoors (and seen through windows), so this must be right.
"image": begins with the place and whether we are inside it ("Inside the lantern room, ...", "Outside, on the pier,
..."), then one concrete composition for that moment of the story: light, objects, who is there and what they are
doing (at rest). Copy each person's FIXED look from the cast every time they appear. Vary the shots like a film: wide
establishing views, medium shots, close details of hands and objects, empty places. People never walk, run, jump or
gesture mid-motion (a still picture cannot move): they sit, stand, lie, lean, look, hold. Never paint rain, falling snow,
lightning, fog particles or anything falling; describe only the sky and the surfaces (wet road, snow lying on roofs).
No text, letters, signs, screens with writing or logos anywhere.
"weather": clear|cloudy|overcast|fog|drizzle|rain|downpour|storm|snow|blizzard
"time": pre_dawn|blue_hour|sunrise|golden_hour|morning|midday|afternoon|sunset|dusk|evening|night|late_night
"season": a season that fits the world's climate and the story.
"delivery": a short note for the narrator about the feeling of this passage (e.g. "tense, quick", "warm, fond",
"cold and flat", "rising dread", "quiet grief"). The narrator always speaks in a full, clear voice at a natural pace:
never whispering, never breathy, never slow.

SCENES:
{scenes}"""

PACKAGE = """You package a narrated dark psychological story for YouTube, for the channel The Hollow Hour. Story title
(fixed): {title}

STORY:
{story}

What makes people click and stay: a title and a thumbnail that open a question the viewer needs answered, honest to the
story (no lies, never the reveal), and a description whose first two lines (all that shows before "more") hook as hard
as the story's opening and say what it is in the words people search for.
JSON: {{"youtube_title": "the story title, then ' | ' and what it is in searchable words, e.g. 'The Last Train | A Dark
Psychological Mystery'; under 70 characters", "description": "two gripping lines that raise the story's question without
spoiling it, then a blank line, then one sentence: 'A narrated <kind> story for adults about <themes>.'", "tags": ["15-20
tags people really search, from broad (dark stories, mystery story, narrated story) to specific (the setting, the themes,
the kind of twist)"], "hashtags": ["three hashtags, the first the story's kind, e.g. #psychologicalthriller"],
"thumbnail_text": "2-4 plain words, not the title, with a hint that something is wrong, that make a stranger need to
know, e.g. HE KEPT THE BOX, NOBODY CAME BACK, SHE NEVER LEFT", "thumbnail_scene": n (the id of the scene, from 1 to {n},
whose picture would stop a scrolling thumb: one person's face close and full of feeling, a strong mood; not a wide empty
view), "comment": "one question for viewers to answer in the comments, about the choice or the moment that hits hardest,
without giving away the ending"}}"""

CHAPTERS = """These are the scenes of a narrated story, in order (id: opening words). Divide the story into 6-9 YouTube
chapters of roughly even length; chapter 1 starts at scene 1. Each title is 2-5 evocative words that make the viewer
want to reach that chapter, and never gives away the twist or the ending.

{scenes}

JSON: {{"chapters": [{{"scene": 1, "title": "..."}}]}}"""


def concept(history):
    h = "\n".join(f"- {x}" for x in history) or "(none yet: this is the first)"
    c = gem.text(CONCEPT.format(history=h), temperature=1.0, max_tokens=20000, json_mode=True)
    return c


def write(c, words="2600-2900"):
    brief = json.dumps({k: c.get(k) for k in ("title", "logline", "question", "reveal", "beats", "cast", "world")}, ensure_ascii=False)
    # two independent drafts; a cold reader keeps the one a listener would not stop
    drafts = [gem.text(DRAFT.format(concept=brief, words=words), temperature=0.95, max_tokens=30000) for _ in range(2)]
    try:
        v = gem.text(PICK.format(a=drafts[0], b=drafts[1]), temperature=0.2, max_tokens=4000, json_mode=True)
        k = 1 if str((v or {}).get("better", "A")).strip().upper().startswith("B") else 0
        print(f"story: draft {'AB'[k]} kept: {str((v or {}).get('why', ''))[:200]}", flush=True)
    except (gem.QuotaWait, gem.StepTimeout):
        raise
    except Exception as e:
        print("story: the pick failed, draft A kept:", str(e)[:150], flush=True); k = 0
    draft = drafts[k]
    notes =gem.text(EDITOR.format(draft=draft), temperature=0.4, max_tokens=8000)
    final = gem.text(REWRITE.format(draft=draft, notes=notes, words=words), temperature=0.8, max_tokens=30000)
    m = re.match(r"\d+", words)
    floor = int(int(m.group(0)) * 0.9) if m else 2300
    for _ in range(2):                      # a backup model can answer short: up to two expansions, the longest kept
        if len(final.split()) >= floor:
            break
        print(f"story: {len(final.split())} words is short of {floor}; expanding", flush=True)
        longer = gem.text(EXPAND.format(story=final, words=words), temperature=0.85, max_tokens=30000)
        if len((longer or "").split()) > len(final.split()):
            final = longer
    if len(final.split()) < floor * 0.8:
        # ep009 went out at 1005 words (7 minutes): a story this short is not made; the step is tried again later
        # (usually Gemini was not answering and a backup wrote it): wait two hours and write it again, without using
        # up the step's tries
        import time
        print(f"story: {len(final.split())} words, far short of {floor}; written again in two hours", flush=True)
        raise gem.QuotaWait(time.time() + 2 * 3600, "story writer (full length)")
    return draft, notes, check(final)


def check(story):
    """A last read for continuity and realism; the story is kept as it was if the answer is not a whole story."""
    try:
        fixed = gem.text(CHECK.format(story=story), temperature=0.3, max_tokens=30000)
    except (gem.QuotaWait, gem.StepTimeout):
        raise
    except Exception as e:
        print("story: the continuity check failed, kept as written:", str(e)[:150], flush=True)
        return story
    n0, n1 = len(story.split()), len((fixed or "").split())
    if not fixed or n1 < n0 * 0.9 or n1 > n0 * 1.15:
        print(f"story: the continuity check returned {n1} words for {n0}; kept as written", flush=True)
        return story
    return fixed.strip()


def spoken(text):
    """What the narrator says and the captions show: the writer's markdown (*thoughts in italics*, **bold**, # headings,
    `code`) removed, so no voice ever reads out an asterisk and no caption shows one."""
    t = re.sub(r"\*{1,3}|_{2,3}|(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])|`+|~~", "", text or "")
    t = re.sub(r"^[ \t]*#+[ \t]*", "", t, flags=re.M)
    return re.sub(r"[ \t]{2,}", " ", t)


def split_scenes(text, target_words=55, max_words=75):
    """Consecutive scenes of ~45-75 words (15-30 s of narration each); long paragraphs split at sentence ends."""
    lines = [l.strip() for l in spoken(text).strip().splitlines() if l.strip()]
    title, paras = lines[0].strip("# *\"'"), lines[1:]
    pieces = []
    for p in paras:
        if len(p.split()) <= max_words:
            pieces.append(p); continue
        cur = ""
        for snt in re.split(r"(?<=[.!?…”\"])\s+", p):
            if cur and len((cur + " " + snt).split()) > target_words:
                pieces.append(cur); cur = snt
            else:
                cur = (cur + " " + snt).strip()
        if cur:
            pieces.append(cur)
    scenes, cur = [], []
    for pc in pieces:
        if cur and sum(len(x.split()) for x in cur) + len(pc.split()) > max_words:
            scenes.append(cur); cur = []
        cur.append(pc)
        if sum(len(x.split()) for x in cur) >= target_words:
            scenes.append(cur); cur = []
    if cur:
        if scenes and sum(len(x.split()) for x in cur) < 20:
            scenes[-1] += cur
        else:
            scenes.append(cur)
    return title, scenes


FALLING = r"(rain|raindrop|drizzl|downpour|snowfall|snowflake|falling snow|snow falling|blizzard|lightning|thunder|storm|hail|sleet|falling|pouring|sheets of|drops? of water)"
SOFT = r"\b(whisper\w*|hush\w*|breath\w*|barely audible|murmur\w*|slow\w*|halting|trembling|faint\w*)\b"


def clean_image_prompt(p):
    clauses = re.split(r"(?<=[.;])\s+|,\s+(?=[a-z])", p)
    keep = [c for c in clauses if not re.search(FALLING, c, re.I)]
    p = ", ".join(c.strip().rstrip(",") for c in keep if c.strip())
    return re.sub(r"\b(walking|running|jumping|strolling|hurrying|rushing|dancing)\b", "standing still", p, flags=re.I)


def clean_delivery(d):
    d = re.sub(SOFT, "", d or "", flags=re.I)
    d = re.sub(r"\s*,\s*(,\s*)+", ", ", d).strip(" ,;.")
    return d or "steady and engaged"


def plan(c, story):
    title, scenes = split_scenes(story)
    title = c.get("title") or title
    out = []
    for i in range(0, len(scenes), 20):
        batch = "\n\n".join(f"SCENE {i + k + 1}:\n" + " ".join(sc) for k, sc in enumerate(scenes[i:i + 20]))
        res = gem.text(SCENES.format(cast=json.dumps(c.get("cast", []), ensure_ascii=False), world=json.dumps(c.get("world", {}), ensure_ascii=False),
                                     scenes=batch), temperature=0.6, max_tokens=20000, json_mode=True)
        got = {int(s["id"]): s for s in res.get("scenes", []) if str(s.get("id", "")).isdigit()}
        for k, sc in enumerate(scenes[i:i + 20]):
            s = got.get(i + k + 1, {})
            out.append({"id": i + k + 1, "text": " ".join(sc), "image": clean_image_prompt(s.get("image", "")),
                        "setting": "indoor" if str(s.get("setting", "")).lower().startswith("in") else "outdoor",
                        "characters": s.get("characters") or [], "weather": s.get("weather", "clear"),
                        "time": s.get("time", "evening"), "season": s.get("season", ""),
                        "delivery": clean_delivery(s.get("delivery"))})
    return {"title": title, "climate": (c.get("world") or {}).get("climate", "temperate"), "cast": c.get("cast", []),
            "world": c.get("world", {}), "scenes": out}


def package(title, story, n):
    return gem.text(PACKAGE.format(title=title, story=story, n=n), temperature=0.7, max_tokens=4000, json_mode=True)


def chapters(plan):
    """-> [{"scene": id, "title": ...}] in order, starting at scene 1 ([] if the answer is unusable)."""
    lines = "\n".join(f"{s['id']}: {' '.join(s['text'].split()[:18])}..." for s in plan["scenes"])
    r = gem.text(CHAPTERS.format(scenes=lines), temperature=0.6, max_tokens=3000, json_mode=True)
    ids = {s["id"] for s in plan["scenes"]}
    out, seen = [], set()
    for c in (r or {}).get("chapters", []) if isinstance(r, dict) else []:
        try:
            sid, t = int(c.get("scene")), " ".join(str(c.get("title", "")).split())[:60]
        except (TypeError, ValueError, AttributeError):
            continue
        if sid in ids and t and sid not in seen:
            out.append({"scene": sid, "title": t}); seen.add(sid)
    out.sort(key=lambda c: c["scene"])
    if out and out[0]["scene"] != 1:
        out[0]["scene"] = 1
    return out if len(out) >= 3 else []
