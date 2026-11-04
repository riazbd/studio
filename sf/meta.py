"""YouTube title, description and tags."""
from sf import llm
from sf.script import Script, prompt

MAX_TITLE = 70


def clip_title(title: str, limit: int = MAX_TITLE) -> str:
    title = " ".join(title.split()).strip(" -|")
    if len(title) <= limit:
        return title
    cut = title[:limit + 1].rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-|")


def _stamp(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _pick_title(titles: list[str], logline: str, kind: str) -> str:
    """The critic picks the strongest of the options; any failure keeps the first."""
    if len(titles) < 2:
        return titles[0]
    try:
        res = llm.complete(prompt("pick_title", format="Shorts" if kind == "short" else "films", logline=logline,
                                  titles="\n".join(f"{i}: {t}" for i, t in enumerate(titles))),
                           json_schema={}, temperature=0.2)
        best = int(res.get("best", 0))
        return titles[best] if 0 <= best < len(titles) else titles[0]
    except (llm.LLMError, ValueError, TypeError, AttributeError):
        return titles[0]


def write(script: Script, kind: str, chapter_starts: list[float] | None = None, long_url: str | None = None,
          sources_url: str | None = None) -> dict:
    fmt = "vertical YouTube Short" if kind == "short" else "hand-painted animated film (10-14 minutes, in chapters)"
    m = llm.complete(prompt("meta", format=fmt, title=script.title, narration=script.narration[:6000]),
                     json_schema={}, temperature=0.7)
    options = [clip_title(str(t)) for t in (m.get("titles") or []) if str(t).strip()]
    options = options or [clip_title(str(m.get("title") or script.title))]
    title = _pick_title(options, script.bible.get("logline", script.title), kind)
    desc = str(m.get("description", "")).strip()
    tags = [str(t).strip("# ") for t in (m.get("tags") or []) if str(t).strip()][:15]
    extra = []
    if kind == "long" and chapter_starts and len(chapter_starts) == len(script.chapters):
        extra.append("\n".join(f"{_stamp(t if i else 0)} {c}" for i, (t, c) in enumerate(zip(chapter_starts,
                                                                                           script.chapters))))
    if script.teaser_of:
        extra.append(f"Full story on the channel: {long_url}" if long_url else "Full story on the channel.")
    if script.true_story:
        extra.append("Based on a true story. Illustrated and narrated with AI.")
        if sources_url:
            extra.append(f"Sources: {sources_url}")
    else:
        tradition = str(script.bible.get("tradition", "")).strip().rstrip(".")
        if tradition:
            article = "" if tradition.lower().startswith(("a ", "an ", "the ")) else (
                "an " if tradition[:1].lower() in "aeiou" else "a ")
            extra.append(f"Retold from {article}{tradition}.")
        extra.append("Illustrated and narrated with AI.")
    if kind == "short":
        extra.append("#shorts")
        tags = tags + ["shorts"]
    # YouTube caps all tags together at 500 characters
    while sum(len(t) + 1 for t in tags) > 480:
        tags.pop(-2 if kind == "short" else -1)
    return {"title": title, "titles": options, "description": "\n\n".join([desc] + extra)[:4900], "tags": tags,
            "thumb_words": str(m.get("thumb_words", "")).upper()}
