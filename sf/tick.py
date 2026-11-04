"""Runs every 10 minutes: publishes when a slot is due, sends the daily summary, cleans old work files."""
import shutil
from datetime import datetime, timedelta, timezone

from sf import jsonio, runtime, telegram, youtube

SHORT_HOUR = 23            # daily, UTC
LONG_DAY, LONG_HOUR = 5, 15  # Saturday 15:00 UTC
SUMMARY_HOUR = 16
SHORT_GRACE = timedelta(hours=12)  # a slot missed by more than this waits for the next one
LONG_GRACE = timedelta(hours=24)
KEEP_DAYS = 7


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _last_slot(now: datetime, kind: str) -> datetime:
    if kind == "short":
        slot = now.replace(hour=SHORT_HOUR, minute=0, second=0, microsecond=0)
        return slot if slot <= now else slot - timedelta(days=1)
    slot = (now - timedelta(days=(now.weekday() - LONG_DAY) % 7)).replace(hour=LONG_HOUR, minute=0, second=0,
                                                                          microsecond=0)
    return slot if slot <= now else slot - timedelta(days=7)


def _published_at(v) -> datetime | None:
    at = v.steps.get("upload", {}).get("at")
    return datetime.fromisoformat(at) if at else None


def _pick(store, vids, kind):
    ready = [v for v in vids if v.kind == kind and v.status == "ready"]
    if kind == "short":
        def long_is_out(v):
            lid = v.steps.get("story", {}).get("teaser_of")
            if not lid:
                return True
            try:
                return store.get(lid).status == "published"
            except (OSError, TypeError):
                return True
        ok = [v for v in ready if long_is_out(v)]
        ready = ok or ready[1:] or ready  # a teaser goes out early only if nothing else is ready
    return ready[0] if ready else None


def _cleanup(store, now):
    for v in store.all():
        at = _published_at(v)
        if v.status != "published" or not at or now - at < timedelta(days=KEEP_DAYS):
            continue
        wd = store.workdir(v)
        for p in wd.iterdir():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.suffix != ".json":
                p.unlink(missing_ok=True)


def _summary(store, now):
    state_path = runtime.cfg().data_dir / "tick.json"
    st = jsonio.read(state_path, {})
    today = now.strftime("%Y-%m-%d")
    if now.hour < SUMMARY_HOUR or st.get("summary") == today:
        return False
    vids = store.all()
    led = runtime.ledger()
    count = lambda kind, status: sum(v.kind == kind and v.status == status for v in vids)  # noqa: E731
    day_ago = now - timedelta(days=1)
    recent = [v for v in vids if (_published_at(v) or day_ago) > day_ago]
    working = [f"{v.kind} {v.steps.get('story', {}).get('title', v.id)} ({v.note or 'working'})"
               for v in vids if v.status in ("new", "working")]
    telegram.send("\n".join([
        f"Daily summary {today}",
        f"Published in the last 24 h: {', '.join(v.steps.get('meta', {}).get('title', v.id) for v in recent) or 'none'}",
        f"Ready: {count('short', 'ready')} Shorts, {count('long', 'ready')} long"
        + ("" if runtime.cfg().audited else " (held until the YouTube API audit passes)"),
        f"In progress: {'; '.join(working) or 'none'}",
        f"Failed so far: {count('short', 'failed') + count('long', 'failed')}",
        f"Modal credit left this month (before the stop line): ${led.modal_left():.2f}",
        f"Cloudflare neurons left today: {led.cf_left()}",
    ]))
    st["summary"] = today
    jsonio.write(state_path, st)
    return True


def run(now: datetime | None = None, store=None) -> dict:
    from sf.state import VideoStore
    now = now or datetime.now(timezone.utc)
    store = store or VideoStore(runtime.cfg().data_dir / "videos")
    vids = store.all()
    published = []
    for kind, grace in (("long", LONG_GRACE), ("short", SHORT_GRACE)):
        if not runtime.cfg().audited:  # unaudited API uploads are locked private for good: keep them ready
            break
        slot = _last_slot(now, kind)
        if now - slot > grace:
            continue
        if any((_published_at(v) or slot - timedelta(seconds=1)) >= slot for v in vids if v.kind == kind):
            continue
        v = _pick(store, vids, kind)
        if v and youtube.publish(store, v):
            published.append(kind)
            vids = store.all()
    summary = _summary(store, now)
    _cleanup(store, now)
    return {"published": published, "summary": summary}
