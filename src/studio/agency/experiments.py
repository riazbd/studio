"""Title and thumbnail experiments (16 Nov 2026; the owner: "record hypotheses, test conditions, results, and confidence.
Distinguish correlation from causation. Do not declare a winner from insufficient data"). YouTube's Test & Compare runs
the arms at the same time and is the fair test, but the API cannot start or read it: the packaging step already keeps
three titles and three thumbnails for it, and the owner runs it in YouTube Studio. A change of title on a live video is
the other way, and it is sequential, so time (the video's age, YouTube's distribution that week) is mixed into the
result, and the verdict says so. Every experiment waits for the owner's approval; nothing here changes a live video.
A result on enough impressions becomes a lesson the title writer and director read (agency.memory)."""
import hashlib
import math
from datetime import datetime

from studio.agency import memory
from studio.core import jsonio

ENOUGH = 1000  # impressions each arm needs before its click rate means anything
SIGNIFICANT = 0.05


def _path(channel):
    return channel.data / "agency" / "experiments.json"


def read(channel) -> list[dict]:
    got = jsonio.read(_path(channel), None)
    return got if isinstance(got, list) else []


def compare(a: dict, b: dict, sequential: bool = False) -> dict:
    """Two arms' impressions and clicks: a two-proportion z-test, and no winner below ENOUGH impressions an arm."""
    caveat = ("sequential: the arms ran at different times, so the video's age and that week's distribution are mixed into "
              "the difference; it shows correlation, not cause") if sequential else "the arms ran at the same time (Test & Compare)"
    if min(a["impressions"], b["impressions"]) < ENOUGH:
        return {"verdict": "too little data", "winner": None, "p": None, "caveat": caveat}
    pa, pb = a["clicks"] / a["impressions"], b["clicks"] / b["impressions"]
    pool = (a["clicks"] + b["clicks"]) / (a["impressions"] + b["impressions"])
    se = math.sqrt(pool * (1 - pool) * (1 / a["impressions"] + 1 / b["impressions"])) or 1e-9
    z = (pb - pa) / se
    p = math.erfc(abs(z) / math.sqrt(2))
    winner = ("b" if pb > pa else "a") if p < SIGNIFICANT else None
    return {"verdict": "a difference" if winner else "no clear difference", "winner": winner, "p": round(p, 4),
            "ctr": [round(pa, 4), round(pb, 4)], "caveat": caveat}


def propose(channel, video: str, kind: str, hypothesis: str, variants: list[str], now: datetime) -> dict:
    """An experiment written down for the owner to approve and run (Test & Compare in YouTube Studio)."""
    kept = read(channel)
    eid = hashlib.sha256(f"{video}|{kind}|{'|'.join(variants)}".encode()).hexdigest()[:10]
    old = next((e for e in kept if e["id"] == eid), None)
    if old:
        return old
    e = {"id": eid, "video": video, "kind": kind, "hypothesis": hypothesis, "variants": variants, "status": "awaiting the owner's approval",
         "how": "YouTube Studio > the video > Test & Compare" if kind in ("title", "thumbnail") else "", "proposed": now.isoformat(timespec="seconds")}
    jsonio.write(_path(channel), kept + [e])
    return e


def record(channel, eid: str, a: dict, b: dict, now: datetime, sequential: bool) -> dict:
    """The arms' numbers, read by the owner or YouTube; a clear result is kept as a lesson."""
    kept = read(channel)
    e = next(x for x in kept if x["id"] == eid)
    e.update({"result": compare(a, b, sequential), "arms": [a, b], "measured": now.isoformat(timespec="seconds"), "status": "measured"})
    jsonio.write(_path(channel), kept)
    r = e["result"]
    if r["winner"]:
        won = e["variants"][0 if r["winner"] == "a" else 1]
        memory.learn(channel, f"experiment-{eid}", f"experiment on {e['video']}", [{
            "code": f"experiment_{e['kind']}", "confidence": "medium" if sequential else "high", "change": "packaging",
            "evidence": f"\"{won}\" won, click rate {r['ctr'][0]:.1%} against {r['ctr'][1]:.1%} (p={r['p']}); {r['caveat']}",
            "hypothesis": e["hypothesis"]}], now)
    return e


def suggest(channel, analytics: dict, store, now: datetime) -> list[dict]:
    """For each film whose click rate looks weak, the alternates its packaging step kept, proposed for Test & Compare."""
    made = []
    rows = {v.get("project"): v for v in analytics.get("videos") or []}
    for p in store.all():
        v = rows.get(p.id) or {}
        if p.status != "published" or not isinstance(v.get("ctr"), (int, float)) or v["ctr"] >= 0.04:
            continue
        pkg = jsonio.read(store.workdir(p) / "package.json", {}) or {}
        titles = [t for t in pkg.get("titles") or [] if isinstance(t, str)]
        if len(titles) >= 2:
            made.append(propose(channel, v["id"], "title", f"a different promise lifts \"{p.title}\"'s {v['ctr']:.1%} click rate", titles[:3], now))
    return made
