"""Shares the machine between channels: each active channel in turn gets one step of its next unfinished production."""
from studio import formats
from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.core.production import ProductionStore


def discover(store: ProductionStore) -> None:
    """A folder under channels/<slug>/productions/ with a production.toml is a production."""
    root = store.channel.folder / "productions"
    if not root.exists():
        return
    for src in sorted(root.glob("*/production.toml")):
        if not store.exists(src.parent.name):
            store.create(src.parent.name)


def _state_path():
    return runtime.cfg().data_dir / "scheduler.json"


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
        discover(store)
        for p in store.all():
            if p.status not in ("draft", "working"):
                continue
            out = advance(store, p)
            if out.startswith(("did", "ready", "held", "error")):
                jsonio.write(_state_path(), {"last": ch.slug})
                return out
            waiting.append(out)
            break  # one production per channel at a time
    return waiting[0] if waiting else "idle: nothing to make"


def advance(store, p) -> str:
    from studio.pipeline import engine
    return engine.advance(store, p, formats.get(p.format))
