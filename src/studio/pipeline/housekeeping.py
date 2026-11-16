"""Runs every 10 minutes: sends the daily summary, clears the bulky files of old videos and old public data.

A video's script, evidence and state are never cleared: they are the proof of how it was made if an appeal ever needs it."""
import hashlib
import shutil
from datetime import datetime, timedelta, timezone

from studio.agency import cycle as agency_cycle
from studio.core import channel as channels
from studio.core import jsonio, runtime, slots
from studio.core.state import ProductionStore
from studio.discovery import clone_test, topics
from studio.learning import retention
from studio.pipeline import planner
from studio.providers import notify, youtube

SUMMARY_HOUR = 16
KEEP_DAYS = 14
BULKY_DIRS = ("audio", "cache", "media", "out")
STATS_EVERY = timedelta(hours=6)
STUCK_AFTER = 4  # tries of one step: past this a fault is not passing, and the daily summary names it
PUBLISH_HOUR = 15  # UTC: 10 am in New York, 3 pm in London, 8:30 pm in India, so the first hours have an audience awake
PUBLISH_GAP = timedelta(hours=20)  # one film a day: a steady day-by-day rhythm, never two fighting for the same first hours


def _published_at(p) -> datetime | None:
    at = p.steps.get("publish", {}).get("at")
    return datetime.fromisoformat(at) if at else None


def cleanup(channel, now: datetime) -> None:
    from studio.publishing import keep
    store = ProductionStore(channel)
    for p in store.all():
        if "keep" in p.steps:  # in the owner's Drive and on YouTube: nothing it was made from stays here
            keep.clear(store.workdir(p))
        at = _published_at(p)
        if p.status != "published" or not at or now - at < timedelta(days=KEEP_DAYS):
            continue
        wd = store.workdir(p)
        for name in BULKY_DIRS:
            shutil.rmtree(wd / name, ignore_errors=True)
        (wd / "final.mp4").unlink(missing_ok=True)


def publish(ch, now: datetime) -> str:
    """A channel set to publish by itself (the owner, 14 Nov 2026: "I want to do nothing") puts its oldest ready film
    out at the daily slot, with its thumbnail, captions and playlist; a refusal or a spent quota waits for the next tick."""
    if not ch.auto_publish:
        return "owner"
    if not slots.allowed(now, ch.publish_days):
        return "not a publishing day"
    from studio.publishing import approval
    store = ProductionStore(ch)
    films = store.all()
    last = max((at for at in map(_published_at, films) if at), default=None)
    if now.hour < PUBLISH_HOUR or (last and now - last < PUBLISH_GAP):
        return "not yet"
    ready = sorted((p for p in films if p.status == "ready" and "upload" in p.steps), key=lambda p: p.steps["upload"].get("at", ""))
    if not ready:
        return "nothing ready"
    try:
        approval.approve(store, ready[0])
    except Exception as e:  # noqa: BLE001 - quota or network: the next tick tries again; the daily summary says so
        jsonio.write(ch.data / "publish.json", {"error": str(e)[:300], "at": now.isoformat(timespec="seconds")})
        return f"waiting: {e}"[:300]
    (ch.data / "publish.json").unlink(missing_ok=True)
    return f"published {ready[0].id}"


SHORT_HOUR = 19  # UTC: a film's later Shorts go public one a day, four hours after the films' slot


