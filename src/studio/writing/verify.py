"""The check no model can talk its way past: every number and name in the narration must be in the source the sentence cites."""
import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
SPELLED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
                     r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen)\b", re.I)
HEDGE = re.compile(r"\b(about|around|roughly|nearly|almost|more than|over|under|less than|at least|close to)\b", re.I)
NAME = re.compile(r"\b[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)*")
ROUND_BY = .05
ROUND_FROM = 100  # years, days and small counts are never "about" anything; rounding is for big amounts
COMMON = {"I", "It", "In", "The", "A", "An", "And", "But", "So", "Then", "That", "This", "These", "Those", "There", "They", "We", "You", "He", "She", "His", "Her", "Its",
          "Our", "Your", "Their", "What", "Why", "How", "When", "Where", "Who", "Which", "If", "On", "At", "By", "For", "From", "To", "Of", "As", "With", "Without", "After",
          "Before", "While", "Because", "Now", "Here", "Today", "Yet", "Still", "Even", "Only", "Most", "Some", "Many", "Few", "All", "No", "Not", "One", "Every", "Each"}


def _value(token: str) -> float:
    return float(token.replace(",", ""))


def _numbers(text: str) -> list[str]:
    return [m.rstrip(",") for m in NUMBER.findall(text)]


def _names(text: str) -> list[str]:
    out = []
    for m in NAME.finditer(text):
        words = m.group().split()
        while words and words[0] in COMMON:  # the capital at the start of a sentence is not a name
            words = words[1:]
        if words:
            out.append(" ".join(words))
    return out


def _backed(number: str, sentence: str, values: list[float]) -> bool:
    n = _value(number)
    if n in values:
        return True
    return bool(HEDGE.search(sentence)) and n >= ROUND_FROM and any(v and abs(n - v) / v <= ROUND_BY for v in values)


def check(script: dict, evidence: list[dict]) -> list[str]:
    """Everything wrong with a script, in words the writer can act on. An empty list means it may go on."""
    by_id = {e["id"]: e["quote"] for e in evidence}
    problems = []
    for chapter in script["chapters"]:
        for line in chapter["sentences"]:
            text, sources = line["text"], line.get("sources", [])
            missing = [s for s in sources if s not in by_id]
            if missing:
                problems.append(f'"{text}" cites {", ".join(missing)}, which does not exist')
                continue
            source = " ".join(by_id[s] for s in sources)
            for word in SPELLED.findall(text):
                problems.append(f'"{text}" spells out "{word}": write every quantity in digits')
            values = [_value(n) for n in _numbers(source)]
            for n in _numbers(text):
                if not sources:
                    problems.append(f'"{text}" states {n} with no source')
                elif not _backed(n, text, values):
                    problems.append(f'"{text}" says {n}, which is not in {", ".join(sources)}')
            for name in _names(text):
                if sources and name.casefold() not in source.casefold():
                    problems.append(f'"{text}" names {name}, which is not in {", ".join(sources)}')
                elif not sources:
                    problems.append(f'"{text}" names {name} with no source')
    return problems
