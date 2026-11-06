"""python -m sf produce | tick | dash | auth [client_secret.json] | status | smoke [short|long]"""
import json
import sys
import time
from datetime import datetime, timezone


def main(argv: list[str]) -> int:
    from sf import runtime
    from sf.state import STEPS, VideoStore

    cmd = argv[0] if argv else "status"
    cfg = runtime.cfg()
    store = VideoStore(cfg.data_dir / "videos")
    if cmd == "produce":
        from sf import producer
        while True:
            out = producer.run_once(store)
            print(datetime.now(timezone.utc).strftime("%H:%M:%S"), out, flush=True)
            if out.startswith("did"):
                continue
            if out.startswith("error (retry in "):
                time.sleep(int(out.split("retry in ", 1)[1].split("s)", 1)[0]))
            else:
                time.sleep(900 if out.startswith(("waiting", "idle")) else 60)
    if cmd == "tick":
        from sf import tick
        print(json.dumps(tick.run(store=store)))
        return 0
    if cmd == "dash":
        from sf import dash
        dash.serve()
        return 0
    if cmd == "auth":
        from sf import youtube
        youtube.auth_cli(argv[1] if len(argv) > 1 else "client_secret.json")
        return 0
    if cmd == "status":
        led = runtime.ledger()
        print(f"Modal left this month: ${led.modal_left():.2f}   Cloudflare neurons left today: {led.cf_left()}")
        for v in store.all()[-30:]:
            title = v.steps.get("meta", {}).get("title") or v.steps.get("story", {}).get("title", "")
            print(f"{v.id:34} {v.status:10} {len(v.steps):2}/{len(STEPS)}  {title[:50]}  {v.note[:60]}")
        return 0
    if cmd == "smoke":
        from sf import script, story
        kind = argv[1] if len(argv) > 1 else "short"
        st = story.pick(kind, store)
        sc = script.write(st, kind)
        print(json.dumps(sc.to_dict(), indent=1, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
