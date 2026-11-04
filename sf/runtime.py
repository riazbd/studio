"""Process-wide config and ledger, loaded lazily so modules keep the plan's signatures; tests call set()."""
import os

from sf import config
from sf.ledger import Ledger

_cfg = None
_ledger = None


def cfg() -> config.Config:
    global _cfg
    if _cfg is None:
        _cfg = config.load(os.environ.get("SF_ENV", ".env"))
    return _cfg


def ledger() -> Ledger:
    global _ledger
    if _ledger is None:
        c = cfg()
        _ledger = Ledger(c.data_dir / "ledger.json", c.monthly_modal_usd, c.modal_stop_frac, c.cf_daily_neurons,
                         fixed_usd=c.modal_fixed_usd)
    return _ledger


def set(cfg=None, ledger=None) -> None:  # noqa: A001 - mirrors the getters
    global _cfg, _ledger
    _cfg, _ledger = cfg, ledger
