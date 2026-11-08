"""The writer works only from the proof pack. Code checks every number and name, a model from another family checks the sense,
and whatever fails goes back to the writer in plain words. A script that still fails stops the video."""
import json

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError
from studio.providers import llm
from studio.writing import verify

MODELS = ("gemini-3.8-flash", "gemini-3.6-flash")  # 20 requests a day each
TRIES = 3
MAX_CUT = 12  # more wrong sentences than this is a bad draft
MIN_WORDS = 1300  # about 8 minutes spoken; under this the film has not earned a mid-roll
SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}, "chapters": {"type": "array", "items": {"type": "object", "properties": {
    "title": {"type": "string"}, "sentences": {"type": "array", "items": {"type": "object", "properties": {
        "text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["text", "sources"]}}},
    "required": ["title", "sentences"]}}}, "required": ["title", "chapters"]}
DOUBT = {"type": "object", "properties": {"unsupported": {"type": "array", "items": {"type": "object", "properties": {
    "sentence": {"type": "string"}, "why": {"type": "string"}}, "required": ["sentence", "why"]}}}, "required": ["unsupported"]}

PROMPT = """Write the narration of a YouTube documentary about: {name}.
The question this film answers: {angle}

You are a sharp friend telling a story you can't wait to tell, not an encyclopedia. The facts below are your evidence, not your outline.
- Choose only the facts that serve the question, about 20 to 30 of them. Leave the rest out, however interesting.
- Open in the middle of a surprising true situation. Within 3 sentences, raise the question. Every chapter gives a new piece of the answer and opens a new reason to keep watching. The last chapter answers it.
- Most sentences explain: what a fact means, why it mattered, what it led to. Use plain cause and effect. State at most one fact in a sentence.
- Never invent a scene. No weather, no feelings, no sounds, no people doing things unless a fact says so. The drama comes from the facts themselves and from what they imply.
- Do not lean on "imagine" or "think about": use each at most once in the film.
- Short spoken sentences, about 15 words. Everyday words. No technical classes, exact clock times, unit conversions or lists of names, unless one is the point.
- No filler: never "in this video", "let's dive in", or "buckle up".
Length: 1,500 to 1,900 words in 5 to 7 chapters.

Rules that a program will check:
- Every sentence stating a fact lists the ids of the facts behind it in "sources". Use only the facts below; add nothing from memory.
- Every number and date must appear in a cited fact. Write quantities in digits (6 days, not six days); words like "first" and names like "Six-Day War" stay as they are in the fact. Add "about" only when rounding a big amount.
- Every name of a person, place or organisation must appear in a cited fact, spelled the same way. Do not add titles the fact doesn't use.
- Tell it in your own spoken words: never paste a fact's sentence as it stands. No brackets.
- A sentence with no source may only tell the story, explain, or ask a question, with no new facts or numbers in it.

Return JSON: {{"title": "...", "chapters": [{{"title": "...", "sentences": [{{"text": "...", "sources": ["E1"]}}]}}]}}

Facts:
{facts}
{fixes}"""

SECOND = """Fact-check this documentary narration against the facts given. Nothing outside the facts counts as known.
List a sentence only if it states something that could be true or false about the world and the facts do not contain it: an event, a detail of a scene, a cause, a number, a feeling someone had, or the weather. Also list anything that contradicts the facts.
Do not list: rhetorical questions, the narrator's own interpretation or opinion, general explanation of what a fact means, or a fair rewording of a cited fact, even if the words differ or a fact was split across sentences.
Return JSON: {{"unsupported": [{{"sentence": "...", "why": "..."}}]}}, with an empty list if none are wrong.

Facts:
{facts}

Sentences:
{lines}"""


def _second_opinion(draft: dict, pack: list[dict]) -> list[dict]:
    """A different family of model catches what the writer's own family believes. No second model available is not a pass."""
    lines = [{"sentence": s["text"], "sources": s.get("sources", [])} for c in draft["chapters"] for s in c["sentences"]]
    prompt = SECOND.format(facts=json.dumps(pack), lines=json.dumps(lines))
    return llm.keyed(llm.complete(prompt, json_schema=DOUBT, temperature=0.0, other_family=True), "unsupported").get("unsupported", [])


def _words(draft: dict) -> int:
    return sum(len(s["text"].split()) for c in draft["chapters"] for s in c["sentences"])


def _review(draft: dict, pack: list[dict], topic: dict) -> list[str]:
    """Everything wrong with a draft: code first, because the other model's time is scarcer."""
    problems = verify.check(draft, pack, subject=topic["name"])
    if _words(draft) < MIN_WORDS:
        problems.append(f"the film is {_words(draft)} words and must be at least {MIN_WORDS}: add explanation, not facts")
    if not problems:
        problems = [f'"{d["sentence"]}": {d.get("why", "")}' for d in _second_opinion(draft, pack) if isinstance(d, dict) and d.get("sentence")]
    return problems


def _cut(draft: dict, problems: list[str]) -> int:
    """Take out every sentence a problem names. Returns how many went."""
    gone = 0
    for chapter in draft["chapters"]:
        keep = [s for s in chapter["sentences"] if not any(f'"{s["text"]}"' in p for p in problems)]
        gone += len(chapter["sentences"]) - len(keep)
        chapter["sentences"] = keep
    return gone


def _last_resort(draft: dict, problems: list[str], pack: list[dict], topic: dict) -> tuple[dict, int]:
    """A film is not lost for a few bad sentences. A bad draft is, and a film cut below its length is."""
    cut = 0
    for _ in range(2):  # the code's complaints, then the other model's about what remains
        if not problems:
            break
        if len(problems) > MAX_CUT:
            raise CheckFailed(f"the script still has {len(problems)} problems after {TRIES} tries: {problems[0]}")
        cut += _cut(draft, problems)
        if not _words(draft) or _words(draft) < MIN_WORDS:
            raise CheckFailed(f"cutting {cut} sentences leaves too short a film: {problems[0]}")
        problems = _review(draft, pack, topic)
    if problems:
        cut += _cut(draft, problems)
        if not _words(draft) or _words(draft) < MIN_WORDS:
            raise CheckFailed(f"cutting {cut} sentences leaves too short a film: {problems[0]}")
    return draft, cut


def write(topic: dict, pack: list[dict], log=None) -> tuple[dict, int, int]:
    """(the script, how many drafts it took, how many sentences were cut at the end). log(attempt, draft, problems) hears every draft."""
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    angle = topic.get("angle") or f"why {topic['name']} matters more than anyone thinks"
    fixes, draft, problems = "", None, []
    for attempt in range(1, TRIES + 1):
        draft = llm.complete(PROMPT.format(name=topic["name"], angle=angle, facts=facts, fixes=fixes), json_schema=SCHEMA, temperature=0.8, models=MODELS)
        problems = _review(draft, pack, topic)
        if log:
            log(attempt, draft, problems)
        if not problems:
            return draft, attempt, 0
        fixes = ("\nYour last draft is below. Keep every sentence that is not listed as wrong, word for word, and change only these:\n"
                 + "\n".join(f"- {x}" for x in problems) + "\n\nLast draft:\n" + json.dumps(draft, ensure_ascii=False))
    if _words(draft) < MIN_WORDS:
        raise CheckFailed(f"the script is {_words(draft)} words after {TRIES} tries")
    draft, cut = _last_resort(draft, problems, pack, topic)
    return draft, TRIES, cut


def run(store, p) -> dict:
    folder = store.workdir(p)
    pack = jsonio.read(folder / "evidence.json", None)
    if not pack:
        raise CheckFailed("the proof pack is missing")
    seen = []

    def log(attempt, draft, problems):  # kept even when the film holds: the only way to tell a careless writer from a fussy checker
        seen.append({"attempt": attempt, "draft": draft, "problems": problems})
        jsonio.write(folder / "script_attempts.json", seen)
    try:
        draft, attempts, cut = write(p.topic, pack, log)
    except LLMError as e:
        raise CheckFailed(f"no writer available: {e}") from e
    for c in draft["chapters"]:
        c["text"] = " ".join(s["text"] for s in c["sentences"])
    jsonio.write(folder / "script.json", draft)
    return {"attempts": attempts, "cut": cut, "title": draft["title"]}