def shorts(ch, now: datetime) -> str:
    """A published film's later Shorts (production.short) go public one a day, the oldest film's first, so the channel has
    something new most days between its films."""
    if not ch.auto_publish:
        return "owner"
    store = ProductionStore(ch)
    films = sorted((p for p in store.all() if p.status == "published"), key=lambda p: (p.steps.get("publish") or {}).get("at", ""))
    out = [v.get("public_at") for p in films for v in ((p.steps.get("short") or {}).get("videos") or [])[1:]]
    last = max((datetime.fromisoformat(x) for x in out if x), default=None)
    if now.hour < SHORT_HOUR or (last and now - last < PUBLISH_GAP):
        return "not yet"
    for p in films:
        step = p.steps.get("short") or {}
        for v in (step.get("videos") or [])[1:]:
            if v.get("public_at") or not v.get("video_id"):
                continue
            try:
                youtube.make_public(ch, v["video_id"])
            except Exception as e:  # noqa: BLE001 - quota or network: the next tick tries again
                return f"waiting: {e}"[:300]
            v["public_at"] = now.isoformat(timespec="seconds")
            store.mark(p, "short", **step)
            return f"public {v['video_id']}"
    return "none waiting"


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
        lines.append(f"{ch.name}: {count('ready')} waiting for approval, {count('working')} in progress, {count('held')} held, {count('published')} published")
        # what needs a hand, so a month without looking loses nothing silently (the owner, 14 Nov 2026)
        lines += [f"  stuck: {p.id}, tried {p.fails} times: {p.note[:200]}" for p in prods if p.fails >= STUCK_AFTER and p.status in ("draft", "working")]
        failed = jsonio.read(ch.data / "publish.json", {})
        if failed.get("error"):
            lines.append(f"  could not publish since {failed['at'][:16]}: {failed['error'][:200]}")
    lines.append(f"Modal credit left this month (before the stop line): ${runtime.ledger().modal_left():.2f}")
    notify.send("\n".join(lines))
    st["summary"] = today
    jsonio.write(path, st)
    return True


def _tell(ch, plan: str, now: datetime) -> None:
    """The owner hears when a film starts, and once a month if no niche passed."""
    if plan.startswith("started"):
        notify.send(f"{ch.name}: {plan}")
    elif plan.startswith("no niche"):
        path = runtime.cfg().data_dir / "summary.json"
        st = jsonio.read(path, {})
        if st.get("no_niche") != f"{now:%Y-%m}":
            notify.send(f"{ch.name}: no candidate niche beat the control niches this month, so no new films are starting. See data/discovery.")
            st["no_niche"] = f"{now:%Y-%m}"
            jsonio.write(path, st)


def stats(ch, now: datetime) -> None:
    """The channel's numbers for the dashboard, kept on disk so the page never calls YouTube. A failed fetch keeps the old numbers."""
    path = ch.data / "stats.json"
    old = jsonio.read(path, {})
    if old.get("at") and now - datetime.fromisoformat(old["at"]) < STATS_EVERY:
        return
    try:
        got = youtube.channel_stats(ch)
    except Exception as e:  # noqa: BLE001 - quota, network or a missing token: the numbers simply wait
        print(f"{ch.slug}: channel numbers not fetched: {e}"[:300])
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    jsonio.write(path, {**got, "at": now.isoformat(timespec="seconds")})


def brand(ch, now: datetime) -> str:
    """The channel's About text, keywords and banner reach YouTube by themselves: whenever channels/<slug>/brand/ changes,
    the next tick sends it, and a tick without quota leaves it for the next."""
    folder = runtime.cfg().channels_dir / ch.slug / "brand"
    files = [folder / n for n in ("about.txt", "keywords.txt", "banner.jpg")]
    if not files[0].exists() or not files[1].exists():
        return "none"
    digest = hashlib.sha256(b"".join(f.read_bytes() for f in files if f.exists())).hexdigest()
    path = ch.data / "brand.json"
    if jsonio.read(path, {}).get("sent") == digest:
        return "sent"
    try:
        youtube.set_branding(ch, files[0].read_text(encoding="utf-8").strip(), files[1].read_text(encoding="utf-8").strip(),
                             files[2] if files[2].exists() else None)
    except Exception as e:  # noqa: BLE001 - quota or network: the next tick tries again
        print(f"{ch.slug}: branding not sent: {e}"[:300])
        return "waiting"
    path.parent.mkdir(parents=True, exist_ok=True)
    jsonio.write(path, {"sent": digest, "at": now.isoformat(timespec="seconds")})
    return "sent now"


