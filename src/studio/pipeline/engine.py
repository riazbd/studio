"""Moves one production forward by one step. Waiting is not failing: quota and budget just mean try later.

A working studio never stops and never makes a wrong film (the owner, 11 Nov 2026): a fault or a crash is tried again
without end, after a wait that grows to an hour; a fault from an earlier step sends the film back to that step."""
import shutil
from datetime import datetime, timedelta, timezone

from studio.core import runtime
from studio.core.errors import BudgetWait, CheckFailed, QuotaExhausted
from studio.core.state import next_step
from studio.providers import notify

LONGEST_WAIT = 3600


def backoff_s(fails: int) -> int:
    return LONGEST_WAIT if fails >= 6 else min(LONGEST_WAIT, 60 * 2 ** fails)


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
    if p.note or p.retry_after:  # the dashboard shows it trying again, not an old fault as if it were now
        p.note = ("trying again (last time: " + p.note.removeprefix("trying again (last time: ").removesuffix(")") + ")")[:600] if p.note else ""
        p.retry_after = ""
        store.save(p)
    if step.heavy and not runtime.cfg().heavy:
        return f"waiting {label}: {name} needs a machine with STUDIO_HEAVY=1"
    try:
        result = step.run(store, p) or {}
    except (BudgetWait, QuotaExhausted) as e:
        p.note = f"waiting: {e}"[:300]
        when = getattr(e, "retry_at", None)
        if when and when > _now().timestamp():  # a key returns then: the film waits and the channel's other films go on
            p.retry_after = datetime.fromtimestamp(when, timezone.utc).isoformat(timespec="seconds")
            store.save(p)
            return f"waiting {label}: retry after {p.retry_after}: {e}"[:300]
        store.save(p)
        return f"waiting {label}: {e}"[:300]
    except CheckFailed as e:
        back = e.redo if e.redo in fmt.order and fmt.order.index(e.redo) < fmt.order.index(name) else name
        _back_to(store, p, fmt, back)
        _later(store, p, f"{name}: {e}")
        return f"retry {label} from {back}: {e}"[:300]
    except Exception as e:  # noqa: BLE001 - one video's failure must never stop the channel's other work
        _later(store, p, f"{name} failed: {e}")
        return f"error {label} {name}: {e}"[:300]
    p.fails, p.note, p.retry_after = 0, "", ""
    store.mark(p, name, **result)
    if next_step(p, fmt.order) is None:
        return _finish(store, p, label)
    return f"did {label} {name}"


def _finish(store, p, label: str) -> str:
    p.status = "ready"
    store.save(p)
    if store.channel.auto_publish:
        notify.send(f"Ready on {store.channel.name}: {p.title or p.id}. It goes public by itself at the next daily slot.")
    else:
        notify.send(f"Waiting for your approval on {store.channel.name}: {p.title or p.id}")
    return f"ready {label}"


def _later(store, p, why: str) -> None:
    p.fails += 1
    p.note = why[:600]
    p.retry_after = (_now() + timedelta(seconds=backoff_s(p.fails))).isoformat(timespec="seconds")
    if p.status == "draft":
        p.status = "working"
    store.save(p)


def _back_to(store, p, fmt, step: str) -> None:
    """The film goes back to step: it and every later step run again, and what they made that a rerun would reuse goes."""
    wd = store.workdir(p)
    for s in fmt.steps[fmt.order.index(step):]:
        p.steps.pop(s.name, None)
        for name in s.clear:
            f = wd / name
            shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)
