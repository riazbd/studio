"""The check no model can talk its way past: every number and name in the narration must be in the source the sentence cites."""
import re

from studio.core.numbers import backed, numbers, value

SPELLED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
                     r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen)\b", re.I)
NAME = re.compile(r"\b[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)*")
COMMON = {"I", "It", "In", "The", "A", "An", "And", "But", "So", "Then", "That", "This", "These", "Those", "There", "They", "We", "You", "He", "She", "His", "Her", "Its",
          "Our", "Your", "Their", "What", "Why", "How", "When", "Where", "Who", "Which", "If", "On", "At", "By", "For", "From", "To", "Of", "As", "With", "Without", "After",
          "Before", "While", "Because", "Now", "Here", "Today", "Yet", "Still", "Even", "Only", "Most", "Some", "Many", "Few", "All", "No", "Not", "One", "Every", "Each"}


WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000, "first": 1, "second": 2, "third": 3}
WORD = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.I)


def _names(text: str) -> list[str]:
    out = []
    for m in NAME.finditer(text):
        words = m.group().split()
        if m.start() == 0:  # the capital at the start of a sentence says nothing, so that word alone is never counted as a name
            words = words[1:]
        while words and words[0] in COMMON:
            words = words[1:]
        if words:
            out.append(" ".join(words))
    return out


def check(script: dict, evidence: list[dict], subject: str = "") -> list[str]:
    """Everything wrong with a script, in words the writer can act on. An empty list means it may go on."""
    by_id = {e["id"]: e["quote"] for e in evidence}
    pack = " ".join(by_id.values()).casefold()
    problems = []
    for chapter in script["chapters"]:
        for line in chapter["sentences"]:
            text, sources = line["text"], line.get("sources", [])
            missing = [s for s in sources if s not in by_id]
            if missing:
                problems.append(f'"{text}" cites {", ".join(missing)}, which does not exist')
                continue
            source = " ".join(by_id[s] for s in sources)
            if "(" in text:
                problems.append(f'"{text}" has brackets, which cannot be said aloud: say it another way')
            for word in SPELLED.findall(text):
                if not re.search(rf"\b{word}\b", source, re.I):
                    problems.append(f'"{text}" spells out "{word}", which is not in its source: write quantities in digits and cite them')
            values = [value(n) for n in numbers(source)] + [float(WORDS[w.lower()]) for w in WORD.findall(source)]
            for n in numbers(text):
                if not sources:
                    problems.append(f'"{text}" states {n} with no source')
                elif not backed(n, text, values):
                    problems.append(f'"{text}" says {n}, which is not in {", ".join(sources)}')
            for name in _names(text):
                if name.casefold() in subject.casefold():
                    continue  # the film's own subject
                if sources and name.casefold() not in source.casefold():
                    problems.append(f'"{text}" names {name}, which is not in {", ".join(sources)}')
                elif not sources and name.casefold() not in pack:
                    problems.append(f'"{text}" names {name}, which is in no fact: cite one or leave it out')
    return problems
