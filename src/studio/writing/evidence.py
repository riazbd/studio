"""The proof pack: facts copied word for word from a source, each with an id. The script may say only what is in here."""
import re

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.providers import llm, wikipedia

MODEL = ("gemini-3.5-flash-lite",)
MAX_CHARS = 60_000
MIN_FACTS = 1
SCHEMA = {"type": "object", "properties": {"facts": {"type": "array", "items": {"type": "string"}}}, "required": ["facts"]}
PROMPT = """From the article below, copy out the 60 facts most useful for a surprising documentary about {name}: numbers, dates, causes, consequences, and comparisons.
Copy each one as a whole sentence, word for word, exactly as it appears. Do not rephrase, join or summarise.
Return JSON: {{"facts": ["a sentence", "another sentence"]}}

Article:
{text}"""


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def gather(topic: dict) -> list[dict]:
    """A fact the model reworded or invented is not in the source, so it never reaches the pack."""
    title = topic["wikipedia"]
    text = wikipedia.article(title)
    if not text:
        return []
    page = _flat(text)
    facts = llm.keyed(llm.complete(PROMPT.format(name=topic["name"], text=text[:MAX_CHARS]), json_schema=SCHEMA, temperature=0.0, models=MODEL), "facts").get("facts", [])
    real = [f for f in dict.fromkeys(_flat(f) for f in facts) if f and f in page]
    return [{"id": f"E{i}", "quote": f, "url": wikipedia.url(title), "source": f"Wikipedia: {title}"} for i, f in enumerate(real, 1)]


def run(store, p) -> dict:
    pack = gather(p.topic)
    if len(pack) < MIN_FACTS:
        raise CheckFailed(f"no usable facts found for {p.topic.get('name')}")
    jsonio.write(store.workdir(p) / "evidence.json", pack)
    return {"facts": len(pack)}
