"""Shares the machine between channels: each active channel in turn gets one step of its next unfinished production."""
from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.core.state import ProductionStore
from studio.pipeline import engine, steps


def _state_path():
    return runtime.cfg().data_dir / "scheduler.json"


def fresh_start() -> None:
    """A new version may hold the fix: every film waiting out a fault tries again at once (11 Nov 2026)."""
    for ch in channels.all_channels():
        store = ProductionStore(ch)
        for p in store.all():
            if p.status in ("draft", "working") and p.retry_after:
                p.retry_after = ""
                store.save(p)


def run_once() -> str:
    active = [c for c in channels.all_channels() if c.active]
    if not active:
        return "idle: no active channels"
    last = jsonio.read(_state_path(), {}).get("last", "")
    # start with the channel after the one served last
    order = sorted(active, key=lambda c: (c.slug <= last, c.slug))
    waiting = []
    for ch in order:
        store = ProductionStore(ch)
        for p in store.all():
            if p.status not in ("draft", "working"):
                continue
            out = engine.advance(store, p, steps.get(p.format))
            if out.startswith(("did", "ready", "held", "error", "retry")):
                jsonio.write(_state_path(), {"last": ch.slug})
                return out
            waiting.append(out)
            if not out.startswith("waiting") or "retry after" not in out:
                break  # one production per channel at a time, unless it is waiting to try again
    return waiting[0] if waiting else "idle: nothing to make"