def watch(ch, now: datetime) -> str:
    """For a channel fixed to its niche, the monthly clone test is a watchman: it never changes what the channel makes,
    but the owner hears once a month when the niche no longer beats the clone-filled controls or another niche does
    clearly better, which would be a case for a new channel."""
    if not ch.niche:
        return "none"
    path = runtime.cfg().data_dir / "discovery" / f"clone_test-{now:%Y-%m}.json"
    result = jsonio.read(path, None)
    if result is None:
        try:
            result = clone_test.run(ch.niches, now=now)
        except Exception as e:  # noqa: BLE001 - quota or network: the next tick runs it
            print(f"{ch.slug}: niche check not run: {e}"[:300])
            return "waiting"
    chosen = clone_test.verdict(result)
    if chosen == ch.niche:
        return "fine"
    state_path = runtime.cfg().data_dir / "summary.json"
    st = jsonio.read(state_path, {})
    if st.get(f"watch-{ch.slug}") == f"{now:%Y-%m}":
        return "told"
    rows = {r["name"]: r for r in result.get("rows", [])}
    mine = rows.get(ch.niche, {})
    line = f"{ch.name}: this month's niche check. {ch.niche}: {mine.get('escaped', 0):.1%} of new channels got out"
    if chosen:
        line += f"; {chosen} did clearly better ({rows[chosen]['escaped']:.1%}). The channel stays in its niche; a new channel could take the other."
    else:
        line += "; it no longer clearly beats the clone-filled controls. The channel keeps going; worth a look."
    notify.send(line)
    st[f"watch-{ch.slug}"] = f"{now:%Y-%m}"
    jsonio.write(state_path, st)
    return "told now"


REPORTS_EVERY = timedelta(hours=12)


def reports(ch, now: datetime) -> int:
    """YouTube's daily report files (impressions and CTR live only here) are kept on disk: YouTube deletes them after 60
    days, and the learning loop needs all of them. Twice a day; a failure just waits for the next tick."""
    folder = ch.data / "reports"
    state_path = folder / "state.json"
    st = jsonio.read(state_path, {"at": "", "since": {}})
    if st["at"] and now - datetime.fromisoformat(st["at"]) < REPORTS_EVERY:
        return 0
    try:
        found = youtube.new_reports(ch, st["since"])
        kept = 0
        for r in sorted(found, key=lambda r: r["created"]):
            path = folder / r["type"] / f'{r["start"][:10]}--{r["created"][:19].replace(":", "")}.csv'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(youtube.download_report(ch, r["url"]))
            st["since"][r["type"]] = max(st["since"].get(r["type"], ""), r["created"])
            kept += 1
            jsonio.write(state_path, st)
    except Exception as e:  # noqa: BLE001 - quota, network, a missing token: the next tick tries again
        print(f"{ch.slug}: reports not fetched: {e}"[:300])
        return 0
    st["at"] = now.isoformat(timespec="seconds")
    jsonio.write(state_path, st)
    return kept


AGENCY_EVERY = timedelta(days=1)


def agency(now: datetime) -> None:
    """The agency's turn for every channel, once a day, a paused one too: measuring what is published makes nothing."""
    for ch in channels.all_channels():
        last = (jsonio.read(ch.data / "agency" / "report.json", {}) or {}).get("at")
        tried = (jsonio.read(ch.data / "agency" / "tried.json", {}) or {}).get("at")
        if any(x and now - datetime.fromisoformat(x) < AGENCY_EVERY for x in (last, tried)):
            continue
        jsonio.write(ch.data / "agency" / "tried.json", {"at": now.isoformat(timespec="seconds")})
        try:
            agency_cycle.run(ch, now)
        except Exception as e:  # noqa: BLE001 - the agency never stops the tick
            print(f"{ch.slug}: agency failed: {e}"[:300])


def run(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    chans = [c for c in channels.all_channels() if c.active]
    for ch in chans:
        cleanup(ch, now)
        stats(ch, now)
        brand(ch, now)
        reports(ch, now)
        retention.refresh(ProductionStore(ch), now)  # what viewers did with each film, for the next film's director
        out = publish(ch, now)
        if out.startswith("waiting"):
            print(f"{ch.slug}: {out}")
        out = shorts(ch, now)
        if out.startswith("waiting"):
            print(f"{ch.slug}: short {out}")
    agency(now)
    clone_test.purge(now)
    topics.purge(now)
    plans = {}
    for ch in chans:
        plans[ch.slug] = planner.plan(ch, now)
        _tell(ch, plans[ch.slug], now)
        watch(ch, now)
    sent = summary(chans, now)
    path = runtime.cfg().data_dir / "tick.json"  # the dashboard says what the machine decided and when
    st = jsonio.read(path, {})
    st["last"] = {"at": now.isoformat(timespec="seconds"), "plans": plans}
    jsonio.write(path, st)
    return {"summary": sent, "plans": plans}
