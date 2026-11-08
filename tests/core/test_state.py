import pytest
from conftest import TOPIC

from studio.core.state import next_step


def test_resume_skips_done_steps(store):
    p = store.create("a-film", TOPIC)
    store.mark(p, "voice", seconds=9.0)
    assert next_step(store.get("a-film"), ["voice", "check", "upload"]) == "check"
    assert store.get("a-film").steps["voice"]["seconds"] == 9.0


def test_all_steps_done_returns_none(store):
    p = store.create("a-film", TOPIC)
    store.mark(p, "voice")
    assert next_step(p, ["voice"]) is None


def test_first_mark_starts_the_work(store):
    p = store.create("a-film", TOPIC)
    assert p.status == "draft"
    store.mark(p, "voice")
    assert store.get("a-film").status == "working"


@pytest.mark.parametrize("topic", [None, {}, {"why": "a hunch"}, {"score": 3}, {"score": "high", "why": "x"}, {"score": 3, "why": ""}])
def test_nothing_is_made_without_a_scored_topic(store, topic):
    """The owner's rule: topics come from data. No score and no reason means no video, whoever asks."""
    with pytest.raises(ValueError, match="scored"):
        store.create("a-film", topic)
    assert not store.exists("a-film")


def test_the_score_and_its_reason_stay_with_the_video(store):
    store.create("a-film", TOPIC)
    assert store.get("a-film").topic == TOPIC


@pytest.mark.parametrize("bad", ["../escape", "a/b", "A", "", "a b"])
def test_a_bad_id_never_reaches_the_disk(store, bad):
    with pytest.raises(ValueError):
        store.create(bad, TOPIC)
    with pytest.raises(ValueError):
        store.workdir(bad)
    assert not store.exists(bad)


def test_an_unknown_status_is_refused(store):
    p = store.create("a-film", TOPIC)
    p.status = "shipped"
    with pytest.raises(ValueError):
        store.save(p)


def test_productions_of_two_channels_stay_apart(rt):
    from conftest import write_channel

    from studio.core import channel as ch
    from studio.core.state import ProductionStore
    write_channel(rt.cfg().channels_dir, "one")
    write_channel(rt.cfg().channels_dir, "two")
    a, b = ProductionStore(ch.get("one")), ProductionStore(ch.get("two"))
    a.create("same-id", TOPIC, "A")
    b.create("same-id", TOPIC, "B")
    assert a.get("same-id").title == "A" and b.get("same-id").title == "B"
    assert len(a.all()) == 1 and a.workdir("same-id") != b.workdir("same-id")


def test_a_held_film_can_be_sent_back_to_work_from_the_step_it_stopped_at(store):
    p = store.create("a-film", {"score": 1, "why": "w"})
    store.mark(p, "evidence", facts=3)
    p.status, p.note, p.fails, p.retry_after = "held", "script: 64 problems", 3, "2026-11-08T12:00:00+00:00"
    store.save(p)
    store.retry(p)
    again = store.get("a-film")
    assert (again.status, again.note, again.fails, again.retry_after) == ("working", "", 0, "") and "evidence" in again.steps


def test_only_a_held_film_can_be_retried(store):
    import pytest
    p = store.create("a-film", {"score": 1, "why": "w"})
    p.status = "published"
    store.save(p)
    with pytest.raises(ValueError):
        store.retry(p)
