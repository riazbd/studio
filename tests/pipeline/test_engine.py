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


def test_a_failed_check_holds_it_at_once(store, sent):
    p = store.create("a-film", TOPIC, "T")

    def run(s, x):
        raise CheckFailed("black screen")
    assert engine.advance(store, p, fmt(Step("check", run), Step("package", ok))).startswith("held")
    again = store.get("a-film")
    assert again.status == "held" and "black screen" in again.note and "package" not in again.steps and sent


def test_a_crash_backs_off_then_holds_after_too_many(store, sent):
    p = store.create("a-film", TOPIC, "T")

    def run(s, x):
        raise ValueError("boom")
    f = fmt(Step("one", run))
    assert engine.advance(store, p, f).startswith("error")
    again = store.get("a-film")
    assert again.fails == 1 and again.retry_after and not sent
    assert engine.advance(store, again, f).startswith("waiting")  # the backoff is respected
    again.retry_after = ""
    again.fails = engine.MAX_FAILS - 1
    assert engine.advance(store, again, f).startswith("held")
    assert store.get("a-film").status == "held" and sent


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
