"""Moves one production forward by one step. Waiting is not failing: quota and budget just mean try later."""
from datetime import datetime, timedelta, timezone

from studio.core import runtime
from studio.core.errors import BudgetWait, CheckFailed, QuotaExhausted
from studio.core.production import next_step
from studio.providers import notify

MAX_FAILS = 6  # with backoff this spans about two hours before a person is asked


def backoff_s(fails: int) -> int:
    return min(3600, 60 * 2 ** fails)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def advance(store, p, fmt) -> str:
    """Runs the next step of p. Returns one line saying what happened; 'did ...' means there is more to do at once."""
    label = f"{store.channel.slug}/{p.id}"
    if p.retry_after and _now() < datetime.fromisoformat(p.retry_after):
        return f"waiting {label}: retry after {p.retry_after}"
    name = next_step(p, fmt.order)
    if name is None:
        return _finish(store, p, label)
    step = fmt.step(name)
    if step.heavy and not runtime.cfg().heavy:
        return f"waiting {label}: {name} needs a machine with STUDIO_HEAVY=1"
    try:
        result = step.run(store, p) or {}
    except (BudgetWait, QuotaExhausted) as e:
        p.note = f"waiting: {e}"[:300]
        store.save(p)
        return f"waiting {label}: {e}"[:300]
    except CheckFailed as e:
        return _hold(store, p, label, name, str(e))
    except Exception as e:  # noqa: BLE001 - one video's failure must never stop the channel's other work
        p.fails += 1
        p.note = f"{name} failed: {e}"[:300]
        if p.fails >= MAX_FAILS:
            return _hold(store, p, label, name, str(e))
        p.retry_after = (_now() + timedelta(seconds=backoff_s(p.fails))).isoformat(timespec="seconds")
        store.save(p)
        return f"error {label} {name}: {e}"[:300]
    p.fails, p.note, p.retry_after = 0, "", ""
    store.mark(p, name, **result)
    if next_step(p, fmt.order) is None:
        return _finish(store, p, label)
    return f"did {label} {name}"


def _finish(store, p, label: str) -> str:
    p.status = "ready"
    store.save(p)
    title = p.steps.get("package", {}).get("title", p.id)
    notify.send(f"Ready to publish on {store.channel.name}: {title}")
    return f"ready {label}"


def _hold(store, p, label: str, step: str, why: str) -> str:
    p.status, p.note = "held", f"{step}: {why}"[:600]
    store.save(p)
    notify.send(f"Held on {store.channel.name}, {p.id}, at {step}: {why}"[:800])
    return f"held {label}: {why}"[:300]
