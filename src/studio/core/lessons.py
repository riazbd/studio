"""What a channel's published films have taught, as the agency keeps it (agency.memory writes the channel's
agency/memory.json), turned into the few lines the next film's director and writer read. Each lesson is weighed by its
evidence: one from a film with few views is marked a hint. Empty when there are none."""
from studio.core import jsonio

CHANGES = {"subject": "the choice of subject", "packaging": "the title and thumbnail", "opening": "the opening",
           "story": "the story's middle and its pace", "positioning": "what the channel promises to bring again"}
MOST = 6  # the newest lessons read


def read(channel) -> list[dict]:
    got = jsonio.read(channel.data / "agency" / "memory.json", None)
    return (got.get("lessons") or []) if isinstance(got, dict) else []


def thumbnails(store) -> str:
    """The channel's past thumbnails (layout, words) beside the click rate each film drew, for the thumbnail's art
    director: a click rate belongs to the title and the subject as much as the picture, and it says so. Empty without one."""
    rows = {v.get("project"): v for v in (jsonio.read(store.channel.data / "agency" / "analytics.json", {}) or {}).get("videos") or []}
    lines = []
    for p in store.all():
        t = jsonio.read(store.workdir(p) / "thumb.json", None)
        v = rows.get(p.id) or {}
        if not isinstance(t, dict) or not isinstance(v.get("ctr"), (int, float)):
            continue
        lines.append(f"- \"{v.get('title') or p.title}\": a {t.get('family', '?')} thumbnail saying \"{t.get('words', '')}\" drew a {v['ctr']:.1%} "
                     f"click rate on {v.get('impressions', 0)} impressions")
    if not lines:
        return ""
    return ("The channel's earlier thumbnails and the click rate each film drew (a click rate belongs to the title and the subject "
            "as much as to the picture; few impressions prove little):\n" + "\n".join(lines) + "\n" + brief(store.channel, ("packaging",)))


def brief(channel, changes=None) -> str:
    """The newest lessons, only those pointing at changes when given (the writer reads the opening and the story)."""
    kept = [x for x in read(channel) if changes is None or x.get("change") in changes][:MOST]
    if not kept:
        return ""
    lines = [f"- \"{x['title']}\": {x['hypothesis']} ({x['evidence']}); this points at {CHANGES.get(x['change'], x['change'])}"
             + (" — thin evidence, a hint only" if x["confidence"] == "low" else "") for x in kept]
    return "What the channel's published films have taught so far (weigh each by its evidence):\n" + "\n".join(lines) + "\n"
