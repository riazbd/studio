from datetime import datetime, timezone

import pytest

from sf import llm, producer, tick
from sf.state import STEPS, VideoStore


def at(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=timezone.utc)


@pytest.fixture
def store(tmp_path):
    return VideoStore(tmp_path / "videos")


@pytest.fixture
def steps(monkeypatch):
    """Replace every real step with a recorder."""
    done = []

    def fake(step):
        def run(store, v):
            done.append((v.kind, step))
            return {"ok": True}
        return run
    monkeypatch.setattr(producer, "STEP_FNS", {s: fake(s) for s in STEPS if s != "upload"})
    return done


def test_long_first_when_budget(store, steps, tmp_path):
    from sf.ledger import Ledger
    led = Ledger(tmp_path / "l.json", now=lambda: at(2026, 11, 27, 12))  # 4 Shorts still due this month
    led.spend_modal(4, "x")  # $20 left of the $24 stop line
    out = producer.run_once(store, led)
    assert steps == [("long", "story")] and "long" in out


def test_short_when_long_buffer_full(store, steps, rt):
    lv = store.new("long")
    store.mark(lv, "script", title="T")
    lv.status = "ready"
    store.save(lv)
    producer.run_once(store, rt.ledger())
    assert steps == [("short", "story")]


def test_no_short_without_film(store, steps, rt, monkeypatch):
    monkeypatch.setattr(producer, "START_RESERVE", {"long": 99.0, "short": 1.0})  # no money for a film
    out = producer.run_once(store, rt.ledger())
    assert steps == [] and "waiting" in out


def test_film_has_two_shorts_at_most(store, steps, rt):
    lv = store.new("long")
    store.mark(lv, "script", title="T")
    lv.status = "ready"
    store.save(lv)
    for _ in range(2):
        sv = store.new("short")
        store.mark(sv, "story", title="T", teaser_of=lv.id)
        sv.status = "published"
        store.save(sv)
    lv2 = store.get(lv.id)
    lv2.status = "published"
    store.save(lv2)
    from sf import story
    assert story.film_to_cut(store) is None


def test_waits_when_budget_low(store, steps, rt):
    rt.ledger().spend_modal(23, "x")  # $1 left
    out = producer.run_once(store, rt.ledger())
    assert steps == [] and "waiting for credit reset" in out


def test_continues_video_in_progress(store, steps, rt):
    v = store.new("short")
    for s in ["story", "script", "cast"]:
        store.mark(v, s)
    lv = store.new("long")
    lv.status = "ready"
    store.save(lv)
    producer.run_once(store, rt.ledger())
    assert steps == [("short", "keys")]


def test_last_step_marks_ready(store, steps, rt):
    v = store.new("short")
    for s in STEPS[:-2]:
        store.mark(v, s)
    lv = store.new("long")
    lv.status = "ready"
    store.save(lv)
    producer.run_once(store, rt.ledger())
    assert store.get(v.id).status == "ready"


def test_step_failure_counts_then_fails(store, rt, monkeypatch, sent):
    def boom(store, v):
        raise RuntimeError("model fell over")
    monkeypatch.setattr(producer, "STEP_FNS", {s: boom for s in STEPS})
    lv = store.new("long")
    store.mark(lv, "script", title="T")
    lv.status = "ready"
    store.save(lv)
    for _ in range(producer.MAX_FAILS):
        producer.run_once(store, rt.ledger())
    v = [x for x in store.all() if x.kind == "short"][0]
    assert v.status == "failed" and len(sent) == 1


def test_budget_wait_inside_step_is_not_a_failure(store, rt, monkeypatch):
    from sf.render_local import BudgetWait

    def wait(store, v):
        raise BudgetWait("modal budget")
    monkeypatch.setattr(producer, "STEP_FNS", {s: wait for s in STEPS})
    out = producer.run_once(store, rt.ledger())
    v = store.all()[0]
    assert "waiting" in out and v.fails == 0 and v.status != "failed"


@pytest.fixture
def sent(monkeypatch):
    msgs = []
    monkeypatch.setattr("sf.telegram.send", lambda text: msgs.append(text))
    return msgs


