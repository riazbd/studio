"""Plan one film afresh in a scratch folder, beside the line and never in it: the director, the photographs, the scenes
and their assets, from a copy of a real production's script, evidence and timed words. For trying the planner on real
material before a deploy. Usage: python scripts/dry_plan.py <channel> <production id> <scratch folder>"""
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from studio.core import channel as channels
from studio.core.state import ProductionStore
from studio.production import assets, scenes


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


def main(slug: str, pid: str, out: str) -> None:
    ch = channels.get(slug)
    real = ProductionStore(ch).get(pid)
    src, dst = ProductionStore(ch).workdir(real), Path(out)
    (dst / "audio").mkdir(parents=True, exist_ok=True)
    for name in ("script.json", "evidence.json", "audio/words.json"):
        shutil.copy(src / name, dst / name)
    p = SimpleNamespace(id=f"dry-{pid}", topic=real.topic, title=real.title, steps={}, created="")
    store = Scratch(ch, dst)
    got = scenes.run(store, p)
    assets.run(store, p)
    plan = json.loads((dst / "shots.json").read_text(encoding="utf-8"))
    seconds = plan["seconds"]
    share = Counter()
    for s in plan["shots"]:
        share[s["kind"]] += s["end"] - s["start"]
    print(json.dumps({"direction": json.loads((dst / "direction.json").read_text(encoding="utf-8")), "pictures": len(json.loads((dst / "pictures.json").read_text(encoding="utf-8"))),
                      "scenes": got["shots"], "count": got["kinds"], "share": {k: round(v / seconds * 100) for k, v in share.most_common()},
                      "frames": dict(Counter(s.get("frame") for s in plan["shots"] if s["kind"] == "picture"))}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
