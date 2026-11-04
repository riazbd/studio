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
    render_local.narrate("vid1", "One. Two.")
    assert rt.ledger().modal_left() < before
    rt.ledger().spend_modal(rt.ledger().modal_left(), "x")
    with pytest.raises(render_local.BudgetWait):
        render_local.narrate("vid1", "One. Two.")
    assert len(fn.calls) == 1
