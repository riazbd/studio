"""The story gates a program can check, from the research of 9 November 2026 (report items R1-R5). Each problem is a
sentence the writer can act on. The first film failed nearly all of them: it opened on a definition, kept its main
character for the last chapter and ended on a recap."""
import re

from studio.core.timing import people

HOOK_WORDS = 85  # about 30 seconds at the measured median of ~171 words a minute
QUESTION_WORDS = 210  # about 75 seconds
CHARACTER_WORDS = 170  # about 60 seconds
FIRST_MAX = 20
TURNS = re.compile(r"\b(but|yet|however|instead|except)\b", re.I)
GREETINGS = re.compile(r"\b(welcome|hello|hi everyone|in this video|today we|today, we|let's dive|let us dive|subscribe|this channel)\b", re.I)
DEFINITION = re.compile(r"^\s*[\w' -]{2,60}\b(is|was|are|were|refers to|means)\s+(a|an|the)\b", re.I)
RECAP = re.compile(r"\b(in summary|to summarize|to sum up|in conclusion|ultimately|time will tell|only time will tell|all in all)\b", re.I)
AI_WORDS = ("delve", "tapestry", "testament", "pivotal", "underscore", "underscores", "crucial", "additionally")
AI_PATTERNS = (re.compile(r"\bnot only\b.*\bbut also\b", re.I), re.compile(r"\b(it's|it is) not just\b[^.]*,\s*(it's|it is)\b", re.I))
STOP = {"which", "their", "there", "these", "those", "about", "after", "before", "while", "would", "could", "should", "every",
        "other", "where", "first", "still", "never", "until", "since", "because", "being", "britain's"}


def _lines(draft: dict) -> list[str]:
    return [s["text"] for c in draft["chapters"] for s in c["sentences"]]


def _head(lines: list[str], words: int) -> str:
    out, n = [], 0
    for line in lines:
        if n >= words:
            break
        out.append(line)
        n += len(line.split())
    return " ".join(out)


def _proper(text: str) -> list[str]:
    """Capitalised words that are not the first word of a sentence."""
    found = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        found += [w.strip(".,;:!?'\"()") for w in sentence.split()[1:] if w[:1].isupper()]
    return [w for w in found if w]


def _people(draft: dict) -> list[str]:
    return people(draft)


def _surname(person: str) -> str:
    return person.split()[-1]


def hook(draft: dict) -> list[str]:
    lines = _lines(draft)
    if not lines:
        return ["the script is empty"]
    first, problems = lines[0], []
    if len(first.split()) > FIRST_MAX:
        problems.append(f'the first sentence has {len(first.split())} words: keep it to {FIRST_MAX} or fewer')
    if DEFINITION.search(first) or not (re.search(r"\d", first) or _proper(first)):
        problems.append(f'"{first}" opens the film: the first sentence must be a dated scene with a named person or place, '
                        "a number that breaks an assumption, or a paradox, never a definition")
    head = _head(lines, HOOK_WORDS)
    if len(re.findall(r"\d[\d,.]*", head)) < 2:
        problems.append("the first 30 seconds need at least 2 specific numbers from the facts")
    if not _proper(head):
        problems.append("the first 30 seconds need a named person, place or company")
    if not TURNS.search(head):
        problems.append('the first 30 seconds need a turn: a "but" or "yet" that breaks the expectation just set up')
    if "?" not in _head(lines, QUESTION_WORDS):
        problems.append("ask the film's central question within the first 75 seconds (about 210 words)")
    if GREETINGS.search(_head(lines, HOOK_WORDS)):
        problems.append("no greeting, channel name or 'in this video' in the opening: go straight into the story")
    return problems


