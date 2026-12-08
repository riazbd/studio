"""The writers' room for TRUE mysteries. Every episode is a real, documented mystery at least 50 years old, researched
before a word is written (research.py: topic chosen by audience demand, Wikipedia sources, a fact sheet). Then:
outline from the facts -> two drafts told by a storyteller -> the stronger kept -> a retention editor's notes ->
rewrite -> a fact check against the sources -> scene plan -> YouTube packaging with the sources listed."""
import json
import re

from . import gem, research

RULES = """THE CHANNEL: The Hollow Hour tells TRUE mysteries to adults: real, documented events, told by a storyteller
over beautiful hand-painted pictures. The calm pictures and the unsettling true story underneath are the signature.

THE STORYTELLER (this is what makes people stay):
- You are one person telling a friend a true story late at night, and you cannot believe it either. Spoken, warm,
  direct, curious. You may speak to the listener ("Picture this.", "Now, remember that name.", "Here's what nobody
  could explain."), but sparingly and never as a gimmick. You react like a human ("And this is where it stops making
  sense.") at the moments that earn it, not every paragraph.
- COLD OPEN: begin inside the strangest documented moment of the whole case, vividly, in the first two sentences. Then
  pull back ("To understand how a ship ends up sailing itself, we have to go back eleven months.").
- Make us CARE before anything goes wrong: who these people were, what they wanted, one small human detail each (only
  details the sources give).
- OPEN LOOPS: raise a question, and pay it off later. End many paragraphs with a pull ("But that wasn't the strangest
  thing they found on board."). Something new every 60-90 seconds: a discovery, a contradiction, a witness, a clue.
- The THEORIES come near the end, one by one, each with what supports it and what breaks it, strongest last. Then what
  we know, what we never will, and one last true detail that lingers. No moral, no lecture.
- FEELING: let the listener feel the cold, the fear, the grief of the families. Show it through what people did and
  said, not adjectives.
- THE EAR: plain spoken English. Mix short punches with longer flowing sentences. Contractions. One clear thread of
  events. Few names, each re-anchored when it returns ("Benjamin, the captain,"). Numbers only when they matter, said
  the way people say them ("almost two hundred miles", not "193.4 miles"); never a pile of dates.

TRUTH (a true-story channel dies on one invented fact):
- Use ONLY the fact sheet. Never invent a name, date, number, place, object, or event.
- Quotes: only the documented quotes, said by the person the sources name. No invented dialogue presented as real.
- You may set a scene with what the records show and with plain, honest framing ("We don't know what she said. We
  know she walked out at a quarter past ten and never came back."). Theories are always called theories.
- Where the sources disagree or are unsure, say so; that uncertainty is part of the mystery.

NEVER: an inventory of objects and materials; stacked adjectives; purple prose; "little did they know"; "a chill ran
down"; worn phrases; a lecture; gore or graphic injury (deaths are told with dignity); any description of suicide or
self-harm methods; sexual content.
Narration: past tense for the events, present tense only for the storyteller talking to us."""

OUTLINE = RULES + """

THE CASE (fact sheet, from the sources):
{facts}

Plan the episode from these facts only.
1. The cold open: which documented moment, and why it hooks.
2. 12-16 beats in telling order. Each beat: what happens (facts only), what new thing the listener learns, and the
   question that pulls them into the next beat.
3. The cast: every person who will appear in pictures, with a FIXED look for the illustrator (age then, build, face,
   hair colour and cut, the clothes of the era and their colours), from the sources where they say, else era-appropriate.
4. The world: the place(s) and era, how they looked, and the climate.
JSON:
{{"title": "a title that makes people click, under 60 characters, true to the case, no clickbait lies",
 "logline": "...", "question": "the question that pulls through the whole film", "reveal": "how it ends: what is known
 and what is not",
 "beats": [{{"what": "...", "learn": "...", "pull": "..."}}],
 "cast": [{{"name": "...", "role": "...", "look": "one precise visual sentence"}}],
 "world": {{"place": "...", "era": "...", "look": "...", "climate": "temperate|tropical_monsoon|tropical_wet|mediterranean|arid|subarctic_polar|highland"}}}}"""