@pytest.fixture
def published(monkeypatch):
    out = []

    def fake_publish(store, v):
        out.append(v.kind)
        store.mark(v, "upload", video_id="x", at=tick._now_iso())
        v.status = "published"
        store.save(v)
        return True
    monkeypatch.setattr("sf.youtube.publish", fake_publish)
    return out


def ready(store, kind):
    v = store.new(kind)
    v.status = "ready"
    store.save(v)
    return v


def audited(rt):
    from dataclasses import replace
    rt.set(cfg=replace(rt.cfg(), audited=True), ledger=rt.ledger())


def test_no_upload_before_audit(store, published, sent, monkeypatch):
    """Unaudited API uploads are locked private for good, so the videos wait in the buffer instead."""
    ready(store, "short")
    assert tick.run(at(2026, 11, 6, 23, 5), store)["published"] == []
    assert published == [] and store.all()[0].status == "ready"


def test_publish_slots(store, published, sent, monkeypatch, rt):
    audited(rt)
    for _ in range(3):
        ready(store, "short")
    ready(store, "long")
    clock = {"now": at(2026, 11, 7, 14, 50)}  # Saturday 14:50
    monkeypatch.setattr(tick, "_now_iso", lambda: clock["now"].isoformat())
    assert tick.run(clock["now"], store)["published"] == []
    clock["now"] = at(2026, 11, 7, 15, 5)
    assert tick.run(clock["now"], store)["published"] == ["long"]
    clock["now"] = at(2026, 11, 7, 23, 5)  # Saturday is not a Short day
    assert tick.run(clock["now"], store)["published"] == []
    clock["now"] = at(2026, 11, 8, 23, 5)  # Sunday
    assert tick.run(clock["now"], store)["published"] == ["short"]
    clock["now"] = at(2026, 11, 8, 23, 15)
    assert tick.run(clock["now"], store)["published"] == []  # one per slot
    clock["now"] = at(2026, 11, 10, 23, 5)  # Tuesday
    assert tick.run(clock["now"], store)["published"] == []
    clock["now"] = at(2026, 11, 11, 23, 1)  # Wednesday
    assert tick.run(clock["now"], store)["published"] == ["short"]


def test_teaser_waits_for_its_long_video(store, published, sent, monkeypatch, rt):
    audited(rt)
    lv = ready(store, "long")
    teaser = ready(store, "short")
    store.mark(teaser, "story", title="Balto", teaser_of=lv.id)
    now = at(2026, 11, 8, 23, 1)  # Sunday, but the film isn't out yet
    monkeypatch.setattr(tick, "_now_iso", lambda: now.isoformat())
    assert tick.run(now, store)["published"] == [] and store.get(teaser.id).status == "ready"
    lv = store.get(lv.id)
    lv.status = "published"
    store.save(lv)
    assert tick.run(now, store)["published"] == ["short"]


def test_daily_summary_once(store, sent, published, rt):
    tick.run(at(2026, 11, 5, 16, 2), store)
    tick.run(at(2026, 11, 5, 16, 12), store)
    assert sum("Daily" in m for m in sent) == 1


def test_cleanup_after_seven_days(store, published, sent, monkeypatch, rt):
    audited(rt)
    v = ready(store, "short")
    wd = store.workdir(v)
    (wd / "final.mp4").write_bytes(b"x")
    (wd / "keys").mkdir()
    (wd / "keys" / "b01.png").write_bytes(b"x")
    store.mark(v, "upload", video_id="x", at=at(2026, 11, 1, 23).isoformat())
    v.status = "published"
    store.save(v)
    tick.run(at(2026, 11, 9, 0, 5), store)
    assert not (wd / "final.mp4").exists() and not (wd / "keys").exists() and (wd / "video.json").exists()


def test_film_money_comes_first(store, steps, tmp_path):
    from sf.ledger import Ledger
    led = Ledger(tmp_path / "l.json", now=lambda: at(2026, 11, 20, 12))
    lv = store.new("long")
    store.mark(lv, "script", title="T")
    lv.status = "ready"
    store.save(lv)
    # enough for a Short, but not for a Short plus the next film's reserve
    led.spend_modal(24 - (producer.START_RESERVE["long"] + producer.START_RESERVE["short"] - 0.5), "x")
    assert "waiting" in producer.run_once(store, led) and steps == []
    led2 = Ledger(tmp_path / "l2.json", now=lambda: at(2026, 11, 20, 12))
    producer.run_once(store, led2)
    assert steps == [("short", "story")]


