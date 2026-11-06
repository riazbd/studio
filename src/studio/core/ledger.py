"""Spend ledgers: Modal dollars per calendar month (UTC), Cloudflare neurons per UTC day."""
import threading
from datetime import datetime, timezone
from pathlib import Path

from studio.core import jsonio


_LOCK = threading.RLock()  # one process, several worker threads share the JSON file


def _utcnow():
    return datetime.now(timezone.utc)


class Ledger:
    def __init__(self, path, monthly_usd=30.0, stop_frac=0.8, cf_daily=9000, now=_utcnow, fixed_usd=0.0):
        self.path = Path(path)
        self.monthly_usd = monthly_usd
        self.stop_frac = stop_frac
        self.cf_daily = cf_daily
        self.now = now
        self.fixed_usd = fixed_usd  # volume storage + egress, billed every month regardless

    def _load(self):
        with _LOCK:
            return jsonio.read(self.path, {"modal": {}, "cf": {}, "log": []})

    def _month(self):
        return self.now().strftime("%Y-%m")

    def _day(self):
        return self.now().strftime("%Y-%m-%d")

    def spend_modal(self, usd: float, note: str = "") -> None:
        with _LOCK:
            self._spend_modal(usd, note)

    def _spend_modal(self, usd, note):
        d = self._load()
        m = self._month()
        d["modal"][m] = round(d["modal"].get(m, 0.0) + usd, 4)
        d["log"] = (d["log"] + [[self.now().isoformat(timespec="seconds"), "modal", round(usd, 4), note]])[-500:]
        jsonio.write(self.path, d)

    def modal_spent(self) -> float:
        return self._load()["modal"].get(self._month(), 0.0)

    def modal_left(self) -> float:
        return round(self.monthly_usd * self.stop_frac - self.fixed_usd - self.modal_spent(), 4)

    def can_modal(self, usd_estimate: float) -> bool:
        return usd_estimate <= self.modal_left()

    def spend_cf(self, neurons: int) -> None:
        with _LOCK:
            self._spend_cf(neurons)

    def _spend_cf(self, neurons):
        d = self._load()
        day = self._day()
        d["cf"] = {day: d["cf"].get(day, 0) + int(neurons)}
        jsonio.write(self.path, d)

    def exhaust_cf(self) -> None:
        """Cloudflare says today's free allocation is gone (other usage counts too): stop until 00:00 UTC."""
        with _LOCK:
            left = self.cf_left()
            if left > 0:
                self.spend_cf(left)

    def cf_left(self) -> int:
        return self.cf_daily - self._load()["cf"].get(self._day(), 0)

    def can_cf(self, neurons: int) -> bool:
        return neurons <= self.cf_left()
