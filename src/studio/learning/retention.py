"""What viewers did with each published film (15 Nov 2026; the owner: "use audience retention as a real feedback
mechanism ... never fabricate analytics"). Once a film has been public two days, YouTube Analytics gives its retention
curve once a day for four weeks. The steepest drops are tied to the words the narrator was saying then (the film's own
captions), and the lesson is kept beside the film (retention.json), where the next film's director reads it
(production.direction.past). A drop may be confusion or a skip, not boredom: the lesson says where, never why. A film
with too few views has no curve and teaches nothing."""
import re
from datetime import datetime, timedelta

from studio.core import jsonio
from studio.providers import youtube

AFTER = timedelta(days=2)  # YouTube's numbers settle
EVERY = timedelta(days=1)
FOR = timedelta(days=28)
DROPS = 3  # steepest drops named
OPENING = 30.0  # seconds: the first half minute decides most of a film's audience
TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def captions(srt: str) -> list[tuple[float, float, str]]:
    """(start, end, text) of each caption."""
    out = []
    for block in re.split(r"\n\s*\n", srt.strip()):
        lines = block.strip().splitlines()
        m = next((TIME.search(x) for x in lines if TIME.search(x)), None)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        a, b = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        text = " ".join(x for x in lines if not TIME.search(x) and not x.strip().isdigit()).strip()
        out.append((a, b, text))
    return out


def _said(at: float, caps: list[tuple[float, float, str]]) -> str:
    return next((t for a, b, t in caps if a <= at < b), "")


def _clock(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def lesson(measured: dict, seconds: float, caps: list[tuple[float, float, str]]) -> dict | None:
    """Where viewers left and what they were hearing then; None without a curve."""
    curve = sorted(measured.get("curve") or [])
    if len(curve) < 10 or not seconds:
        return None
    at = [(r * seconds, w) for r, w, *_ in curve]
    kept30 = next((w for t, w in at if t >= OPENING), at[-1][1])
    steps = sorted(((a[1] - b[1], a[0], b[0]) for a, b in zip(at, at[1:])), reverse=True)[:DROPS]
    drops = [{"at": round(t0, 1), "lost": round(d * 100, 1), "said": _said(t0, caps)[:160]} for d, t0, _ in steps if d > 0]
    text = (f"{round(kept30 * 100)}% of viewers were still watching at 0:30; on average they watched {round(measured.get('avg_percent') or 0)}% "
            f"of the film. They left fastest " + "; ".join(f"at {_clock(x['at'])} ({x['lost']}% left) while hearing: \"{x['said']}\"" for x in drops if x["said"]) + ".")
    return {"text": text, "kept_at_30s": round(kept30, 3), "drops": drops}


def refresh(store, now: datetime) -> int:
    """Each published film's curve, once a day from two days after it went public to four weeks after; a failure waits."""
    done = 0
    for p in store.all():
        if p.status != "published" or "publish" not in p.steps or not (p.steps.get("upload") or {}).get("video_id"):
            continue
        public = datetime.fromisoformat(p.steps["publish"]["at"])
        path = store.workdir(p) / "retention.json"
        kept = jsonio.read(path, {}) or {}
        if now - public < AFTER or now - public > FOR or (kept.get("at") and now - datetime.fromisoformat(kept["at"]) < EVERY):
            continue
        try:
            measured = youtube.retention(store.channel, p.steps["upload"]["video_id"], public.date().isoformat(), now.date().isoformat())
        except Exception as e:  # noqa: BLE001 - quota, network: the next day tries again
            print(f"{p.id}: retention not fetched: {e}"[:300])
            continue
        srt = store.workdir(p) / "captions.srt"
        caps = captions(srt.read_text(encoding="utf-8")) if srt.exists() else []
        seconds = float((p.steps.get("voice") or {}).get("seconds") or 0)
        jsonio.write(path, {**measured, "at": now.isoformat(timespec="seconds"), "lesson": lesson(measured, seconds, caps)})
        done += 1
    return done
