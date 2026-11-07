"""What a viewer sees before pressing play. The description is built from checked material only: the script's own opening, its chapters, and the sources behind it."""
from studio.core import jsonio
from studio.core.errors import CheckFailed

MAX_TITLE = 100
MAX_DESCRIPTION = 4800  # YouTube allows 5000
MIN_CHAPTERS = 3  # YouTube ignores fewer
DISCLOSURE = "Narration is an AI voice. Every claim is checked against the sources below."


def _stamp(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def build(script: dict, chapters: list[dict], pack: list[dict], used: set[str], topic: dict) -> dict:
    sentences = [s["text"] for c in script["chapters"] for s in c["sentences"]]
    opening = " ".join(sentences[:2])
    parts = [opening]
    if len(chapters) >= MIN_CHAPTERS and chapters[0]["start"] == 0:
        parts.append("\n".join(f'{_stamp(c["start"])} {c["title"]}' for c in chapters))
    seen = dict.fromkeys((e["source"], e["url"]) for e in pack if e["id"] in used)
    if seen:
        parts.append("Sources:\n" + "\n".join(f"{name}: {url}" for name, url in seen))
    parts.append(DISCLOSURE)
    return {"title": script["title"][:MAX_TITLE], "description": "\n\n".join(parts)[:MAX_DESCRIPTION], "tags": [topic["name"]] if topic.get("name") else []}


def run(store, p) -> dict:
    wd = store.workdir(p)
    script = jsonio.read(wd / "script.json", None)
    pack = jsonio.read(wd / "evidence.json", None)
    plan = jsonio.read(wd / "shots.json", None)
    if not script or pack is None or not plan:
        raise CheckFailed("the script, evidence or shot plan is missing")
    used = {i for c in script["chapters"] for s in c["sentences"] for i in s.get("sources", [])}
    return build(script, plan.get("chapters", []), pack, used, p.topic)
