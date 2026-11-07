"""The proof pack: facts copied word for word from real sources, each with an id and its address. The script may say only what is in here.
A fact the model reworded or invented is not on the page, so it never reaches the pack."""
import re

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import llm, sources, wikipedia

MODEL = ("gemini-3.5-flash-lite",)
MAX_CHARS = 60_000
MIN_FACTS = 1
MAX_SOURCES = 8
MIN_WORDS = 4  # shorter than this is a heading
SCHEMA = {"type": "object", "properties": {"facts": {"type": "array", "items": {"type": "string"}}}, "required": ["facts"]}
PROMPT = """From the text below, copy out up to {count} facts most useful for a surprising documentary about {name}, answering: {angle}
Prefer numbers, dates, causes, consequences, comparisons and things most people would not expect.
Copy each one as a whole sentence, word for word, exactly as it appears. Do not rephrase, join or summarise. Leave out anything that is advertising or site navigation.
Return JSON: {{"facts": ["a sentence", "another sentence"]}}

Text:
{text}"""
TRUST = """Which of these web pages would a careful documentary team trust for facts about {name}? Keep government bodies, international organisations, universities, research institutes, established news outlets and respected trade publications. Drop content farms, personal blogs, marketing pages, and sites you do not recognise.
Return JSON: {{"keep": ["url", "url"]}}

{pages}"""
SEARCHES = ("{angle}", "{name} surprising numbers and statistics", "{name} recent changes and what happened next")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _facts(topic: dict, angle: str, text: str, count: int) -> list[str]:
    res = llm.complete(PROMPT.format(count=count, name=topic["name"], angle=angle, text=text[:MAX_CHARS]), json_schema=SCHEMA, temperature=0.0, models=MODEL)
    page = _flat(text)
    return [f for f in (_flat(x) for x in llm.keyed(res, "facts").get("facts", [])) if f in page and "***" not in f and len(f.split()) >= MIN_WORDS]


def _trusted(topic: dict, hits: list[dict]) -> list[dict]:
    if not hits:
        return []
    listing = "\n".join(f'{h["url"]} | {h["site"]} | {h["title"]}' for h in hits)
    res = llm.complete(TRUST.format(name=topic["name"], pages=listing), json_schema={}, temperature=0.0, models=MODEL)
    keep = set(llm.keyed(res, "keep").get("keep", []))
    return [h for h in hits if h["url"] in keep]


def _pages(topic: dict, angle: str) -> list[dict]:
    hits, seen = [], set()
    for q in SEARCHES:
        for hit in sources.search(q.format(angle=angle, name=topic["name"])):
            if hit["url"] not in seen:
                seen.add(hit["url"])
                hits.append(hit)
    pages = []
    for hit in _trusted(topic, hits):
        if len(pages) >= MAX_SOURCES:
            break
        page = sources.fetch(hit["url"])
        if page:
            pages.append({**page, "site": hit["site"]})
    return pages


def gather(topic: dict) -> list[dict]:
    angle = topic.get("angle") or f"why {topic['name']} matters more than anyone thinks"
    found = []
    title = topic["wikipedia"]
    text = wikipedia.article(title)
    if text:
        found += [(f, wikipedia.url(title), f"Wikipedia: {title}") for f in _facts(topic, angle, text, 40)]
    for page in _pages(topic, angle):
        label = f'{page["title"]} ({page["site"]})' if page["title"] else page["site"]
        found += [(f, page["url"], label) for f in _facts(topic, angle, page["text"], 15)]
    unique, seen = [], set()
    for quote, url, source in found:
        if quote not in seen:
            seen.add(quote)
            unique.append({"id": f"E{len(unique) + 1}", "quote": quote, "url": url, "source": source})
    return unique


def run(store, p) -> dict:
    pack = gather(p.topic)
    if len(pack) < MIN_FACTS:
        raise CheckFailed(f"no usable facts found for {p.topic.get('name')}")
    jsonio.write(store.workdir(p) / "evidence.json", pack)
    return {"facts": len(pack), "sources": len({e["url"] for e in pack})}
