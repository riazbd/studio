"""One turn of the agency for a channel: measure every published film, diagnose it, keep the lessons (which the next
film's director reads), measure the Partner Program progress, gather what viewers ask, and write one report the owner's
dashboard shows in plain words. Then the market (public data), the subjects it would make next and the calendar, the
experiments it proposes and the business view. A department that fails is named and the others go on. It makes and publishes nothing,
so it runs for a paused channel too. python -m studio agency [channel]"""
from datetime import datetime, timedelta

from studio.agency import advice, analytics, business, community, diagnose, experiments, market, memory, monetization, strategy
from studio.core import jsonio
from studio.core.state import ProductionStore
from studio.providers import youtube


def _health(videos: list[dict]) -> str:
    if not videos or all(any(f["code"] == "too_early" for f in v["findings"]) for v in videos):
        return "early"
    problems = [f for v in videos for f in v["findings"] if f["change"] and f["confidence"] != "low"]
    return "needs attention" if problems else "growing"


def run(channel, now: datetime) -> dict:
    store = ProductionStore(channel)
    failed, measured, videos, money, talk = [], {"videos": [], "unavailable": []}, [], {}, {}
    try:
        measured = analytics.measure(store, now)
    except Exception as e:  # noqa: BLE001 - every department is tried; the failure is named in the report
        failed.append("analytics")
        print(f"{channel.slug}: analytics failed: {e}"[:300])
    base = diagnose.baseline(measured["videos"])
    for v in measured["videos"]:
        found = diagnose.findings(v, base)
        memory.learn(channel, v["id"], v["title"], found, now)
        videos.append({**v, "findings": found})
    try:
        st = youtube.channel_stats(channel)
        a, b = analytics.year_back(now)
        tot = youtube.channel_totals(channel, a, b)
        short = youtube.channel_totals(channel, (now - timedelta(days=90)).date().isoformat(), b)
        uploads = sum(1 for p in store.all() if p.status == "published" and (p.steps.get("publish") or {}).get("at", "") >= (now - timedelta(days=90)).isoformat())
        money = monetization.progress(st["subscribers"], tot["long_minutes"] / 60, short["short_views"], uploads)
    except Exception as e:  # noqa: BLE001
        failed.append("monetization")
        print(f"{channel.slug}: monetization failed: {e}"[:300])
    try:
        talk = community.digest(channel, now)
    except Exception as e:  # noqa: BLE001
        failed.append("community")
        print(f"{channel.slug}: community failed: {e}"[:300])
    plan, intel, deals = {}, {}, {}
    try:  # what is in the field, read from public data only
        intel = market.run(channel, now)
    except Exception as e:  # noqa: BLE001
        failed.append("market")
        print(f"{channel.slug}: market failed: {e}"[:300])
    try:  # the subjects the agency would make next, with why, and when
        found = jsonio.read(channel.data / "topics.json", None) or {"topics": [], "explore": []}
        advised = advice.advise(channel, found, store.all(), now)
        plan = strategy.run(channel, advised["topics"] + advised.get("explore", []), store.all(), now)
    except Exception as e:  # noqa: BLE001
        failed.append("strategy")
        print(f"{channel.slug}: strategy failed: {e}"[:300])
    try:
        experiments.suggest(channel, measured, store, now)  # proposals wait in experiments.json for the owner
    except Exception as e:  # noqa: BLE001
        failed.append("experiments")
        print(f"{channel.slug}: experiments failed: {e}"[:300])
    try:
        deals = business.run(channel, {"subscribers": (money or {}).get("subscribers", 0)}, measured, now)
    except Exception as e:  # noqa: BLE001
        failed.append("business")
        print(f"{channel.slug}: business failed: {e}"[:300])
    report = {"at": now.isoformat(timespec="seconds"), "health": _health(videos), "videos": videos, "unavailable": measured["unavailable"],
              "monetization": money, "community": {k: talk.get(k) for k in ("comments", "questions", "drafts")} if talk else {},
              "lessons": memory.read(channel).get("lessons", []), "failed": failed,
              "market": {k: intel.get(k) for k in ("channels", "breakouts", "formats", "phrases", "questions", "changes", "unavailable")} if intel else {},
              "strategy": {k: plan.get(k) for k in ("pillars", "series", "calendar")} if plan else {},
              "experiments": experiments.read(channel), "business": {k: deals.get(k) for k in ("ready", "why", "categories", "disclosure")} if deals else {}}
    jsonio.write(channel.data / "agency" / "report.json", report)
    return {"videos": len(videos), "health": report["health"], "monetization": bool(money), "failed": failed}
