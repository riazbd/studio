"""The idea before the sentences, and an editor after them (16 Nov 2026). The first three films were generic subjects told
without an idea, and half their viewers left in the first 90 seconds. The channels this one now learns from win on the
idea: Modern MBA tells the money behind something viewers have noticed in their own lives, How Money Works says plainly
what it thinks. So the writer gets a pitch chosen from several, and the finished script is scored by an editor; a weak
one is written once more with the editor's notes. Nothing here can stop a film: a model that is down means no pitch or no
score, and the film goes on as it would have."""
import json

from studio.core.errors import LLMError
from studio.providers import llm

WRITER = ("gemini-3.8-flash", "gemini-3.6-flash")
CHEAP = ("gemini-3.5-flash-lite", "gemini-3.6-flash")
PITCHES = 5
PITCH_KEYS = ("hook", "question", "myth", "answer", "view", "title")
RUBRIC = ("hook", "pull", "turns", "view", "story", "voice")
BAR = 7  # the weakest part, out of 10

PITCH_HEAD = "Pitch a YouTube film"
PITCH_PROMPT = PITCH_HEAD + """ about: {name}.
A first idea for it: {angle}
It is for {channel}. {audience}

Give {n} different pitches, each a different way into the same facts. A pitch that wins starts from something viewers have
noticed in their own lives, or a name everyone knows, and shows them the money behind it they never saw. For each:
- hook: the first one or two spoken sentences. Something viewers have noticed in their own lives or know by name, made
  strange, with a number or a name from the facts. No greeting, no "in this video".
- question: the one question the film answers, as a viewer would ask it.
- myth: the easy answer most people would give, which the facts show is wrong or only half the story.
- answer: the real answer, from the facts, in one sentence.
- view: our point of view on it, said plainly, a little dry, the way a sharp friend would; it judges what happened, from
  the facts. Never advise anyone what to buy, sell, invest in or do with their money.
- title: under 60 characters, a question or a claim a viewer would click, promising nothing the answer does not deliver.
Use only the facts below for every number and name.

Return JSON: {{"pitches": [{{"hook": "...", "question": "...", "myth": "...", "answer": "...", "view": "...", "title": "..."}}]}}

Facts:
{facts}"""
PITCH_SCHEMA = {"type": "object", "properties": {"pitches": {"type": "array", "items": {"type": "object", "properties": {
    k: {"type": "string"} for k in PITCH_KEYS}, "required": list(PITCH_KEYS)}}}, "required": ["pitches"]}

PICK_HEAD = "You choose which film a YouTube channel makes"
PICK_PROMPT = PICK_HEAD + """. Below are pitches for one film. Choose the one most people would click on and keep
watching: a hook from viewers' own lives or a name they know, a question they would really ask, a myth they believe, an
answer that surprises, and a view worth hearing. Truth comes first: a pitch that promises more than its answer delivers loses.
Return JSON: {{"best": the number of the pitch, "why": "..."}}

{pitches}"""
PICK_SCHEMA = {"type": "object", "properties": {"best": {"type": "integer"}, "why": {"type": "string"}}, "required": ["best"]}

EDIT_PROMPT = """You are the editor of a YouTube channel that explains the money behind everyday things. Score this
narration from 0 to 10 on each of these, as a viewer would feel it:
- hook: do the first 20 seconds make a viewer need the answer?
- pull: does every chapter end on a reason to keep watching?
- turns: does each chapter change what the viewer thought, rather than add more of the same?
- view: does the narrator say plainly what they think, at the right moments?
- story: is it a chain of cause and effect, never a list of facts read one after another?
- voice: does it sound like a sharp person talking, never like an encyclopedia or an AI?
Then give at most 6 notes, each naming the chapter and saying exactly what to change. Notes may move, cut, sharpen or
reorder what is there, and say where the view belongs; they bring no new facts, numbers or names.

The pitch it was written from:
{pitch}

Return JSON: {{"scores": {{"hook": 0, "pull": 0, "turns": 0, "view": 0, "story": 0, "voice": 0}}, "notes": ["..."]}}

Narration, by chapter:
{script}"""
EDIT_SCHEMA = {"type": "object", "properties": {"scores": {"type": "object", "properties": {k: {"type": "integer"} for k in RUBRIC},
    "required": list(RUBRIC)}, "notes": {"type": "array", "items": {"type": "string"}}}, "required": ["scores", "notes"]}


def _whole(p) -> bool:
    return isinstance(p, dict) and all(isinstance(p.get(k), str) and p[k].strip() for k in PITCH_KEYS)


def pitch(topic: dict, pack: list[dict], channel=None) -> dict | None:
    """The pitch the editor chose, or None when no model would give one."""
    who = f"{channel.name}, a channel of {channel.niche or channel.format}" if channel else "an explainer channel"
    viewers = f"Its viewers: {channel.audience}." if channel is not None and getattr(channel, "audience", "") else ""
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    prompt = PITCH_PROMPT.format(name=topic["name"], angle=topic.get("angle") or topic["name"], channel=who, audience=viewers, n=PITCHES, facts=facts)
    try:
        got = llm.keyed(llm.complete(prompt, json_schema=PITCH_SCHEMA, temperature=0.9, models=WRITER), "pitches").get("pitches", [])
    except LLMError:
        return None
    whole = [{k: p[k].strip() for k in PITCH_KEYS} for p in got if _whole(p)]
    if not whole:
        return None
    if len(whole) == 1:
        return whole[0]
    listed = "\n\n".join(f"{i}: " + json.dumps(p, ensure_ascii=False) for i, p in enumerate(whole))
    try:
        best = llm.complete(PICK_PROMPT.format(pitches=listed), json_schema=PICK_SCHEMA, temperature=0.0, models=CHEAP).get("best")
    except (LLMError, AttributeError):
        best = 0
    return whole[best] if isinstance(best, int) and not isinstance(best, bool) and 0 <= best < len(whole) else whole[0]


def brief(p: dict | None) -> str:
    """The pitch in the words the writer reads."""
    if not p:
        return ""
    return ("\nThe pitch this film is made from. Open on its hook, show in the first minute why the easy answer is wrong, "
            "and say the view where it lands:\n" + "\n".join(f"- {k}: {p[k]}" for k in PITCH_KEYS) + "\n")


def critique(draft: dict, p: dict | None) -> dict | None:
    """{"score": the weakest part, "scores", "notes"}, or None when the editor is down or answers badly."""
    chapters = [{"chapter": i, "title": c["title"], "text": " ".join(s["text"] for s in c["sentences"])} for i, c in enumerate(draft["chapters"])]
    prompt = EDIT_PROMPT.format(pitch=json.dumps(p or {}, ensure_ascii=False), script=json.dumps(chapters, ensure_ascii=False, indent=1))
    try:
        got = llm.complete(prompt, json_schema=EDIT_SCHEMA, temperature=0.0, models=WRITER)
    except LLMError:
        return None
    scores = got.get("scores") if isinstance(got, dict) else None
    if not isinstance(scores, dict) or not all(isinstance(scores.get(k), (int, float)) and not isinstance(scores.get(k), bool) for k in RUBRIC):
        return None
    notes = [n.strip() for n in got.get("notes", []) if isinstance(n, str) and n.strip()][:6]
    return {"score": min(scores[k] for k in RUBRIC), "scores": {k: scores[k] for k in RUBRIC}, "notes": notes}


def weak(review: dict | None) -> bool:
    return review is not None and review["score"] < BAR