DRAFT = RULES + """

THE CASE (fact sheet, your only source of facts):
{facts}

THE PLAN:
{concept}

Tell the story as the storyteller: {words} words, following the plan. Short paragraphs (1-4 sentences). Output only the
narration, with the title on the first line."""

EDITOR = """You are the toughest editor on a true-mystery YouTube channel. You judge by how many listeners are still there at
the end, and whether it sounds like a real person telling a story (not an essay, not a novel, not a robot). Here is a
draft.

{draft}

Mark every place where a listener would drift or click away, and say exactly why: no movement, repetition, a list of
facts with no story in it, a dead paragraph, a line that sounds written rather than spoken, a reveal too early or too
late, a weak cold open, theories dumped in one block, a flat ending, a sentence too knotted for the ear. Check: does the
first sentence hook? Is the question planted in 30 seconds? Is there something new every 60-90 seconds? Do we care about
the people before things go wrong? Quote the lines. Then give the 10 most important fixes, most important first."""

REWRITE = RULES + """

THE CASE (fact sheet, your only source of facts):
{facts}

Rewrite this story, applying every fix the editor asked for. Keep what is strong; cut what is slack; sharpen the cold
open, the pulls and the last line. {words} words, short paragraphs, title on the first line, narration only.

STORY:
{draft}

EDITOR'S NOTES:
{notes}"""

CHECK = """You are the fact-checker for a TRUE-story film that thousands will hear. One invented fact breaks the channel's
trust.

THE FACT SHEET (built from the sources):
{facts}

STORY:
{story}

Go through the story claim by claim. Fix, in place, with the smallest change that keeps the telling alive:
1. any name, date, number, place, object or event the fact sheet does not support (cut it, or soften it into what the
   sources actually say);
2. any quote not in the fact sheet's quotes, or given to the wrong person (cut it or turn it into reported speech
   framed as unknown);
3. any theory told as if it were fact;
4. contradictions inside the story; sentences too knotted to follow when heard once.
Keep the structure, the cold open, the voice and the length. Output only the corrected story, title on the first line."""

PICK = """You choose which of two drafts of the same TRUE story goes to production on a narrated YouTube channel. Judge as a
listener hearing it read aloud: which one would you NOT stop listening to? Weigh, in order: the first 30 seconds (does a
question grab you?), how often something new is revealed, whether it sounds like a real person telling it, whether you
care about the people, and the ending's payoff. Ignore length.

DRAFT A:
{a}

DRAFT B:
{b}

Answer JSON only: {{"better": "A" or "B", "why": "one sentence"}}"""

EXPAND = RULES + """

THE CASE (fact sheet, your only source of facts):
{facts}

The story below is too short for the channel's 20-minute narration. Expand it to {words} words without changing the
plan or the ending. Deepen what is already there with documented detail from the fact sheet: the people, the place,
the moments, the evidence, the theories. No padding, no invented facts. Title on the first line, narration only.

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
No text, letters, signs, screens with writing or logos anywhere. The painter turns any writing into garbled marks, so a
document, letter, note, ledger, map, newspaper, ticket, label, gravestone or sign is never readable: show it closed,
folded, face-down, in a hand seen from behind, sealed in an envelope, or too far away to read, and say "blank" or
"unreadable" for any visible paper. Better still, show the people, the place or the moment instead of the paper.
The painter also letters what usually carries writing, so never mention a name tag, badge, patch or emblem on clothes
(clothes are plain), a vehicle's number plate, door lettering or grille badge (vehicles are plain), a poster, notice,
calendar, framed picture or chart on a wall (walls are bare), a book cover or spine, a clock face, or a shop or street
sign.
No steam, smoke, vapour or mist rising from cups, food, candles, lamps, chimneys or breath (the engine adds those).
Everything belongs to the story's real era and place: clothes, buildings, ships, lamps, vehicles.
"weather": clear|cloudy|overcast|fog|drizzle|rain|downpour|storm|snow|blizzard
"time": pre_dawn|blue_hour|sunrise|golden_hour|morning|midday|afternoon|sunset|dusk|evening|night|late_night
"season": a season that fits the world's climate and the story.
"delivery": a short note for the narrator about the feeling of this passage (e.g. "tense, quick", "warm, fond",
"cold and flat", "rising dread", "quiet grief"). The narrator always speaks in a full, clear voice at a natural pace:
never whispering, never breathy, never slow.

SCENES:
{scenes}"""

