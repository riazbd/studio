import pytest

from sf import render_local


class FakeFn:
    def __init__(self):
        self.calls = []

    def remote(self, *args, **kw):
        self.calls.append((args, kw))
        return {"ok": True}


def test_music_passes_track_name(monkeypatch, rt):
    fn = FakeFn()
    monkeypatch.setattr(render_local, "_fn", lambda name: fn)
    render_local.music("vid1", "soft piano", 50.0, "music_2", seed=44)
    assert fn.calls == [(("vid1", "soft piano", 50.0), {"seed": 44, "name": "music_2"})]


def test_call_records_spend_and_blocks_when_over_budget(monkeypatch, rt):
    fn = FakeFn()
    monkeypatch.setattr(render_local, "_fn", lambda name: fn)
    before = rt.ledger().modal_left()
    render_local.narrate("vid1", ["vo/000.wav"], [0.3], "One. Two.")
    assert rt.ledger().modal_left() < before
    rt.ledger().spend_modal(rt.ledger().modal_left(), "x")
    with pytest.raises(render_local.BudgetWait):
        render_local.narrate("vid1", ["vo/000.wav"], [0.3], "One. Two.")
    assert len(fn.calls) == 1


def test_pending_skips_existing_clips_unless_forced():
    from sf.resume import pending
    tasks = [{"output_filename": "b01"}, {"output_filename": "b02"}, {"output_filename": "b03", "force": True}]
    assert [t["output_filename"] for t in pending(tasks, {"b01", "b03"})] == ["b02", "b03"]


def test_call_books_estimate_before_remote(monkeypatch, rt):
    seen = []

    class Spy(FakeFn):
        def remote(self, *a, **k):
            seen.append(rt.ledger().modal_spent())
            raise KeyboardInterrupt  # a SIGTERM'd process never reaches `finally`-style bookkeeping
    monkeypatch.setattr(render_local, "_fn", lambda name: Spy())
    with pytest.raises(KeyboardInterrupt):
        render_local.narrate("vid1", ["vo/000.wav"], [0.3], "One. Two.")
    assert seen[0] > 0  # the estimate was on the books while the call ran


def test_gpu_rate_counts_memory_and_cpu():
    # L40S $1.95/h plus 32 GiB at $0.008/GiB-h plus 2 cores at $0.0473/core-h
    assert render_local.GPU_PER_S == pytest.approx(1.95 / 3600 + 32 * 0.008 / 3600 + 2 * 0.0473 / 3600)
    assert render_local.STARTUP_S >= 40


def test_modal_timeouts_are_tight():
    import ast
    tree = ast.parse(open("sf/modal_app.py", encoding="utf-8").read())
    timeouts = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for d in node.decorator_list:
                if isinstance(d, ast.Call):
                    for kw in d.keywords:
                        if kw.arg == "timeout":
                            timeouts[node.name] = eval(compile(ast.Expression(kw.value), "", "eval"))
    assert timeouts["narrate"] <= 2700 and timeouts["music"] <= 1800 and timeouts["motion"] <= 5400
    assert max(timeouts.values()) <= 5400
