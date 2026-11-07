"""Numbers in text, shared by everything that checks a claim against its source."""
import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
HEDGE = re.compile(r"\b(about|around|roughly|nearly|almost|more than|over|under|less than|at least|close to)\b", re.I)
ROUND_BY = .05
ROUND_FROM = 100  # years, days and small counts are never "about" anything; rounding is for big amounts


def value(token: str) -> float:
    return float(token.replace(",", ""))


def numbers(text: str) -> list[str]:
    return [m.rstrip(",") for m in NUMBER.findall(text)]


def backed(number: str, sentence: str, values: list[float]) -> bool:
    """An exact match always counts; a near one only when the sentence says it is rounding a big amount."""
    n = value(number)
    if n in values:
        return True
    return bool(HEDGE.search(sentence)) and n >= ROUND_FROM and any(v and abs(n - v) / v <= ROUND_BY for v in values)
