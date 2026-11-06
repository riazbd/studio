from datetime import datetime, timezone

from studio.core.ledger import Ledger


def at(y, m, d, h=12):
    return datetime(y, m, d, h, tzinfo=timezone.utc)


def test_modal_month_reset(tmp_path):
    led = Ledger(tmp_path / "ledger.json", now=lambda: at(2026, 10, 15))
    led.spend_modal(10, "oct render")
    assert led.modal_left() == 14.0
    led.now = lambda: at(2026, 11, 1, 0)
    assert led.modal_left() == 24.0


def test_cf_day_reset(tmp_path):
    led = Ledger(tmp_path / "ledger.json", now=lambda: at(2026, 11, 4, 23))
    led.spend_cf(8900)
    assert led.can_cf(200) is False
    led.now = lambda: at(2026, 11, 5, 0)
    assert led.can_cf(200) is True


def test_ledger_persists(tmp_path):
    p = tmp_path / "ledger.json"
    Ledger(p, now=lambda: at(2026, 11, 4)).spend_modal(3.5, "x")
    assert Ledger(p, now=lambda: at(2026, 11, 4)).modal_left() == 20.5


def test_can_modal_respects_stop_fraction(tmp_path):
    led = Ledger(tmp_path / "l.json", now=lambda: at(2026, 11, 4))
    led.spend_modal(23, "x")
    assert led.can_modal(0.5) is True
    assert led.can_modal(1.5) is False


def test_ledger_threadsafe(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    led = Ledger(tmp_path / "l.json", now=lambda: at(2026, 11, 4))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda i: led.spend_cf(1), range(80)))
    assert led.cf_left() == 9000 - 80


def test_fixed_monthly_costs_reserved(tmp_path):
    # model weights in the Modal volume bill every month whether or not anything renders
    led = Ledger(tmp_path / "l.json", fixed_usd=6.5, now=lambda: at(2026, 11, 4))
    assert led.modal_left() == 17.5
