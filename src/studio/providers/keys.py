"""Every configured API key of a provider, lent out one request at a time (15 Nov 2026; the owner: "unlimited
configurable API key rotation ... respect actual provider quotas, account/project restrictions and terms of service").

Each Google project has its own free allowance per model and per service (text, speech), so a key is tracked per
service and model: when it may be asked again after a limit (the delay Google gives, else midnight Pacific for a daily
limit, else a minute), what it has spent today, and how many requests it has out now. A key out of one allowance is
never asked for it again until it returns, and the next free key is lent at once. A key Google refuses (401, 403) is
never lent again. What one job learns, every other job reads from the same file; the file holds fingerprints of the
keys, never the keys. There is no limit on how many keys there are."""
import contextlib
import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

MINUTE = 60.0  # a limit with no delay given and no word of a day: a per-minute limit
DAILY = ("per day", "perday", "per_day", "daily")
DELAY = re.compile(r"retry in\s+(?:(\d+)h)?\s*(?:(\d+)m(?!s))?\s*(?:(\d+(?:\.\d+)?)s)?", re.I)  # "Please retry in 8h50m56s"
RETRY = re.compile(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"')  # google.rpc.RetryInfo
REPLACE_TRIES = 5  # writes of the shared state before it waits for the next one
WAKE = 1.0  # seconds between looks for a key a busy worker has given back


def fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def _pacific():
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Los_Angeles")
    except Exception:  # noqa: BLE001 - no time zone data on this machine: Pacific standard time
        return timezone(timedelta(hours=-8))


def pacific_midnight(now: float) -> float:
    """When Google's free daily allowances reset."""
    t = datetime.fromtimestamp(now, _pacific())
    return (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def _day(now: float) -> str:
    return datetime.fromtimestamp(now, _pacific()).date().isoformat()


def cooldown(text: str, now: float) -> float:
    """Until when a key that answered a limit with text rests."""
    m = RETRY.search(text or "")
    if m:
        return now + float(m.group(1)) + 1
    m = DELAY.search(text or "")
    if m and any(m.groups()):
        h, mi, s = m.groups()
        return now + int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0) + 1
    if any(d in (text or "").lower() for d in DAILY):
        return pacific_midnight(now)
    return now + MINUTE


class Spent(Exception):
    """No key may be asked for this service and model before ready_at (epoch seconds)."""

    def __init__(self, service: str, model: str, ready_at: float | None):
        super().__init__(f"every key is out of {service} allowance for {model}" + (
            f" until {datetime.fromtimestamp(ready_at, timezone.utc).isoformat(timespec='seconds')}" if ready_at else ""))
        self.service, self.model, self.ready_at = service, model, ready_at


class Pool:
    def __init__(self, keys, state: str | Path | None = None, clock=time.time):
        self.keys = list(dict.fromkeys(k for k in keys if k is not None))
        self.fps = {k: fingerprint(k) for k in self.keys}
        self.path = Path(state) if state else None
        self.clock, self.sleep = clock, time.sleep
        self._cv = threading.Condition()
        self._busy, self._turn = {}, {}
        self._until, self._bad, self._used, self._new = {}, set(), {}, {}
        self._mtime = None
        self._read()

    # --- the shared file -------------------------------------------------------------------------------------------
    def _read(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            mtime = self.path.stat().st_mtime
            if mtime == self._mtime:
                return
            got = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self._mtime = mtime
        for k, v in (got.get("until") or {}).items():
            self._until[k] = max(self._until.get(k, 0.0), float(v))
        self._bad |= set(got.get("bad") or [])
        for k, v in (got.get("used") or {}).items():
            self._used[k] = max(self._used.get(k, 0), int(v) + self._new.get(k, 0))

    def _write(self) -> None:
        if not self.path:
            return
        self._mtime = None
        self._read()  # what other jobs wrote since, merged first
        now = self.clock()
        today = _day(now)
        data = {"until": {k: v for k, v in self._until.items() if v > now},
                "bad": sorted(self._bad), "used": {k: v for k, v in self._used.items() if k.startswith(today)}}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        for attempt in range(REPLACE_TRIES):  # Windows refuses a replace while another job reads the file (WinError 5)
            try:
                os.replace(tmp, self.path)
                break
            except PermissionError:
                time.sleep(0.05 * (attempt + 1))
        else:
            tmp.unlink(missing_ok=True)
            return  # not shared this time: this job still knows it, and the next write carries it
        self._new = {}
        try:
            self._mtime = self.path.stat().st_mtime
        except OSError:
            pass

    # --- lending -----------------------------------------------------------------------------------------------------
    def _slot(self, key: str, service: str, model: str) -> str:
        return f"{self.fps[key]}|{service}|{model}"

    def _free(self, key, service, model, now) -> bool:
        return self.fps[key] not in self._bad and self._until.get(self._slot(key, service, model), 0.0) <= now

    def take(self, service: str, model: str, per_key: int | None = None, prefer: int | None = None) -> str | None:
        """A key free for this service and model, the least busy and next in turn; None when there is none now."""
        with self._cv:
            self._read()
            now = self.clock()
            n = len(self.keys)
            if not n:
                return None
            start = (prefer if prefer is not None else self._turn.get((service, model), -1) + 1) % n
            order = [self.keys[(start + i) % n] for i in range(n)]
            free = [k for k in order if self._free(k, service, model, now)
                    and (per_key is None or self._busy.get((k, service, model), 0) < per_key)]
            if not free:
                return None
            k = min(free, key=lambda k: self._busy.get((k, service, model), 0))
            self._busy[(k, service, model)] = self._busy.get((k, service, model), 0) + 1
            self._turn[(service, model)] = self.keys.index(k)
            used = f"{_day(now)}|{service}|{model}|{self.fps[k]}"
            self._used[used] = self._used.get(used, 0) + 1
            self._new[used] = self._new.get(used, 0) + 1
            return k

    def done(self, key: str, service: str, model: str) -> None:
        with self._cv:
            b = (key, service, model)
            self._busy[b] = max(0, self._busy.get(b, 0) - 1)
            if self._new:
                self._write()
            self._cv.notify_all()

    def limited(self, key: str, service: str, model: str, text: str = "") -> float:
        """The provider said this key is out of this allowance (429): it rests until then. Returns when."""
        with self._cv:
            until = cooldown(text, self.clock())
            slot = self._slot(key, service, model)
            self._until[slot] = max(self._until.get(slot, 0.0), until)
            self._write()
            self._cv.notify_all()
            return until

    def bad(self, key: str) -> None:
        """The provider refused the key itself (401, 403): never lent again."""
        with self._cv:
            self._bad.add(self.fps[key])
            self._write()

    def free(self, service: str, model: str) -> int:
        """Keys that may be asked for this service and model now, busy or not."""
        with self._cv:
            self._read()
            now = self.clock()
            return sum(1 for k in self.keys if self._free(k, service, model, now))

    def ready_at(self, service: str, model: str) -> float | None:
        """When a key may next be asked: now when one is free (or only busy), else the soonest return; None with no key."""
        with self._cv:
            self._read()
            now = self.clock()
            good = [k for k in self.keys if self.fps[k] not in self._bad]
            if not good:
                return None
            return max(now, min(self._until.get(self._slot(k, service, model), 0.0) for k in good))

    def usage(self, service: str, model: str) -> dict[str, int]:
        """Requests lent today per key (by fingerprint)."""
        with self._cv:
            self._read()
            head = f"{_day(self.clock())}|{service}|{model}|"
            return {k[len(head):]: v for k, v in self._used.items() if k.startswith(head)}

    @contextlib.contextmanager
    def lease(self, service: str, model: str, per_key: int | None = None, wait: float = 0.0, prefer: int | None = None):
        """A key for one request, given back after it. A key busy with another worker is waited for; one resting
        returns within wait seconds is slept for; otherwise Spent says when the first returns."""
        while True:
            k = self.take(service, model, per_key, prefer)
            if k is not None:
                break
            ready = self.ready_at(service, model)
            if ready is None:
                raise Spent(service, model, None)
            gap = ready - self.clock()
            if gap <= 0:  # free but busy: another worker gives it back soon
                with self._cv:
                    self._cv.wait(WAKE)
                continue
            if gap > wait:
                raise Spent(service, model, ready)
            self.sleep(gap)
        try:
            yield k
        finally:
            self.done(k, service, model)


_pools: dict = {}
_lock = threading.Lock()


def gemini() -> Pool:
    """The pool of every Google key configured, its state kept in the data folder for every job on this machine."""
    from studio.core import runtime
    c = runtime.cfg()
    ident = (tuple(c.gemini_keys), str(c.data_dir))
    with _lock:
        if ident not in _pools:
            _pools[ident] = Pool(ident[0] or ("",), Path(c.data_dir) / "keys" / "gemini.json")  # no key: asked keyless, as before
        return _pools[ident]
