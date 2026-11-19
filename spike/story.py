"""Story engine: series bible (created once) -> new episode -> self-critique -> rewrite -> scene plan.
Nothing here is hand-written per episode; every story is new.
Usage: python story.py <series_dir> [episode_number]"""
import json
import os
import re
import sys

from llm import chat, chat_json

TONE = """TONE AND RULES OF THIS SERIES (the owner's direction):
- Deep, dark, psychological, philosophical stories for adults: depression, stress, loss, grief, heartbreak, loneliness,
  regret, the meaning of a life. Very deep, very dark when the story needs it. Never preachy, never self-help,
  never a moral at the end. Show the inner life through small concrete details.
- The pictures are calm, hand-painted, beautiful places; the story underneath them is heavy. That contrast is the point.
- It must hit the heart and feel true; a listener should recognise their own life in it.
- Safety line (YouTube policy and ads): never describe or show methods of suicide or self-harm, no graphic violence,
  no gore. Darkness lives in thoughts, memories, silences and choices, not in injuries.
- Narrated in English by one warm, intimate storyteller (third person, past tense), slow and quiet.
- No famous names, brands or characters from any existing film or studio."""

BIBLE_PROMPT = TONE + """

Create the series bible for a new YouTube channel of such stories. JSON:
{"series_title": "...", "premise": "...(3-4 sentences)",
 "place": {"description": "an invented town/region with its landscape", "climate": "temperate|tropical_monsoon|tropical_wet|mediterranean|arid|subarctic_polar|highland"},
 "characters": [{"name": "...", "age": n, "who": "inner life, wounds, contradictions (3-4 sentences)",
                 "look": "fixed visual description for illustrations: hair, face, build, usual clothes and colours (one sentence)"}],
 "recurring_places": [{"name": "...", "look": "visual description"}],
 "themes": ["..."]}
2-4 characters. Each episode can stand alone but they share the town and its people."""


