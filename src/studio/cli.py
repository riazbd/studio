"""python -m studio status | channels | run | produce | tick | dash | agency [channel] | retry <channel> <film> | pilot <channel> <film> [seconds] | auth <channel> | drive-auth | reports <channel> | topics <channel> | clone-test <channel> | brand <channel>"""
import json
import sys
import time
from datetime import datetime, timezone


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    from studio.core import channel as channels
    from studio.core import runtime
    from studio.core.state import ProductionStore

    cmd = argv[0] if argv else "status"
    if cmd == "status":
        led = runtime.ledger()
        print(f"Modal left this month: ${led.modal_left():.2f}   Cloudflare neurons left today: {led.cf_left()}")
        for ch in channels.all_channels():
            print(f"\n{ch.name} ({ch.slug}){'' if ch.active else '  paused'}")
            for p in ProductionStore(ch).all():
                print(f"  {p.id:34} {p.status:10} steps {','.join(p.steps) or '-':42} {p.note[:70]}")
        return 0
    if cmd == "channels":
        for ch in channels.all_channels():
            print(ch.slug, "|", ch.name, "|", ch.format, "|", "active" if ch.active else "paused")
        return 0
    if cmd in ("run", "produce"):
        from studio.pipeline import scheduler
        if cmd == "produce":
            scheduler.fresh_start()  # it starts after a deploy: the new version may hold the fix
        while True:
            out = scheduler.run_once()
            print(datetime.now(timezone.utc).strftime("%H:%M:%S"), out, flush=True)
            if cmd == "run":
                return 0
            if not out.startswith("did"):
                time.sleep(900 if out.startswith(("waiting", "idle")) else 60)
    if cmd == "tick":
        from studio.pipeline import housekeeping
        print(json.dumps(housekeeping.run()))
        return 0
    if cmd == "agency":  # measure, diagnose and learn from every published film; makes and publishes nothing
        from studio.agency import cycle
        for ch in ([channels.get(argv[1])] if len(argv) > 1 else channels.all_channels()):
            print(ch.slug, json.dumps(cycle.run(ch, datetime.now(timezone.utc))))
        return 0
    if cmd == "dash":
        from studio.dashboard import app
        app.serve()
        return 0
    if cmd == "pilot":  # pilot <channel> <film> <seconds>: a trial of the current rules beside the film, never inside it
        from studio.pipeline import pilot
        store = ProductionStore(channels.get(argv[1]))
        p = store.get(argv[2])
        out = runtime.cfg().data_dir / "pilots" / f"{argv[1]}--{argv[2]}"
        print(pilot.run(store, p, float(argv[3]) if len(argv) > 3 else 60.0, out))
        return 0
    if cmd == "retry":
        store = ProductionStore(channels.get(argv[1]))
        store.retry(store.get(argv[2]))
        print(f"{argv[2]} is back at work")
        return 0
    if cmd == "auth":
        from studio.providers import youtube
        youtube.auth_cli(channels.get(argv[1]))
        return 0
    if cmd == "drive-auth":  # once, as the owner: finished films are kept in the owner's Drive
        from studio.providers import drive
        drive.auth_cli(channels.all_channels()[0].client_secret)
        return 0
    if cmd == "reports":
        from studio.providers import youtube
        made = youtube.ensure_report_jobs(channels.get(argv[1]))
        print(f"{len(made)} new reporting jobs:", ", ".join(made) or "none needed")
        return 0
    if cmd == "brand":  # channels/<slug>/brand/: about.txt, keywords.txt, banner.jpg
        from studio.providers import youtube
        ch = channels.get(argv[1])
        folder = runtime.cfg().channels_dir / ch.slug / "brand"
        banner = folder / "banner.jpg"
        youtube.set_branding(ch, (folder / "about.txt").read_text(encoding="utf-8").strip(), (folder / "keywords.txt").read_text(encoding="utf-8").strip(),
                             banner if banner.exists() else None)
        print("about, keywords and banner set; the name, handle and picture are changed in YouTube Studio")
        return 0
    if cmd == "topics":
        from studio.discovery import clone_test, topics
        ch = channels.get(argv[1])
        print(json.dumps(topics.run(ch.slug, clone_test.current(ch.niches)), indent=1))
        return 0
    if cmd == "clone-test":
        from studio.discovery import clone_test
        print(json.dumps(clone_test.run(channels.get(argv[1]).niches), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
