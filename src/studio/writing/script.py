"""The writer works only from the proof pack. Code checks every number and name, a model from another family checks the sense,
and whatever fails goes back to the writer in plain words. A script that still fails stops the video."""
import json

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError
from studio.providers import llm
from studio.writing import verify

MODELS = ("gemini-3.8-flash", "gemini-3.6-flash")  # 20 requests a day each
TRIES = 3
SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}, "chapters": {"type": "array", "items": {"type": "object", "properties": {
    "title": {"type": "string"}, "sentences": {"type": "array", "items": {"type": "object", "properties": {
        "text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["text", "sources"]}}},
    "required": ["title", "sentences"]}}}, "required": ["title", "chapters"]}
DOUBT = {"type": "object", "properties": {"unsupported": {"type": "array", "items": {"type": "object", "properties": {
    "sentence": {"type": "string"}, "why": {"type": "string"}}, "required": ["sentence", "why"]}}}, "required": ["unsupported"]}

PROMPT = """Write the narration of a YouTube documentary about: {name}.
Why this subject now: {why}

Voice: a sharp friend explaining something surprising. Short spoken sentences, concrete and specific. No filler, no "in this video", no "let's dive in".
Open with a surprising true situation in the first two sentences, and raise a question the whole film answers. Each chapter turns on a new reason to keep watching. End by answering the question.
Length: about 1,700 words in 5 to 7 chapters.

Rules that a program will check:
- Every sentence stating a fact lists the ids of the facts behind it in "sources". Use only the facts below; add nothing from memory.
- Every number and date must appear in a cited fact. Write quantities in digits (6 days, not six days); words like "first" and names like "Six-Day War" stay as they are in the fact. Add "about" only when rounding a big amount.
- Tell it in your own spoken words: never paste a fact's sentence as it stands.
- Every name of a person, place or organisation must appear in a cited fact.
- A sentence with no source may only tell the story or ask a question, with no facts or numbers in it.

Return JSON: {{"title": "...", "chapters": [{{"title": "...", "sentences": [{{"text": "...", "sources": ["E1"]}}]}}]}}

Facts:
{facts}
{fixes}"""

SECOND = """Each sentence below cites facts. List the sentences the cited facts do not actually support, or that claim a cause the facts do not state.
A sentence with no sources may only tell the story or ask a question; list it if it states a fact.
Return JSON: {{"unsupported": [{{"sentence": "...", "why": "..."}}]}}, with an empty list if all are supported.

Facts:
{facts}

Sentences:
{lines}"""


def _second_opinion(draft: dict, pack: list[dict]) -> list[dict]:
    """A different family of model catches what the writer's own family believes. No second model available is not a pass."""
    lines = [{"sentence": s["text"], "sources": s.get("sources", [])} for c in draft["chapters"] for s in c["sentences"]]
    prompt = SECOND.format(facts=json.dumps(pack), lines=json.dumps(lines))
    return llm.complete(prompt, json_schema=DOUBT, temperature=0.0, other_family=True)["unsupported"]


def write(topic: dict, pack: list[dict]) -> tuple[dict, int]:
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    fixes = ""
    for attempt in range(1, TRIES + 1):
        draft = llm.complete(PROMPT.format(name=topic["name"], why=topic["why"], facts=facts, fixes=fixes), json_schema=SCHEMA, temperature=0.8, models=MODELS)
        problems = verify.check(draft, pack, subject=topic["name"])
        if not problems:
            problems = [f'"{d["sentence"]}": {d["why"]}' for d in _second_opinion(draft, pack)]
        if not problems:
            return draft, attempt
        fixes = ("\nYour last draft is below. Keep every sentence that is not listed as wrong, word for word, and change only these:\n"
                 + "\n".join(f"- {x}" for x in problems) + "\n\nLast draft:\n" + json.dumps(draft, ensure_ascii=False))
    raise CheckFailed(f"the script still fails after {TRIES} tries: {problems[0]}")


def run(store, p) -> dict:
    folder = store.workdir(p)
    pack = jsonio.read(folder / "evidence.json", None)
    if not pack:
        raise CheckFailed("the proof pack is missing")
    try:
        draft, attempts = write(p.topic, pack)
    except LLMError as e:
        raise CheckFailed(f"no writer available: {e}") from e
    for c in draft["chapters"]:
        c["text"] = " ".join(s["text"] for s in c["sentences"])
    jsonio.write(folder / "script.json", draft)
    return {"attempts": attempts, "title": draft["title"]}