def bible(series_dir):
    p = os.path.join(series_dir, "bible.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    print("creating series bible ...")
    b = chat_json(BIBLE_PROMPT, temperature=1.0)
    os.makedirs(series_dir, exist_ok=True)
    json.dump(b, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return b


def write_episode(b, prev, n):
    ctx = json.dumps(b, ensure_ascii=False)
    history = "\n".join(f"Episode {i + 1}: {s}" for i, s in enumerate(prev)) or "(this is the first episode)"
    idea = chat(f"""{TONE}

SERIES BIBLE: {ctx}
PREVIOUS EPISODES: {history}

Invent episode {n}: one new, specific, emotionally devastating but quiet situation (not a cliche), centred on one or two
characters. Give: a title, the core wound, the turning point, the final image, and why it will hit a listener in the chest.
Keep it under 200 words.""", temperature=1.0, max_tokens=1500)
    draft = chat(f"""{TONE}

SERIES BIBLE: {ctx}
EPISODE PLAN: {idea}

Write the full narration of this episode: 1150-1350 words, in short paragraphs (1-4 sentences each).
The first two sentences must make the listener unable to stop listening.
Concrete, sensory, restrained. Let silences and small objects carry the feeling. Weather, light and season should
belong to the place and move with the emotion. End on an image, not an explanation.
Output only the narration text, starting with the title on its own line.""", temperature=0.95, max_tokens=6000)
    critique = chat(f"""You are a ruthless literary editor. Here is a narrated story for a dark, psychological storytelling channel.

{draft}

List its 8 biggest weaknesses: cliches, telling instead of showing, sentimental or preachy lines, slow parts, weak opening,
weak ending, unclear moments, anything that breaks the spell when heard aloud. Be specific (quote lines).""", temperature=0.4, max_tokens=2500)
    final = chat(f"""{TONE}

Rewrite this story fixing every weakness the editor found. Keep what is strong. 1150-1350 words, short paragraphs,
title on the first line, narration only.

STORY:
{draft}

EDITOR:
{critique}""", temperature=0.85, max_tokens=6000)
    return idea, draft, critique, final


SCENE_PROMPT = """You are the director of an illustrated, slowly animated storytelling video. Each scene is ONE painted still image
(hand-painted cozy anime style) shown while the narrator reads the scene's text. The motion (wind, rain, snow, water, clouds,
light, particles) is added later by a physics engine.

SERIES BIBLE (characters' fixed looks, places, climate): {bible}

For EACH scene below, return JSON {{"scenes": [{{"id": n, "image": "...", "weather": "...", "time": "...", "season": "...",
"how": ["delivery note for each paragraph of this scene, in order"], "pause_after": [seconds after each paragraph]}}]}}

Rules for "image" (the still picture):
- Describe one concrete composition that fits the moment: place, light, objects, and which characters are there (use their
  fixed look from the bible every time they appear, so they look the same in every scene).
- People are at rest: sitting, standing still, lying, looking, holding something. NEVER walking, running, jumping or
  mid-gesture (a still image cannot move).
- Never write rain, raindrops, snowfall, falling snow, lightning, storm, fog particles or anything FALLING; describe only the
  sky's state (overcast, low grey clouds, clear night, golden haze) and surfaces (wet road, snow lying on roofs).
- Often show places and details without people (an empty chair, a window, a street at dusk) - not every scene needs a face.
- No text, letters, signs or logos in the image.
"weather": clear|cloudy|overcast|fog|drizzle|rain|downpour|storm|snow|blizzard (what the physics engine will add)
"time": pre_dawn|blue_hour|sunrise|golden_hour|morning|midday|afternoon|sunset|dusk|evening|night|late_night
"season": a season of the bible's climate.
"how": acting notes for a gentle, intimate storyteller, e.g. "barely above a whisper, holding back tears", "flat, numb",
       "a small bitter smile", "slow, letting each word land". They must follow the emotion of the text.
"pause_after": 0.6-2.5 seconds; longer after heavy lines.

SCENES:
{scenes}"""


def split_scenes(text, target_words=40, max_words=55):
    """Consecutive scenes of ~30-55 words. Paragraphs stay whole when they fit; a long paragraph is split at
    sentence ends. Each scene is a list of 'lines' (a paragraph or part of one), read with one delivery note each."""
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    title, paras = lines[0].strip("# *"), lines[1:]
    pieces = []
    for p in paras:
        if len(p.split()) <= max_words:
            pieces.append(p); continue
        sents, cur = re.split(r"(?<=[.!?…”\"])\s+", p), ""
        for snt in sents:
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
        if scenes and sum(len(x.split()) for x in cur) < 15:
            scenes[-1] += cur
        else:
            scenes.append(cur)
    return title, scenes


def plan_scenes(b, text):
    title, scenes = split_scenes(text)
    out = []
    for i in range(0, len(scenes), 8):                                   # annotate in batches (reliable JSON)
        batch = "\n\n".join(f"SCENE {i + k + 1}:\n" + "\n".join(f"[{j + 1}] {p}" for j, p in enumerate(sc)) for k, sc in enumerate(scenes[i:i + 8]))
        res = chat_json(SCENE_PROMPT.format(bible=json.dumps(b, ensure_ascii=False), scenes=batch), temperature=0.6)
        got = {int(s["id"]): s for s in res.get("scenes", [])}
        for k, sc in enumerate(scenes[i:i + 8]):
            s = got.get(i + k + 1, {})
            how = (s.get("how") or []) + ["gentle and slow"] * len(sc)
            pause = (s.get("pause_after") or []) + [1.0] * len(sc)
            out.append({"id": i + k + 1, "paragraphs": sc, "image": clean_image_prompt(s.get("image", "")),
                        "weather": s.get("weather", "clear"), "time": s.get("time", "evening"), "season": s.get("season", ""),
                        "lines": [{"text": p, "how": how[j], "pause": float(min(2.5, max(0.5, pause[j])))} for j, p in enumerate(sc)]})
    return title, out


FALLING = r"(rain|raindrop|drizzl|downpour|snowfall|snowflake|falling snow|snow falling|blizzard|lightning|thunder|storm|hail|sleet|falling|pouring|sheets of|drops? of water)"


def clean_image_prompt(p):
    """The painter must never paint falling weather (it would freeze on screen); the engine adds it. Any clause that
    mentions something falling is dropped whole; poses in motion become still."""
    clauses = re.split(r"(?<=[.;])\s+|,\s+(?=[a-z])", p)
    keep = [c for c in clauses if not re.search(FALLING, c, re.I)]
    p = ", ".join(c.strip().rstrip(",") for c in keep if c.strip())
    p = re.sub(r"\b(walking|running|jumping|strolling|hurrying|rushing)\b", "standing still", p, flags=re.I)
    return p


def replan(ep_dir, series_dir):
    """Redo only the scene plan from an existing story (same story, new split/annotations)."""
    b = bible(series_dir)
    final = open(os.path.join(ep_dir, "story.txt"), encoding="utf-8").read()
    title, scenes = plan_scenes(b, final)
    climate = (b.get("place") or {}).get("climate", "temperate")
    json.dump({"title": title, "climate": climate, "scenes": scenes}, open(os.path.join(ep_dir, "plan.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"replanned: {len(scenes)} scenes")


def main(series_dir, n=None):
    b = bible(series_dir)
    eps = sorted(d for d in os.listdir(series_dir) if d.startswith("ep")) if os.path.isdir(series_dir) else []
    n = n or len(eps) + 1
    ep_dir = os.path.join(series_dir, f"ep{n:03d}")
    os.makedirs(ep_dir, exist_ok=True)
    prev = []
    for d in eps:
        sp = os.path.join(series_dir, d, "summary.txt")
        if os.path.exists(sp):
            prev.append(open(sp, encoding="utf-8").read().strip())
    print(f"writing episode {n} ...")
    idea, draft, critique, final = write_episode(b, prev, n)
    for name, txt in (("idea", idea), ("draft", draft), ("critique", critique), ("story", final)):
        open(os.path.join(ep_dir, f"{name}.txt"), "w", encoding="utf-8").write(txt)
    print("planning scenes ...")
    title, scenes = plan_scenes(b, final)
    climate = (b.get("place") or {}).get("climate", "temperate")
    json.dump({"title": title, "climate": climate, "scenes": scenes}, open(os.path.join(ep_dir, "plan.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    summary = chat(f"Summarise this story in 2 sentences for a series log:\n\n{final}", temperature=0.3, max_tokens=300)
    open(os.path.join(ep_dir, "summary.txt"), "w", encoding="utf-8").write(summary)
    words = len(final.split())
    print(f"episode {n}: '{title}', {words} words, {len(scenes)} scenes -> {ep_dir}")
    return ep_dir


if __name__ == "__main__":
    if sys.argv[1] == "--replan":
        replan(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
