from dataclasses import replace

import pytest
from conftest import TOPIC

from studio.core import runtime
from studio.core.errors import BudgetWait, CheckFailed, QuotaExhausted
from studio.pipeline import engine
from studio.pipeline.steps import Format, Step
from studio.providers import notify


@pytest.fixture
def sent(monkeypatch):
    msgs = []
    monkeypatch.setattr(notify, "send", lambda t: msgs.append(t))
    return msgs


def fmt(*steps):
    return Format("fake", tuple(steps))


def ok(store, p):
    return {"done": True}


def test_runs_one_step_and_remembers_it(store, sent):
    p = store.create("a-film", TOPIC, "T")
    calls = []
    f = fmt(Step("one", lambda s, x: calls.append("one") or {"n": 1}), Step("two", ok))
    assert engine.advance(store, p, f).startswith("did")
    assert calls == ["one"] and store.get("a-film").steps["one"] == {"n": 1}
    assert store.get("a-film").status == "working"


def test_a_finished_step_never_runs_again(store, sent):
    p = store.create("a-film", TOPIC, "T")
    calls = []
    f = fmt(Step("one", lambda s, x: calls.append(1) or {}), Step("two", ok), Step("three", ok))
    engine.advance(store, p, f)
    engine.advance(store, store.get("a-film"), f)
    assert calls == [1]


def test_the_last_step_makes_it_ready_and_tells_the_owner(store, sent):
    p = store.create("a-film", TOPIC, "T")
    assert engine.advance(store, p, fmt(Step("package", lambda s, x: {}))).startswith("ready")
    assert store.get("a-film").status == "ready" and "T" in sent[0]


@pytest.mark.parametrize("err", [QuotaExhausted("out"), BudgetWait("broke")])
def test_waiting_for_quota_or_budget_is_not_a_failure(store, sent, err):
    p = store.create("a-film", TOPIC, "T")

    def run(s, x):
        raise err
    assert engine.advance(store, p, fmt(Step("one", run))).startswith("waiting")
    again = store.get("a-film")
    assert again.fails == 0 and again.status == "draft" and not sent


# A working studio never stops and never makes a wrong film (the owner, 11 Nov 2026): a fault is made again, without end.

def test_a_failed_check_is_made_again_never_held_and_never_passed(store, sent):
    p = store.create("a-film", TOPIC, "T")

    def run(s, x):
        raise CheckFailed("black screen")
    assert engine.advance(store, p, fmt(Step("check", run), Step("package", ok))).startswith("retry")
    again = store.get("a-film")
    assert again.status != "held" and "black screen" in again.note and "package" not in again.steps
    assert again.fails == 1 and again.retry_after and not sent


def test_a_fault_goes_back_to_the_step_it_came_from_and_clears_what_that_step_made(store, sent):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "render").mkdir()
    (wd / "render" / "0000000.mp4").write_bytes(b"old part")
    (wd / "final.mp4").write_bytes(b"old film")
    (wd / "script.json").write_text("{}")

    def check(s, x):
        raise CheckFailed("the picture holds still", redo="shots")
    f = fmt(Step("script", ok), Step("shots", ok), Step("render", ok, clear=("render", "final.mp4")), Step("check", check))
    for _ in range(4):
        engine.advance(store, store.get("a-film"), f)
    assert list(store.get("a-film").steps) == ["script"]
    assert not (wd / "render").exists() and not (wd / "final.mp4").exists() and (wd / "script.json").exists()


def test_a_crash_is_tried_again_without_end_and_waits_at_most_an_hour(store, sent):
    from datetime import datetime, timedelta, timezone
    p = store.create("a-film", TOPIC, "T")

    def run(s, x):
        raise ValueError("boom")
    f = fmt(Step("one", run))
    assert engine.advance(store, p, f).startswith("error")
    again = store.get("a-film")
    assert again.fails == 1 and again.retry_after and not sent
    assert engine.advance(store, again, f).startswith("waiting")  # the backoff is respected
    again.retry_after, again.fails = "", 500
    assert engine.advance(store, again, f).startswith("error")
    again = store.get("a-film")
    assert again.status != "held" and not sent
    assert datetime.fromisoformat(again.retry_after) - datetime.now(timezone.utc) <= timedelta(hours=1, seconds=5)


def test_success_clears_old_failures(store, sent):
    p = store.create("a-film", TOPIC, "T")
    p.fails, p.note = 3, "earlier trouble"
    engine.advance(store, p, fmt(Step("one", ok), Step("two", ok)))
    again = store.get("a-film")
    assert again.fails == 0 and again.note == ""


def test_a_heavy_step_never_runs_on_a_light_machine(store, sent):
    p = store.create("a-film", TOPIC, "T")
    f = fmt(Step("render", lambda s, x: pytest.fail("rendered on the VPS"), heavy=True))
    assert "STUDIO_HEAVY" in engine.advance(store, p, f)
    assert store.get("a-film").fails == 0


def test_a_heavy_step_runs_where_it_is_allowed(store, sent, rt):
    runtime.set(cfg=replace(runtime.cfg(), heavy=True), ledger=runtime.ledger())
    p = store.create("a-film", TOPIC, "T")
    assert engine.advance(store, p, fmt(Step("render", ok, heavy=True), Step("next", ok))).startswith("did")



def test_a_step_trying_again_no_longer_shows_its_old_fault_as_current(store, sent):
    """The dashboard said "voice failed ... tries again 08:29" for an hour while the voice was reading (11 Nov 2026)."""
    p = store.create("a-film", TOPIC, "T")
    p.status, p.fails, p.note, p.retry_after = "working", 2, "voice failed: 503", "2020-01-01T00:00:00+00:00"
    store.save(p)
    seen = {}

    def run(s, x):
        q = s.get("a-film")
        seen.update(note=q.note, retry=q.retry_after)
        return {}
    engine.advance(store, p, fmt(Step("voice", run), Step("two", ok)))
    assert seen["note"].startswith("trying again") and "503" in seen["note"] and seen["retry"] == ""


def test_a_film_whose_voice_waits_for_a_key_waits_until_then_and_lets_the_channel_go_on(store, sent):
    """The owner, 16 Nov 2026: "Do not let TTS exhaustion block unrelated research, scripting, visual planning or other
    production work." A wait that knows when a key returns sets the film's retry time, so the scheduler moves on."""
    import time
    from datetime import datetime
    p = store.create("a-film", TOPIC, "T")
    back = time.time() + 3600

    def run(s, x):
        raise QuotaExhausted("every key resting", retry_at=back)
    out = engine.advance(store, p, fmt(Step("voice", run)))
    again = store.get("a-film")
    assert out.startswith("waiting") and "retry after" in out and again.fails == 0
    assert abs(datetime.fromisoformat(again.retry_after).timestamp() - back) < 2
