"""What a viewer sees before pressing play, and what search engines read.

From the research of 9 November 2026: the first lines of the description are what search results and Google show, so
they carry the subject in the words people search for (taken free from YouTube's own search suggestions); chapter labels
become Google's "key moments", so they read like searches; up to 3 hashtags show above the title; tags play a minimal
role (YouTube's words) but cost nothing. Everything a model writes here is checked: a number not in the script, or a
chapter list that does not match, falls back to the script's own words."""
import re

from studio.core import jsonio, lessons
from studio.core.errors import CheckFailed, LLMError
from studio.core.numbers import numbers, value
from studio.packaging import captions
from studio.providers import llm, youtube_public

MAX_TITLE = 100
MAX_DESCRIPTION = 4800  # YouTube allows 5000
MIN_CHAPTERS = 3  # YouTube ignores fewer
MAX_LABEL = 60
MAX_TAGS = 450  # characters; YouTube allows 500
BREAK = "\n\n"
CHECKED = "Every claim is checked against the sources below."
META = re.compile(r"\b(viewers?|this (video|film|documentary)|in this|we will|you will|you'll)\b", re.I)  # about the video, not the story
SUBSCRIBE = "Subscribe for the real story behind the money: https://www.youtube.com/channel/{id}?sub_confirmation=1"
MODELS = ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite")  # one call a film; Lite only copied the narration back
PROMPT = """You prepare the YouTube description of a documentary, for viewers and for search engines. Write:
- summary: 2 sentences in your own words, under 300 characters, saying what the viewer will find out. Start with the
  subject's proper name with correct capitals, and use the most relevant search phrase below naturally. Do not copy the
  narration. Only facts from the narration, with who did what exactly as the narration says; no numbers that are not
  in it; no hype words. Tell the story itself: never write about the video or the viewer ("Viewers will see", "In this video").
- chapters: rewrite each chapter title below as the plain words someone would type into a search box to find that part,
  for example "Why Britain joined the ERM" or "How George Soros bet against the pound". Not the original titles.
  Under 60 characters each, exactly {n}, in order.
- hashtags: 3 single-word hashtags without spaces, most specific first.
- tags: the search phrases below that are really about this film (leave out memes, songs, people with the same name).
- series: the playlist this film belongs in, 2 to 4 words, like "Currency Crises" or "Company Stories". Reuse one of
  these if it fits: {series}
Return JSON: {{"summary": "...", "chapters": ["..."], "hashtags": ["#..."], "tags": ["..."], "series": "..."}}

Title: {title}
Chapters, with what each covers: {chapters}
Search phrases people type: {phrases}
Narration: {opening}"""


LANGUAGES = ("es", "pt", "hi", "id", "de", "fr")  # the largest YouTube audiences after English
TRANSLATE = """Translate this YouTube title and summary into each language: {languages}. Keep names, numbers and the
meaning exactly; natural, not word for word; the title stays short.
Return JSON: {{"es": {{"title": "...", "summary": "..."}}}}

Title: {title}
Summary: {summary}"""
TITLE_MIN, TITLE_MAX = 30, 70
TITLES = """Write 6 YouTube titles for this documentary, for a channel of {niche}. What the research on 747 explainer videos
found (November 2026):
- A confident statement beats a question: never end with a question mark.
- Name the subject in the first 3 to 5 words, the way a searcher would type it, then make a claim that opens one gap.
- The breakout patterns: "X Is Breaking", "Why [surprising fact]", "How [actor] [strong verb] [object]", "The [adjective]
  [noun] of X", "How a single X [changed] Y".
- 35 to 60 characters. True to the film: no number or claim the narration does not make. No all-caps words, no emoji.
- The thumbnail already says "{thumb}": do not repeat those words.
Return JSON: {{"titles": ["best first", "..."]}}

Working title: {title}
{pitch}Search phrases people type: {phrases}
{lessons}Narration: {opening}"""


def pitch_line(pitch: dict | None) -> str:
    """The idea the film was made from (writing.story), for the title writer: every title carries its gap."""
    if not pitch:
        return ""
    return (f"The film is made from this idea; every title carries its gap, as a claim: hook \"{pitch.get('hook', '')}\", "
            f"question \"{pitch.get('question', '')}\", the easy answer it overturns \"{pitch.get('myth', '')}\". "
            f"The pitch's own title: \"{pitch.get('title', '')}\".\n")


