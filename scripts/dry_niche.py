"""A plan for a subject of another niche, in a scratch folder beside the line and never in it: a test channel built in
memory (never a folder in channels/, never a production), its evidence, its script, the director, the photographs, the
scenes and their assets. The narration is timed at a steady 140 words a minute instead of being read aloud, so this
tests the story and the pictures without spending the voice's allowance; it is never a film.
Usage: python scripts/dry_niche.py "<Wikipedia title>" "<niche>" "<audience>" <scratch folder>"""
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from studio.core import channel as channels
from studio.core import jsonio
from studio.production import assets, direction, scenes
from studio.writing import evidence, script

WPM = 140


class Scratch:
    def __init__(self, ch, folder: Path):
        self.channel, self.folder = ch, folder

    def workdir(self, p):
        return self.folder

    def all(self):
        return []

    def mark(self, p, step, **kw):
        p.steps[step] = kw

    def save(self, p):
        pass


def timed(draft: dict) -> dict:
    words, t = [], 0.0
    for c in draft["chapters"]:
        for s in c["sentences"]:
            for w in s["text"].split():
                words.append({"word": w, "start": round(t, 3), "end": round(t + 60 / WPM - 0.05, 3)})
                t += 60 / WPM
            t += 0.5
        t += 1.1
    return {"words": words, "seconds": round(t, 2)}


def main(title: str, niche: str, audience: str, out: str) -> None:
    base = channels.get("why-here")  # its voice and format only; the test channel's identity is the niche given here
    ch = replace(base, slug="test-niche", name="Test channel", niche=niche, audience=audience)
    dst = Path(out)
    (dst / "audio").mkdir(parents=True, exist_ok=True)
    topic = {"name": title, "wikipedia": title, "angle": ""}
    pack = jsonio.read(dst / "evidence.json", None) or evidence.gather(topic)
    jsonio.write(dst / "evidence.json", pack)
    draft = jsonio.read(dst / "script.json", None)
    if not draft:
        draft, *_ = script.write(topic, pack, None, (), ch)
        for c in draft["chapters"]:
            c["text"] = " ".join(s["text"] for s in c["sentences"])
        jsonio.write(dst / "script.json", draft)
    jsonio.write(dst / "audio" / "words.json", timed(draft))
    p = SimpleNamespace(id="dry-niche", topic=topic, title=draft.get("title", ""), steps={}, created="")
    store = Scratch(ch, dst)
    steer = direction.run(store, p)
    got = scenes.run(store, p)
    assets.run(store, p)
    plan = json.loads((dst / "shots.json").read_text(encoding="utf-8"))
    share = Counter()
    for s in plan["shots"]:
        share[s["kind"]] += s["end"] - s["start"]
    print(json.dumps({"title": draft.get("title"), "beats": draft.get("beats"), "story": steer.get("story"), "look": steer.get("look"),
                      "chapters": steer.get("chapters"), "scenes": got["shots"], "share": {k: round(v / plan["seconds"] * 100) for k, v in share.most_common()},
                      "footage": sum(1 for s in plan["shots"] if s["kind"] == "footage")}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