def test_llm_quota_exhausted_is_waiting_not_failure(store, rt, monkeypatch):
    from sf import llm

    def no_quota(store, v):
        raise llm.QuotaExhausted("cloudflare daily neuron budget exhausted")
    monkeypatch.setattr(producer, "STEP_FNS", {s: no_quota for s in STEPS})
    for _ in range(producer.MAX_FAILS + 1):
        out = producer.run_once(store, rt.ledger())
    v = store.all()[0]
    assert "waiting" in out and v.fails == 0 and v.status != "failed"


def test_waits_for_gemini_key_before_starting(store, steps, rt):
    from sf.config import Config
    rt.set(cfg=Config(gemini_key="", require_gemini=True, data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    out = producer.run_once(store, rt.ledger())
    assert steps == [] and "GEMINI_API_KEY" in out


def test_backoff_grows_and_caps():
    assert producer.backoff_s(1) == 120 and producer.backoff_s(3) == 480 and producer.backoff_s(20) == 3600


def test_two_drops_halt_new_videos(store, rt, monkeypatch, sent):
    def boom(store, v):
        raise RuntimeError("cut is broken")
    monkeypatch.setattr(producer, "STEP_FNS", {s: boom for s in STEPS})
    lv = store.new("long")
    store.mark(lv, "script", title="T")
    lv.status = "ready"
    store.save(lv)
    for _ in range(producer.MAX_FAILS * 2):
        producer.run_once(store, rt.ledger())
    dropped = [v for v in store.all() if v.status == "failed"]
    assert len(dropped) == 2
    out = producer.run_once(store, rt.ledger())
    assert "halted" in out and len([v for v in store.all() if v.kind == "short"]) == 2
    assert any("halt" in m.lower() for m in sent)


def test_voice_rereads_a_chunk_the_narrator_skipped(store, monkeypatch, rt):
    from types import SimpleNamespace as NS

    from sf import render_local, speech
    beats = [NS(chapter=1, words="One dog ran."), NS(chapter=2, words="Snow fell.")]
    monkeypatch.setattr(producer, "_script", lambda s, v: NS(narration="One dog ran. Snow fell.", beats=beats))
    reads, sent = [], []
    monkeypatch.setattr(speech, "synth", lambda t, models=speech.MODELS: reads.append((t, models)) or (b"RIFF", "m1"))
    monkeypatch.setattr(render_local, "upload_files", lambda vid, files: sent.append(sorted(files)))
    monkeypatch.setattr(speech, "heard_right", lambda wav, text: False)
    heard = iter([["one", "dog", "ran"], ["one", "dog", "ran"] + "you are a veteran audiobook narrator by the fireside".split() + ["snow", "fell"],
                  ["one", "dog", "ran", "snow", "fell"]])

    def narrate(vid, files, gaps, text):
        assert len(files) == len(gaps) == 2 and text == "One dog ran. Snow fell."
        return {"words": [{"word": w, "start": i, "end": i + 0.5} for i, w in enumerate(next(heard))], "seconds": 5.0}
    monkeypatch.setattr(render_local, "narrate", narrate)
    out = producer.step_voice(store, store.new("long"))
    # skipped words, then words that were never in the script: both get the chunk read again, by the same model
    assert [t for t, _ in reads] == ["One dog ran.", "Snow fell.", "Snow fell.", "Snow fell."]
    assert reads[1][1] == ("m1",) and reads[3][1] == ("m1",)
    assert len(sent[1]) == 1  # only the re-read chunk goes up again
    assert out["seconds"] == 5.0 and len(out["windows"]) == 2


def test_a_new_narrator_voice_reads_every_chunk_again(store, monkeypatch, rt):
    from types import SimpleNamespace as NS

    from sf import render_local, speech
    beats = [NS(chapter=1, words="One dog ran.")]
    monkeypatch.setattr(producer, "_script", lambda s, v: NS(narration="One dog ran.", beats=beats))
    reads = []
    monkeypatch.setattr(speech, "synth", lambda t, models=speech.MODELS: reads.append(t) or (b"RIFF", "m1"))
    monkeypatch.setattr(render_local, "upload_files", lambda vid, files: None)
    monkeypatch.setattr(render_local, "narrate", lambda *a: {"words": [{"word": w, "start": 0, "end": 1}
                                                                       for w in ("one", "dog", "ran")], "seconds": 1.0})
    v = store.new("long")
    producer.step_voice(store, v)
    producer.step_voice(store, v)
    assert len(reads) == 1  # the same voice keeps what it already read
    monkeypatch.setattr(speech, "VOICE", "Other")
    producer.step_voice(store, v)
    assert len(reads) == 2


def test_a_chunk_the_second_ear_clears_is_not_read_again(store, monkeypatch, rt):
    from types import SimpleNamespace as NS

    from sf import render_local, speech
    beats = [NS(chapter=1, words="One dog ran.")]
    monkeypatch.setattr(producer, "_script", lambda s, v: NS(narration="One dog ran.", beats=beats))
    reads, ears = [], []
    monkeypatch.setattr(speech, "synth", lambda t, models=speech.MODELS: reads.append(t) or (b"RIFF", "m1"))
    monkeypatch.setattr(speech, "heard_right", lambda wav, text: ears.append(text) or True)
    monkeypatch.setattr(render_local, "upload_files", lambda vid, files: None)
    monkeypatch.setattr(render_local, "narrate", lambda *a: {"words": [{"word": "dog", "start": 0, "end": 1}],
                                                            "seconds": 1.0})
    out = producer.step_voice(store, store.new("long"))
    assert reads == ["One dog ran."] and ears == ["One dog ran."] and out["seconds"] == 1.0


def test_out_of_quota_mid_reread_resumes_with_the_reread(store, monkeypatch, rt):
    from types import SimpleNamespace as NS

    from sf import render_local, speech
    beats = [NS(chapter=1, words="One dog ran.")]
    monkeypatch.setattr(producer, "_script", lambda s, v: NS(narration="One dog ran.", beats=beats))
    quota, events = [False], []

    def synth(t, models=speech.MODELS):
        if quota[0]:
            raise speech.QuotaExhausted("out")
        events.append("read")
        return b"RIFF", "m1"
    monkeypatch.setattr(speech, "synth", synth)
    monkeypatch.setattr(speech, "heard_right", lambda wav, text: False)
    monkeypatch.setattr(render_local, "upload_files", lambda vid, files: None)
    narrations = []

    def narrate(*a):
        narrations.append(1)
        events.append("check")
        quota[0] = len(narrations) == 1  # the first check fails and the quota runs out before the re-read
        words = ["dog"] if len(narrations) == 1 else ["one", "dog", "ran"]
        return {"words": [{"word": w, "start": 0, "end": 1} for w in words], "seconds": 1.0}
    monkeypatch.setattr(render_local, "narrate", narrate)
    v = store.new("long")
    with pytest.raises(speech.QuotaExhausted):
        producer.step_voice(store, v)
    quota[0] = False
    del events[:]
    producer.step_voice(store, v)
    assert events == ["read", "check"]  # the next run reads the chunk again first, not a wasted check of the old one


def test_voice_never_ships_a_reading_that_stays_wrong(store, monkeypatch, rt):
    from types import SimpleNamespace as NS

    from sf import render_local, speech
    beats = [NS(chapter=1, words="One dog ran.")]
    monkeypatch.setattr(producer, "_script", lambda s, v: NS(narration="One dog ran.", beats=beats))
    monkeypatch.setattr(speech, "synth", lambda t, models=speech.MODELS: (b"RIFF", "m1"))
    monkeypatch.setattr(speech, "heard_right", lambda wav, text: False)
    monkeypatch.setattr(render_local, "upload_files", lambda vid, files: None)
    monkeypatch.setattr(render_local, "narrate", lambda *a: {"words": [{"word": "dog", "start": 0, "end": 1}],
                                                            "seconds": 1.0})
    with pytest.raises(llm.LLMError):
        producer.step_voice(store, store.new("long"))