PACKAGE = """You package a narrated TRUE mystery for YouTube, for the channel The Hollow Hour. Story title
(fixed): {title}

STORY:
{story}

What makes people click and stay: a title and a thumbnail that open a question the viewer needs answered, honest to the
true story (no lies, never the ending), and a description whose first two lines (all that shows before "more") hook as hard
as the story's opening and say what it is in the words people search for.
JSON: {{"youtube_title": "the story title, then ' | ' and what it is in searchable words, e.g. 'The Ship That Sailed
Itself | A True Mystery'; under 70 characters", "description": "two gripping lines that raise the case's question without
spoiling it, then a blank line, then one sentence: 'The true story of <the case in the words people search>, told as a
narrated, illustrated mystery.'", "tags": ["15-20 tags people really search, from broad (true mystery, unsolved
mystery, true story) to specific (the case's name and other names it goes by, the place, the year, the people)"],
"hashtags": ["three hashtags, the first the case's kind, e.g. #unsolvedmystery"],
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


def _facts(c):
    return json.dumps(c.get("facts") or {}, ensure_ascii=False)


def concept(history):
    """Research first (a documented mystery 50+ years old, chosen by audience demand, its sources read into a fact
    sheet), then the episode's plan drawn from those facts only."""
    topic = research.pick_topic(history)
    print(f"story: case chosen: {topic.get('name')} ({topic.get('year')}), top video {topic['demand']['top_views']:,} views", flush=True)
    sheet = research.fact_sheet(research.dossier(topic))
    c = gem.text(OUTLINE.format(facts=json.dumps(sheet, ensure_ascii=False)), temperature=0.8, max_tokens=20000,
                 json_mode=True)
    if not isinstance(c, dict) or not c.get("beats"):
        raise RuntimeError("the outline came back without beats")
    c.update(facts=sheet, sources=sheet.get("sources", []), topic=sheet.get("topic") or topic)
    return c


def write(c, words="2600-2900"):
    brief = json.dumps({k: c.get(k) for k in ("title", "logline", "question", "reveal", "beats", "cast", "world")}, ensure_ascii=False)
    # two independent drafts; a cold reader keeps the one a listener would not stop
    facts = _facts(c)
    drafts = [gem.text(DRAFT.format(facts=facts, concept=brief, words=words), temperature=0.95, max_tokens=30000)
              for _ in range(2)]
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
    final = gem.text(REWRITE.format(facts=facts, draft=draft, notes=notes, words=words), temperature=0.8, max_tokens=30000)
    m = re.match(r"\d+", words)
    floor = int(int(m.group(0)) * 0.9) if m else 2300
    for _ in range(2):                      # a backup model can answer short: up to two expansions, the longest kept
        if len(final.split()) >= floor:
            break
        print(f"story: {len(final.split())} words is short of {floor}; expanding", flush=True)
        longer = gem.text(EXPAND.format(facts=facts, story=final, words=words), temperature=0.85, max_tokens=30000)
        if len((longer or "").split()) > len(final.split()):
            final = longer
    final = check(final, facts)                 # the fact check may cut: the length is judged on what it leaves
    if len(final.split()) < floor * 0.8:
        # ep009 went out at 1005 words (7 minutes): a story this short is not made; the step is tried again later
        # (usually Gemini was not answering and a backup wrote it): wait two hours and write it again, without using
        # up the step's tries
        import time
        print(f"story: {len(final.split())} words, far short of {floor}; written again in two hours", flush=True)
        raise gem.QuotaWait(time.time() + 2 * 3600, "story writer (full length)")
    return draft, notes, final


