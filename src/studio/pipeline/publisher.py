"""Runs every 10 minutes: publishes channels that opted in to slots, sends the daily summary, clears old working files."""
import shutil
from datetime import datetime, timedelta, timezone

from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.core.production import ProductionStore
from studio.providers import notify, youtube

SUMMARY_HOUR = 16
GRACE = timedelta(hours=12)  # a slot missed by more than this waits for the next one
KEEP_DAYS = 14
HEAVY_DIRS = ("audio", "cache", "media", "out", "terrain")


def _published_at(p) -> datetime | None:
    at = p.steps.get("upload", {}).get("at")
    return datetime.fromisoformat(at) if at else None


def last_slot(now: datetime, slots) -> datetime | None:
    best = None
    for weekday, hour in slots:
        back = (now.weekday() - weekday) % 7
        slot = (now - timedelta(days=back)).replace(hour=hour, minute=0, second=0, microsecond=0)
        if slot > now:
            slot -= timedelta(days=7)
        if best is None or slot > best:
            best = slot
    return best


def publish_due(channel, now: datetime) -> str | None:
    """An unaudited project's uploads lock private for good, so slots never fire before the audit."""
    if channel.publish_mode != "slots" or not channel.audited or not channel.slots:
        return None
    slot = last_slot(now, channel.slots)
    if now - slot > GRACE:
        return None
    store = ProductionStore(channel)
    prods = store.all()
    if any((_published_at(p) or slot - timedelta(seconds=1)) >= slot for p in prods):
        return None
    ready = [p for p in prods if p.status == "ready"]
    if ready and youtube.publish(store, ready[0]):
        return ready[0].id
    return None


def cleanup(channel, now: datetime) -> None:
    store = ProductionStore(channel)
    for p in store.all():
        at = _published_at(p)
        if p.status != "published" or not at or now - at < timedelta(days=KEEP_DAYS):
            continue
        wd = store.workdir(p)
        for name in HEAVY_DIRS:
            shutil.rmtree(wd / name, ignore_errors=True)
        (wd / "final.mp4").unlink(missing_ok=True)


def summary(chans, now: datetime) -> bool:
    path = runtime.cfg().data_dir / "tick.json"
    st = jsonio.read(path, {})
    today = now.strftime("%Y-%m-%d")
    if now.hour < SUMMARY_HOUR or st.get("summary") == today:
        return False
    lines = [f"Daily summary {today}"]
    for ch in chans:
        prods = ProductionStore(ch).all()
        count = lambda s: sum(p.status == s for p in prods)  # noqa: E731
        lines.append(f"{ch.name}: {count('ready')} ready, {count('working')} in progress, {count('held')} held, {count('published')} published")
    led = runtime.ledger()
    lines.append(f"Modal credit left this month (before the stop line): ${led.modal_left():.2f}")
    notify.send("\n".join(lines))
    st["summary"] = today
    jsonio.write(path, st)
    return True


def run(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    chans = [c for c in channels.all_channels() if c.active]
    published = []
    for ch in chans:
        done = publish_due(ch, now)
        if done:
            published.append(f"{ch.slug}/{done}")
        cleanup(ch, now)
    return {"published": published, "summary": summary(chans, now)}