def with_pitch(named: list[str], pitch: dict | None, script: dict, thumb: str) -> list[str]:
    """The three titles for Test & Compare: the model's best, the pitch's own title when it passes the same rules, the
    writer's title, then the model's others."""
    own = titles([pitch.get("title", "")], script, thumb) if pitch else []
    return list(dict.fromkeys(named[:1] + own + [script["title"]] + named[1:]))[:3]


def titles(raw, script: dict, thumb: str) -> list[str]:
    """The model's titles that pass: length, no question, numbers from the script, not the thumbnail's words again."""
    out = []
    shown = set(thumb.upper().split())
    for t in (raw.get("titles") if isinstance(raw, dict) else raw) or []:
        t = " ".join(str(t).split())
        words = set(t.upper().replace(".", "").split())
        if (TITLE_MIN <= len(t) <= TITLE_MAX and not t.endswith("?") and _in_script(t, script) and not t.isupper()
                and not (shown and shown <= words) and t not in out):
            out.append(t)
    return out


def _stamp(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _in_script(text: str, script: dict) -> bool:
    held = {value(t) for c in script["chapters"] for s in c["sentences"] for t in numbers(s["text"])} | {value(t) for t in numbers(script["title"])}
    return all(value(t) in held for t in numbers(text))


def checked(extra: dict | None, script: dict, chapters: list[dict], phrases: list[str]) -> dict:
    """The model's summary, labels, hashtags and tags, keeping only what passes; the rest falls back to the script."""
    extra = extra if isinstance(extra, dict) else {}
    out = {"summary": "", "labels": [], "hashtags": [], "tags": []}
    summary = str(extra.get("summary", "")).strip()
    if summary and len(summary) <= 400 and _in_script(summary, script) and not META.search(summary):
        out["summary"] = summary
    labels = [str(x).strip() for x in extra.get("chapters") or []]
    if len(labels) == len(chapters) and all(0 < len(x) <= MAX_LABEL and _in_script(x, script) for x in labels):
        out["labels"] = labels
    tags = [re.sub(r"[^0-9A-Za-z]", "", str(h)) for h in extra.get("hashtags") or []]
    out["hashtags"] = ["#" + t for t in tags if t and not t.isdigit()][:3]
    known = {p.casefold() for p in phrases}
    out["tags"] = [t for t in (str(x).strip() for x in extra.get("tags") or []) if t.casefold() in known]
    return out


def credits(music: list[str]) -> str:
    """The tracks under the film, as the Audio Library names its files: "Title - Artist.mp3"."""
    names = [f.rsplit(".", 1)[0].rsplit(" - ", 1) for f in music]
    return "Music: " + "; ".join(f"{n[0]} by {n[1]}" if len(n) == 2 else n[0] for n in names) + " (YouTube Audio Library)" if names else ""


def build(script: dict, chapters: list[dict], pack: list[dict], used: set[str], topic: dict, extra: dict | None = None, channel_id: str = "",
          music: list[str] | None = None) -> dict:
    extra = extra or {}
    sentences = [s["text"] for c in script["chapters"] for s in c["sentences"]]
    parts = [extra.get("summary") or " ".join(sentences[:2])]
    if len(chapters) >= MIN_CHAPTERS and chapters[0]["start"] == 0:
        labels = extra.get("labels") or [c["title"] for c in chapters]
        parts.append("\n".join(f'{_stamp(c["start"])} {label}' for c, label in zip(chapters, labels)))
    seen = dict.fromkeys((e["source"], e["url"]) for e in pack if e["id"] in used)
    if seen:
        parts.append(CHECKED + "\nSources:\n" + "\n".join(f"{name}: {url}" for name, url in seen))
    if music:
        parts.append(credits(music))
    if channel_id:
        parts.append(SUBSCRIBE.format(id=channel_id))
    if extra.get("hashtags"):
        parts.append(" ".join(extra["hashtags"]))
    tags, size = [], 0
    for t in [topic.get("name", ""), *extra.get("tags", [])]:
        if t and t.casefold() not in {x.casefold() for x in tags} and size + len(t) + 1 <= MAX_TAGS:
            tags.append(t)
            size += len(t) + 1
    return {"title": script["title"][:MAX_TITLE], "description": "\n\n".join(parts)[:MAX_DESCRIPTION], "tags": tags}


def store_series(store) -> list[str]:
    """The series playlists the channel already has."""
    try:
        return list(jsonio.read(store.channel.data / "playlists.json", {}))
    except AttributeError:
        return []


def localize(title: str, description: str, summary: str) -> dict:
    """The title, and the description with its summary translated, for viewers in other languages; nothing if it fails."""
    try:
        res = llm.complete(TRANSLATE.format(languages=", ".join(LANGUAGES), title=title, summary=summary), json_schema={}, temperature=0.2,
                           models=("gemini-3.5-flash-lite", "gemini-3.6-flash"))
    except LLMError:
        return {}
    out = {}
    for lang in LANGUAGES:
        got = res.get(lang) if isinstance(res, dict) else None
        if isinstance(got, dict) and str(got.get("title", "")).strip() and str(got.get("summary", "")).strip():
            out[lang] = {"title": str(got["title"]).strip()[:MAX_TITLE], "description": description.replace(summary, str(got["summary"]).strip(), 1)[:MAX_DESCRIPTION]}
    return out


def phrases_for(topic: dict) -> list[str]:
    seeds = list(dict.fromkeys(x for x in (topic.get("wikipedia"), topic.get("name")) if x))
    found = []
    for q in seeds + [f"{seeds[0]} explained"] if seeds else []:
        found += [g for g in youtube_public.suggestions(q) if g not in found]
    return found[:30]


def run(store, p) -> dict:
    wd = store.workdir(p)
    script = jsonio.read(wd / "script.json", None)
    pack = jsonio.read(wd / "evidence.json", None)
    plan = jsonio.read(wd / "shots.json", None)
    if not script or pack is None or not plan:
        raise CheckFailed("the script, evidence or shot plan is missing")
    used = {i for c in script["chapters"] for s in c["sentences"] for i in s.get("sources", [])}
    chapters = plan.get("chapters", [])
    phrases = phrases_for(p.topic)
    opening = " ".join(s["text"] for c in script["chapters"] for s in c["sentences"])[:3000]
    try:
        covers = [f'{c["title"]}: ' + " ".join(s["text"] for s in sc["sentences"][:3]) for c, sc in zip(chapters, script["chapters"])]
        raw = llm.complete(PROMPT.format(n=len(chapters), title=script["title"], chapters=covers, series=", ".join(store_series(store)) or "(none yet)",
                                         phrases=phrases or "(none found)", opening=opening), json_schema={}, temperature=0.3, models=MODELS)
    except LLMError:
        raw = {}
    extra = checked(raw, script, chapters, phrases)
    thumb = jsonio.read(wd / "thumb.json", {}).get("words", "")
    pitched = jsonio.read(wd / "pitch.json", None)
    try:
        named = titles(llm.complete(TITLES.format(niche=store.channel.niche or store.channel.format, thumb=thumb, title=script["title"], phrases=phrases or "(none found)", opening=opening[:2000],
                                                  pitch=pitch_line(pitched),
                                                  lessons=lessons.brief(store.channel, ("packaging", "subject"))),
                                    json_schema={}, temperature=0.8, models=MODELS), script, thumb)
    except LLMError:
        named = []
    named = with_pitch(named, pitched, script, thumb)  # the best goes up; the pitch's and the writer's own titles are among the three for Test & Compare
    voice = jsonio.read(wd / "audio" / "words.json", None)
    if voice and voice.get("words"):
        (wd / "captions.srt").write_text(captions.srt(script, voice["words"], voice["seconds"]), encoding="utf-8")
    meta = build({**script, "title": named[0]}, chapters, pack, used, p.topic, extra, store.channel.youtube_id,
                 music=(p.steps.get("render") or {}).get("music"))
    summary = meta["description"].split(BREAK, 1)[0]
    series = " ".join(str(raw.get("series", "")).split())[:60] if isinstance(raw, dict) else ""
    return {**meta, "titles": named, "keywords": phrases[:10], "series": series, "localizations": localize(meta["title"], meta["description"], summary)}