def check(story, facts="{}"):
    """The fact check against the sources' fact sheet: an unsupported claim is cut or softened. A failed check is not
    waved through (a true-story channel cannot ship an unchecked story): the step stops and is tried again. An answer
    that is not a whole story keeps the story as written."""
    fixed = gem.text(CHECK.format(facts=facts, story=story), temperature=0.2, max_tokens=30000)
    n0, n1 = len(story.split()), len((fixed or "").split())
    if not fixed or n1 < n0 * 0.85 or n1 > n0 * 1.15:
        print(f"story: the fact check returned {n1} words for {n0}; kept as written", flush=True)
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


PREPAINT = """A painter will turn each picture description below into a painting. A strict checker then rejects any
painting with one of these faults, and every rejection costs hours of repainting:
- lettering anywhere: the painter letters whatever usually carries writing. Papers, reports, letters, registers and
  books must be closed, folded or face down (never open, never with a title or cover); walls are bare (no poster,
  notice, calendar, map or framed picture); clothes are plain (no badge, patch, name tag or emblem); vehicles have no
  number plate, no lettering on doors or sides and a plain grille with no badge; no shop, street or road signs, no
  clock faces, screens or labels. Better still, frame the shot so such things are out of the picture.
- painted smoke, steam or mist, and painted falling rain, snow or lightning (the animation adds those later; flames
  themselves may stay).
- a wrong number of people: say exactly how many people are in the picture.
- broken hands and bodies: hands rest out of sight or at the person's sides; crowded figures are seen from further away.

Rewrite each description so none of these faults can happen. Keep its place, moment, light and mood, and keep every
named person, with their look word for word. A description that is already safe comes back unchanged.

DESCRIPTIONS:
{items}

Answer JSON {{"scenes": [{{"id": n, "image": "the new description, one paragraph"}}]}} with every id."""

PLAIN = (" Everything in the picture is plain and unmarked: plain clothes with no name tag, badge or patch, bare walls "
         "with no poster, map or notice, papers and books closed or face down, vehicles with no number plate, lettering "
         "or badge, no signs or labels anywhere.")


def prepaint(scenes, cast):
    """Every picture description made plain before anything is painted, so a scene passes the vision check the first
    time (ep014: 9 of 43 scenes needed two or three more paintings, nearly all for lettering on papers, books and
    trucks; ep012: 23 of 71). A rewrite that loses a named person or most of the scene is not used: the old words get a
    plain clause instead."""
    names = [str(c.get("name", "")) for c in cast or [] if c.get("name")]
    for i in range(0, len(scenes), 10):
        batch = scenes[i:i + 10]
        try:
            res = gem.text(PREPAINT.format(items=json.dumps([{"id": s["id"], "image": s["image"]} for s in batch],
                                                            ensure_ascii=False)),
                           temperature=0.4, max_tokens=16000, json_mode=True)
            got = {int(x["id"]): " ".join(str(x.get("image", "")).split()) for x in (res or {}).get("scenes", [])
                   if str(x.get("id", "")).isdigit()}
        except Exception as e:
            print("prepaint unavailable:", str(e)[:160], flush=True)
            got = {}
        for s in batch:
            old, new = s["image"], got.get(s["id"], "")
            lost = [n for n in names if n.split()[0] in old and n.split()[0] not in new]
            if new and not lost and len(new.split()) >= max(12, len(old.split()) // 2):
                s["image"] = clean_image_prompt(new)
            else:
                s["image"] = old.rstrip(" .") + "." + PLAIN
    return scenes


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
    out = prepaint(out, c.get("cast", []))
    return {"title": title, "climate": (c.get("world") or {}).get("climate", "temperate"), "cast": c.get("cast", []),
            "world": c.get("world", {}), "scenes": out}


def package(title, story, n, sources=()):
    meta = gem.text(PACKAGE.format(title=title, story=story, n=n), temperature=0.7, max_tokens=4000, json_mode=True)
    if isinstance(meta, dict) and sources:
        meta["sources"] = list(sources)
    return meta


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
