"""The writer works only from the proof pack. Code checks every number and name, a model from another family looks for plain
falsehoods, and whatever fails goes back to the writer in plain words. The film never stops here and never comes out short:
the owner approves every film, so after the last try wrong sentences are rewritten, and a short film is lengthened."""
import json
import re

from studio.core import jsonio, lessons
from studio.core.errors import CheckFailed, LLMError
from studio.providers import llm
from studio.writing import gates, story, verify

MODELS = ("gemini-3.6-flash", "gemini-3.8-flash")  # same prompt, 9 Nov 2026: 3.6 wrote 2,050 words, 3.8 wrote 231
TRIES = 3
MIN_WORDS = 1150  # 8-10 minutes at the calm 125-160 words a minute (16 Nov 2026): the first films ran 13-15 and lost half their viewers in 90 s
STORY = ("structure", "people", "moment", "question", "myth", "reveals", "turn", "payoff", "view", "ordinary_people", "ledger")
BEATS = {"type": "object", "properties": {k: {"type": "string"} for k in STORY}, "required": list(STORY)}
SCHEMA = {"type": "object", "propertyOrdering": ["beats", "title", "chapters"], "properties": {"beats": BEATS, "title": {"type": "string"}, "chapters": {"type": "array", "items": {"type": "object", "properties": {
    "title": {"type": "string"}, "sentences": {"type": "array", "items": {"type": "object", "properties": {
        "text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["text", "sources"]}}},
    "required": ["title", "sentences"]}}}, "required": ["beats", "title", "chapters"]}
DOUBT = {"type": "object", "properties": {"unsupported": {"type": "array", "items": {"type": "object", "properties": {
    "sentence": {"type": "string"}, "why": {"type": "string"}}, "required": ["sentence", "why"]}}}, "required": ["unsupported"]}

PROMPT = """Write the narration of a YouTube documentary about: {name}.
The question this film answers: {angle}
It is for {channel}. {audience} Write in the language and register these viewers watch in.

You are a sharp friend with a point of view telling a story you can't wait to tell, not an encyclopedia. The facts below are your evidence, not your outline.
- Choose only the facts that serve the question, about 20 to 30 of them. Leave the rest out, however interesting.
- Open in the middle of a surprising true situation. Within 3 sentences, raise the question. Every chapter gives a new piece of the answer and opens a new reason to keep watching. The last chapter answers it.
- Most sentences explain: what a fact means, why it mattered, what it led to. Use plain cause and effect. State at most one fact in a sentence.
- Never invent a scene. No weather, no feelings, no sounds, no people doing things unless a fact says so. The drama comes from the facts themselves and from what they imply.
- Do not lean on "imagine" or "think about": use each at most once in the film.
- Spoken sentences that vary: mostly 8 to 20 words, a short one for weight. Everyday words. Join the facts into a chain
  with because, so, but, which meant: a story, never a list of facts read one after another. No technical classes,
  exact clock times, unit conversions or lists of names, unless one is the point.
- No filler: never "in this video", "let's dive in", or "buckle up".
- Say what you think: at 3 to 5 moments, one plain sentence of judgement on what happened, dry and a little sceptical,
  never preachy. A judgement brings no new fact, number or name.
- Explain what happened and why. Never advise the viewer what to buy, sell, invest in or do with their money, and never speak as a financial expert or adviser.
Before writing a sentence, settle the story in "beats" (9 November 2026: a film that skipped this read like an encyclopedia):
- structure: the shape this story needs, in one line: a mystery solved, an investigation, a chronology, cause and
  consequence, a conflict and its resolution, one person's story, a scientific explanation, a comparison that reveals,
  or a question answered ever more deeply. Choose for this story; not every film the same shape.
- people: the 2 to 4 people at the centre, from the facts. Name them in the first 90 seconds and keep them in the story; the
  person who did the most must never wait until the last chapter.
- moment: the single moment with the highest stakes. Without a pitch, the film opens there, on a person and a number;
  with a pitch, it opens on the pitch's hook.
- question: the one question the film answers, asked within the first 30 seconds.
- myth: the easy answer most people would give; the first minute shows why it is wrong or only half the story.
- reveals: 3 to 5 discoveries in the order the film gives them, each changing what the viewer thought; each chapter
  delivers one and ends on what the next will answer.
- turn: what the viewer will not expect, revealed late.
- payoff: the answer to the question in one sentence, from the facts. The title and the question never promise more
  than this payoff delivers: never promise a collapse, a secret, a death or a scandal the facts do not show.
- view: what the narrator thinks of it, in one plain sentence, from the facts.
- ordinary_people: what it meant for ordinary people (prices, mortgages, jobs, savings), if the facts say so. Explain it; never advise.
- ledger: who won and who lost, with figures from the facts.
Then write. After every general statement, the next sentence gives the number, event or person that proves it. The last
chapter answers the question, shows the turn and settles the ledger of who won and who lost. End on that, never on a summary
of what was already said.
Length: 1,250 to 1,500 words in 4 to 6 chapters. Never pad: every sentence must earn its place.

Rules that a program will check:
- Every sentence stating a fact lists the ids of the facts behind it in "sources". Use only the facts below; add nothing from memory.
- Every number and date must appear in a cited fact. Write quantities in digits (6 days, not six days); words like "first" and names like "Six-Day War" stay as they are in the fact. Add "about" only when rounding a big amount.
- Every name of a person, place or organisation must appear in a cited fact, spelled the same way. Do not add titles the fact doesn't use.
- Tell it in your own spoken words: never paste a fact's sentence as it stands. No brackets.
- A sentence with no source may only tell the story, explain, or ask a question, with no new facts or numbers in it.

Return JSON: {{"beats": {{"structure": "...", "people": "...", "moment": "...", "question": "...", "myth": "...", "reveals": "...", "turn": "...", "payoff": "...", "view": "...", "ordinary_people": "...", "ledger": "..."}}, "title": "...", "chapters": [{{"title": "...", "sentences": [{{"text": "...", "sources": ["E1"]}}]}}]}}

Facts:
{facts}
{fixes}"""

CHEAP = ("gemini-3.5-flash-lite", "gemini-3.6-flash")  # 500 a day: rewriting and lengthening must not eat the writer's 20
EXTEND_TRIES = 3
FIXED = {"type": "object", "properties": {"fixed": {"type": "array", "items": {"type": "object", "properties": {
    "sentence": {"type": "string"}, "text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["sentence", "text", "sources"]}}},
    "required": ["fixed"]}
ADDED = {"type": "object", "properties": {"added": {"type": "array", "items": {"type": "object", "properties": {
    "chapter": {"type": "integer"}, "after": {"type": "string"}, "sentences": {"type": "array", "items": {"type": "object", "properties": {
        "text": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["text", "sources"]}}},
    "required": ["chapter", "after", "sentences"]}}}, "required": ["added"]}
REPAIR = """These sentences from a documentary narration say more than their facts support. Rewrite each one so it says only
what its facts say, in the same spoken style, about the same length, so it still fits where it stands. Keep every number and
name exactly as the fact writes it. If nothing true can be said in its place, turn it into a plain question or explanation with no new facts.
Return JSON: {{"fixed": [{{"sentence": "the original sentence", "text": "the rewrite", "sources": ["E1"]}}]}}

Sentences, with why each was flagged and the ids of their facts:
{lines}

Facts:
{facts}"""
REPHRASE = """These sentences repeat words the narration said just before, which sounds clumsy aloud. Rewrite each so it says
the same thing without the repeated words: a shorter name, "it", "that money", or another way of putting it. Same spoken
style, about the same length. Keep every number and name exactly as it is, and add nothing.
Return JSON: {{"fixed": [{{"sentence": "the original sentence", "text": "the rewrite", "sources": ["E1"]}}]}}

Sentences, with what each repeats and the ids of their facts:
{lines}

Facts:
{facts}"""
BRIDGE = """A viewer decides at the end of each chapter whether to keep watching. Below are the chapter endings of a
documentary narration, each with how the next chapter begins. Choose at most {most} endings, the ones that most close the
matter (they sum up and give no reason to keep watching), and for each write one short spoken question that the next
chapter answers, to end that chapter. Under {words} words. No numbers, no names, no new facts, and nothing the question
takes as given that the narration has not said. Leave endings that already pull the viewer on. Ask as the narrator, never
to the viewer: no "find out", "see", "watch", "discover", "stay tuned".
Return JSON: {{"bridges": [{{"chapter": 0, "text": "..."}}]}}

{endings}"""
BRIDGE_WORDS = 14
CLAIMS = """Each line below ends a chapter of a documentary and must only ask a question or say that something is coming.
List every line that instead states something as having happened or as being so: an event, a cause, an effect, a
number, a judgement. "Yet the worst was still ahead." and "So why did nobody stop it?" state nothing; "Rates climbed
sharply." does.
Return JSON: {{"states": [the numbers of those lines]}}

{lines}"""
STATES = {"type": "object", "properties": {"states": {"type": "array", "items": {"type": "integer"}}}, "required": ["states"]}
TRAILER = re.compile(r"^\s*(find out|see|watch|discover|witness|learn|stay|join|let's|let us|keep watching|get ready|buckle)\b", re.I)
BRIDGED = {"type": "object", "properties": {"bridges": {"type": "array", "items": {"type": "object", "properties": {
    "chapter": {"type": "integer"}, "text": {"type": "string"}}, "required": ["chapter", "text"]}}}, "required": ["bridges"]}
EXTEND = """This documentary narration is about {words} words too short. Add sentences where the story needs more: explain what
a fact means, why it mattered, what it led to, or bring in another fact from the list. Short spoken sentences, about 15 words,
in the same voice. A sentence with a number or a name must cite the fact it comes from, with the number and name exactly as
the fact writes them. Nothing from memory.
Return JSON: {{"added": [{{"chapter": 0, "after": "the existing sentence they follow", "sentences": [{{"text": "...", "sources": ["E1"]}}]}}]}}

Narration, by chapter:
{script}

Facts:
{facts}"""

SECOND = """Fact-check this documentary narration against the facts given. Be practical, not fussy: a narrator may tell the
story in their own words, add colour, draw conclusions and explain.
List a sentence only if it is plainly false: it contradicts a fact, or it states a specific number, date or event that no fact
supports and that a viewer could catch as made up. Do not list wording, emphasis, small embellishments, interpretation,
opinion, rhetorical questions, or a fair rewording of a cited fact.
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


def _hard(draft: dict, pack: list[dict], topic: dict) -> list[str]:
    """What code proves wrong: a number or name not in the cited fact, or a film too short."""
    problems = verify.check(draft, pack, subject=topic["name"])
    if _words(draft) < MIN_WORDS:
        problems.append(f"the film is {_words(draft)} words and must be at least {MIN_WORDS}: add explanation, not facts")
    problems += opening(draft) + gates.all_problems(draft)
    return problems


GREETINGS = re.compile(r"\b(welcome|hello|hi everyone|in this video|today we|today, we|let's dive|let us dive|subscribe)\b", re.I)


def opening(draft: dict) -> list[str]:
    """The five breakout openings the research transcribed all start on a concrete date, number or named thing, with no
    greeting; most viewers who leave, leave in the first 30 seconds."""
    lines = _sentences(draft)
    if not lines:
        return []
    first, problems = lines[0]["text"], []
    if not re.search(r"\d", first) and not re.search(r"\s[A-Z][a-z]", first):
        problems.append(f'"{first}" opens the film: open on a concrete date, number, place or name from the facts')
    for s in lines[:3]:
        if GREETINGS.search(s["text"]):
            problems.append(f'"{s["text"]}": no greeting or channel talk in the opening, go straight into the story')
    return problems


def _doubts(draft: dict, pack: list[dict]) -> list[dict]:
    return [d for d in _second_opinion(draft, pack) if isinstance(d, dict) and isinstance(d.get("sentence"), str) and d["sentence"]]


def _review(draft: dict, pack: list[dict], topic: dict) -> tuple[list[str], list[dict]]:
    """(what code proves wrong, what the other model doubts). The other model reads only drafts code passes: its time is scarcer."""
    hard = _hard(draft, pack, topic)
    return hard, ([] if hard else _doubts(draft, pack))


def _sentences(draft: dict) -> list[dict]:
    return [s for c in draft["chapters"] for s in c["sentences"]]


def _cut(draft: dict, texts: set[str]) -> int:
    gone = 0
    for chapter in draft["chapters"]:
        keep = [s for s in chapter["sentences"] if s["text"] not in texts]
        gone += len(chapter["sentences"]) - len(keep)
        chapter["sentences"] = keep
    return gone


def _wrong(draft: dict, pack: list[dict], topic: dict) -> list[dict]:
    """Sentences code proves wrong, each with why, in the shape the repair takes."""
    found = verify.check(draft, pack, subject=topic["name"])
    return [{"sentence": s["text"], "why": "; ".join(w for w in found if f'"{s["text"]}"' in w)} for s in _sentences(draft) if any(f'"{s["text"]}"' in w for w in found)]


def _repair(draft: dict, doubts: list[dict], pack: list[dict], prompt: str = REPAIR) -> None:
    """One cheap call rewrites only the listed sentences so they say no more than their facts (or, with REPHRASE, so
    they stop repeating what was just said)."""
    by_text = {s["text"]: s for s in _sentences(draft)}
    asked = [{"sentence": d["sentence"], "why": d.get("why", ""), "sources": by_text[d["sentence"]].get("sources", [])} for d in doubts if d["sentence"] in by_text]
    if not asked:
        return
    used = {i for a in asked for i in a["sources"]}
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack if e["id"] in used) or "(none)"
    res = llm.complete(prompt.format(lines=json.dumps(asked, ensure_ascii=False), facts=facts), json_schema=FIXED, temperature=0.2, models=CHEAP)
    for f in llm.keyed(res, "fixed").get("fixed", []):
        s = by_text.get(f.get("sentence")) if isinstance(f, dict) else None
        if s and isinstance(f.get("text"), str) and f["text"].strip():
            s["text"], s["sources"] = f["text"].strip(), [x for x in f.get("sources", []) if isinstance(x, str)]


def _rephrase(draft: dict, pack: list[dict], topic: dict) -> int:
    """Sentences that repeat what was just said are said again differently by the cheap model; a rewrite code then
    proves wrong goes back to the sentence it replaced. How many were rephrased."""
    asked = gates.repeats(draft)
    if not asked:
        return 0
    before = {id(s): (s["text"], list(s.get("sources", []))) for s in _sentences(draft)}
    _repair(draft, asked, pack, REPHRASE)
    wrong = {w["sentence"] for w in _wrong(draft, pack, topic)}
    for s in _sentences(draft):
        if s["text"] in wrong and before[id(s)][0] != s["text"]:
            s["text"], s["sources"] = before[id(s)]
    return sum(1 for s in _sentences(draft) if before[id(s)][0] != s["text"])


def _bridges(draft: dict, pack: list[dict], topic: dict) -> int:
    """A chapter that closes the matter gets one last line that gives a reason to keep watching: Japan's and Argentina's
    chapters ended on summaries (10 Nov 2026). The line brings in no number, name or fact, and the film's last chapter
    keeps its ending. A strict judge reads every line: one that states what happened is a new fact no code can check
    (Japan's "Inter-bank lending rates climbed sharply…"), and is dropped. How many chapters got one."""
    chs = draft["chapters"]
    endings = [{"chapter": i, "ends": [s["text"] for s in c["sentences"][-2:]], "next begins": [s["text"] for s in chs[i + 1]["sentences"][:2]]}
               for i, c in enumerate(chs[:-1]) if c["sentences"]]
    if not endings:
        return 0
    most = max(1, len(endings) // 2)  # a question at every chapter's end would be one template
    res = llm.complete(BRIDGE.format(most=most, words=BRIDGE_WORDS, endings=json.dumps(endings, ensure_ascii=False, indent=1)), json_schema=BRIDGED, temperature=0.5, models=CHEAP)
    done, found = set(), []
    for b in llm.keyed(res, "bridges").get("bridges", []):
        i = b.get("chapter") if isinstance(b, dict) else None
        text = str(b.get("text") or "").strip() if isinstance(b, dict) else ""
        if (not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(chs) - 1 or i in done or len(done) >= most
                or not text.endswith("?") or len(text.split()) > BRIDGE_WORDS):
            continue
        line = {"text": text, "sources": []}
        if re.search(r"\d", text) or TRAILER.search(text) or gates._proper(text) or verify.check({"chapters": [{"sentences": [line]}]}, pack, subject=topic["name"]):
            continue
        found.append((i, line))
        done.add(i)
    if not found:
        return 0
    lines = "\n".join(f"{n}: {line['text']}" for n, (_, line) in enumerate(found))
    res = llm.complete(CLAIMS.format(lines=lines), json_schema=STATES, temperature=0.0, models=CHEAP)
    states = llm.keyed(res, "states").get("states")
    if not isinstance(states, list):
        return 0  # no judge, no bridge: a line that may state a fact never goes in unread
    claims = {str(x).strip() for x in states}
    kept = [(i, line) for n, (i, line) in enumerate(found) if str(n) not in claims]
    for i, line in kept:
        chs[i]["sentences"].append(line)
    return len(kept)


def _polish(step, *args) -> int:
    """A polish that cannot reach its model is left out: the script is already right, and redoing the step would spend
    the writer's scarce drafts again."""
    try:
        return step(*args)
    except LLMError:
        return 0


def _extend(draft: dict, pack: list[dict], topic: dict) -> None:
    """A film cut short gets new explaining sentences, checked by code like the rest; ones that fail are dropped."""
    short = MIN_WORDS - _words(draft)
    chapters = [{"chapter": i, "title": c["title"], "sentences": [s["text"] for s in c["sentences"]]} for i, c in enumerate(draft["chapters"])]
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    res = llm.complete(EXTEND.format(words=short + 60, script=json.dumps(chapters, ensure_ascii=False), facts=facts), json_schema=ADDED, temperature=0.6, models=CHEAP)
    for add in llm.keyed(res, "added").get("added", []):
        if not isinstance(add, dict) or not isinstance(add.get("chapter"), int) or not 0 <= add["chapter"] < len(draft["chapters"]):
            continue
        new = [{"text": s["text"].strip(), "sources": [x for x in s.get("sources", []) if isinstance(x, str)]}
               for s in add.get("sentences", []) if isinstance(s, dict) and isinstance(s.get("text"), str) and s["text"].strip()]
        new = [s for s in new if not verify.check({"chapters": [{"sentences": [s]}]}, pack, subject=topic["name"])]
        lines = draft["chapters"][add["chapter"]]["sentences"]
        at = next((i + 1 for i, s in enumerate(lines) if s["text"] == add.get("after")), len(lines))
        lines[at:at] = new


def _finish(draft: dict, doubts: list[dict] | None, pack: list[dict], topic: dict) -> tuple[dict, int, list[dict]]:
    """After the last try the film goes on, at full length. Wrong sentences are rewritten to their facts, and cut only if
    that fails twice. Doubted ones are rewritten once; any still doubted stay and are shown to the owner, who approves every
    film. A film left short gets new explaining sentences.
    (the script, sentences cut, doubts left for the owner). doubts is None when the other model has not read the last draft."""
    cut = 0
    for _ in range(2):
        wrong = _wrong(draft, pack, topic)
        if not wrong:
            break
        _repair(draft, wrong, pack)
    cut += _cut(draft, {w["sentence"] for w in _wrong(draft, pack, topic)})
    if doubts is None:
        doubts = _doubts(draft, pack)
    kept = []
    if doubts:
        _repair(draft, doubts, pack)
        cut += _cut(draft, {w["sentence"] for w in _wrong(draft, pack, topic)})  # a rewrite may not bring a wrong number in
        texts = {s["text"] for s in _sentences(draft)}
        kept = [{"sentence": d["sentence"], "why": d.get("why", "")} for d in _doubts(draft, pack) if d["sentence"] in texts]
    for _ in range(EXTEND_TRIES):
        if _words(draft) >= MIN_WORDS:
            break
        _extend(draft, pack, topic)
    return draft, cut, kept


STOCK_N = 4  # words in a phrase
STOCK_FILMS = 2  # a phrase in this many earlier films is a habit
RECENT_FILMS = 12
MAX_STOCK = 25


def stock_phrases(scripts: list[dict]) -> list[str]:
    """Phrases the channel's earlier films keep reusing. One template with small differences is what YouTube's
    inauthentic-content rule describes, and in narration a template shows as the same turns of phrase, film after film."""
    counts = {}
    for sc in scripts:
        words = re.sub(r"[^a-z0-9' ]", " ", " ".join(s["text"] for c in sc.get("chapters", []) for s in c.get("sentences", [])).lower()).split()
        for g in {" ".join(words[i:i + STOCK_N]) for i in range(len(words) - STOCK_N + 1)}:
            counts[g] = counts.get(g, 0) + 1
    common = [g for g, n in sorted(counts.items(), key=lambda kv: -kv[1]) if n >= STOCK_FILMS and not any(w.isdigit() for w in g.split())]
    return common[:MAX_STOCK]


def write(topic: dict, pack: list[dict], log=None, avoid: list[str] = (), channel=None, pitched: dict | None = None,
          notes: str = "") -> tuple[dict, int, int, list[dict]]:
    """(the script, how many drafts it took, how many sentences were cut, doubts left for the owner).
    log(attempt, draft, problems) hears every draft. pitched: the pitch the film is made from; notes: an editor's."""
    facts = "\n".join(f'{e["id"]}: {e["quote"]}' for e in pack)
    angle = (pitched or {}).get("question") or topic.get("angle") or f"why {topic['name']} matters more than anyone thinks"
    fixes, draft, hard, doubts = "", None, [], []
    who = f"{channel.name}, a channel of {channel.niche or channel.format}" if channel else "an explainer channel"
    viewers = f"Its viewers: {channel.audience}." if channel is not None and getattr(channel, "audience", "") else ""
    habit = ("\nEarlier films on this channel already used these phrases; say it differently this time: " + "; ".join(f'"{x}"' for x in avoid) + "\n") if avoid else ""
    habit += ("\n" + lessons.brief(channel, ("opening", "story", "positioning"))) if channel is not None else ""  # the agency's lessons
    habit += story.brief(pitched) + notes
    made = 0
    for attempt in range(1, TRIES + 1):
        try:
            new = llm.complete(PROMPT.format(name=topic["name"], angle=angle, facts=facts, fixes=habit + fixes, channel=who, audience=viewers),
                               json_schema=SCHEMA, temperature=0.8, models=MODELS, fallback=False)
        except LLMError:
            # the writer down after a draft: that draft is repaired and finished rather than begun again (the Argentina
            # pilot of 11 Nov 2026 lost its draft to a timeout, then to a 503); with no draft, or one whose story fails, wait
            if draft is None or gates.all_problems(draft):
                raise
            break
        draft, made = new, attempt
        hard, doubts = _review(draft, pack, topic)
        problems = hard or [f'"{d["sentence"]}": {d.get("why", "")}' for d in doubts]
        if log:
            log(attempt, draft, problems)
        if not problems:
            return draft, attempt, 0, []  # repeated words are rephrased by run(), after every path: never a draft of their own
        problems += [f'"{r["sentence"]}": {r["why"]}' for r in gates.repeats(draft)]
        fixes = ("\nYour last draft is below. Keep every sentence that is not listed as wrong, word for word, and change only these:\n"
                 + "\n".join(f"- {x}" for x in problems) + "\n\nLast draft:\n" + json.dumps(draft, ensure_ascii=False))
    unmet = gates.all_problems(draft)
    if unmet:  # the drafts were asked to fix it; the best one goes on (the owner, 11 Nov 2026: films, not stops)
        print("the story gates still name: " + "; ".join(unmet)[:500], flush=True)
    draft, cut, left = _finish(draft, None if hard else doubts, pack, topic)
    return draft, made, cut, left


def run(store, p) -> dict:
    """A model that is down or out of quota means try later (the engine waits and retries); nothing here holds the film."""
    folder = store.workdir(p)
    pack = jsonio.read(folder / "evidence.json", None)
    if not pack:
        raise CheckFailed("the proof pack is missing")
    seen = []

    def log(attempt, draft, problems):  # the only way to tell a careless writer from a fussy checker
        seen.append({"attempt": attempt, "draft": draft, "problems": problems})
        jsonio.write(folder / "script_attempts.json", seen)
    earlier = [jsonio.read(store.workdir(q) / "script.json", {}) for q in store.all() if q.id != p.id][-RECENT_FILMS:]
    avoid = stock_phrases(earlier)
    pitched = jsonio.read(folder / "pitch.json", None) or story.pitch(p.topic, pack, store.channel)
    if pitched:
        jsonio.write(folder / "pitch.json", pitched)
    draft, attempts, cut, doubted = write(p.topic, pack, log, avoid, store.channel, pitched)
    draft, more, review = _edited(draft, pack, log, avoid, store.channel, pitched, p.topic)
    attempts += more
    jsonio.write(folder / "review.json", review)
    rephrased = _polish(_rephrase, draft, pack, p.topic)
    bridged = _polish(_bridges, draft, pack, p.topic)
    for c in draft["chapters"]:
        c["text"] = " ".join(s["text"] for s in c["sentences"])
    jsonio.write(folder / "script.json", draft)
    return {"attempts": attempts, "cut": cut, "doubted": doubted, "rephrased": rephrased, "bridged": bridged, "words": _words(draft), "title": draft["title"],
            "avoided": len(avoid), "pitch": (pitched or {}).get("title", ""), "score": (review or {}).get("score")}


EDITED = ("\nAn editor scored your last version {score}/10 at its weakest. Write it again, better, following these notes. Every rule "
          "above still holds, and the notes bring no new facts:\n{notes}\n\nLast version:\n{draft}\n")


def _edited(draft: dict, pack: list[dict], log, avoid, channel, pitched, topic) -> tuple[dict, int, dict | None]:
    """(the script, drafts the rewrite took, the editor's review of the script kept). A weak script is written once more
    with the editor's notes and kept only if the editor scores it higher; a writer or editor that is down keeps the first."""
    review = story.critique(draft, pitched)
    if not story.weak(review):
        return draft, 0, review
    notes = EDITED.format(score=review["score"], notes="\n".join(f"- {n}" for n in review["notes"]), draft=json.dumps(draft, ensure_ascii=False))
    try:
        again, made, _, _ = write(topic, pack, log, avoid, channel, pitched, notes)
    except LLMError:
        return draft, 0, review
    second = story.critique(again, pitched)
    return (again, made, second) if second and second["score"] > review["score"] else (draft, made, review)