def characters(draft: dict) -> list[str]:
    people = _people(draft)
    if not people:
        return ['name the 2 to 4 people at the centre of the story in beats "people"']
    problems = []
    head = _head(_lines(draft), CHARACTER_WORDS)
    main = people[0]
    if _surname(main) not in head:
        problems.append(f"{main} must be named in the first 60 seconds (about {CHARACTER_WORDS} words), not later")
    surnames = [_surname(p) for p in people]
    for c in draft["chapters"]:
        text = " ".join(s["text"] for s in c["sentences"])
        if not any(s in text for s in surnames):
            problems.append(f'chapter "{c["title"]}" names none of the story\'s people ({", ".join(people)}): keep a person in every chapter')
    return problems


def _content(text: str) -> set[str]:
    return {w.lower().strip(".,;:!?'\"()") for w in text.split() if len(w.strip(".,;:!?'\"()")) >= 5} - STOP


def ending(draft: dict) -> list[str]:
    if not draft["chapters"]:
        return []
    last = [s["text"] for s in draft["chapters"][-1]["sentences"]][-3:]
    problems = [f'"{t}" ends the film on a recap: end on the verdict, who won and who lost and why' for t in last if RECAP.search(t)]
    opening = " ".join(s["text"] for s in draft["chapters"][0]["sentences"][:3])
    if not (_content(opening) & _content(" ".join(last))):
        problems.append("the ending must call back to the opening: bring back a person, place or thing from the first sentences")
    return problems


def lint(draft: dict) -> list[str]:
    problems = []
    for t in _lines(draft):
        low = t.lower()
        for w in AI_WORDS:
            if re.search(rf"\b{w}\b", low):
                problems.append(f'"{t}": the word "{w}" sounds machine-written; say it plainly')
        for pat in AI_PATTERNS:
            if pat.search(t):
                problems.append(f'"{t}": this construction sounds machine-written; say it plainly')
    return problems


REPEAT_WINDOW = 5  # sentences: about 20 seconds of narration
COMMON = STOP | {"that", "this", "with", "from", "were", "have", "they", "what", "when", "them", "been", "into", "than", "then", "only", "just",
                 "more", "most", "over", "some", "very", "will", "your", "also", "each", "many", "much", "such", "even", "both", "here",
                 "said", "made", "make", "like", "back", "down", "away"}


def _phrases(text: str) -> dict[str, bool]:
    """Every three-word phrase of a sentence that says something (two words that are not names, numbers or little words),
    mapped to whether all three do. A name is never repetition: the story keeps saying "the Bank of England"."""
    toks = []
    for i, w in enumerate(text.split()):
        c = w.strip(".,;:!?'\"()")
        toks.append((c.lower(), i > 0 and c[:1].isupper()))
    out = {}
    for i in range(len(toks) - 2):
        g = toks[i:i + 3]
        if any(name for _, name in g):
            continue
        content = [w for w, _ in g if len(w) >= 4 and w not in COMMON and not any(ch.isdigit() for ch in w)]
        if len(content) >= 2:
            out[" ".join(w for w, _ in g)] = len(content) == 3
    return out


def repeats(draft: dict) -> list[dict]:
    """Sentences that say again a phrase just said, as {"sentence", "why"}: its third saying within REPEAT_WINDOW
    sentences, or its second in the very next sentence when every word of it carries meaning. The Black Wednesday
    script said "foreign currency reserves" three sentences running (10 Nov 2026). Not a story gate: the writer is
    told, and what is left is said again differently by a cheaper model."""
    seen, out = {}, []
    for i, text in enumerate(_lines(draft)):
        why = []
        for phrase, dense in _phrases(text).items():
            before = seen.setdefault(phrase, [])
            if sum(1 for j in before if j >= i - REPEAT_WINDOW + 1) >= 2 or (dense and before and before[-1] == i - 1):
                why.append(f'"{phrase}"')
            before.append(i)
        if why:
            out.append({"sentence": text, "why": f"repeats {', '.join(why)} said just before: say it differently, or call it something shorter"})
    return out


def all_problems(draft: dict) -> list[str]:
    return hook(draft) + characters(draft) + ending(draft) + lint(draft)
