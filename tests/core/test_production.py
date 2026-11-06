import pytest

from studio.core.production import next_step


def test_resume_skips_done_steps(store):
    p = store.create("a-film")
    store.mark(p, "voice", seconds=9.0)
    assert next_step(store.get("a-film"), ["voice", "score", "picture"]) == "score"
    assert store.get("a-film").steps["voice"]["seconds"] == 9.0


def test_all_steps_done_returns_none(store):
    p = store.create("a-film")
    store.mark(p, "voice")
    assert next_step(p, ["voice"]) is None


def test_first_mark_starts_the_work(store):
    p = store.create("a-film")
    assert p.status == "draft"
    store.mark(p, "voice")
    assert store.get("a-film").status == "working"


@pytest.mark.parametrize("bad", ["../escape", "a/b", "A", "", "a b"])
def test_a_bad_id_never_reaches_the_disk(store, bad):
    with pytest.raises(ValueError):
        store.create(bad)
    with pytest.raises(ValueError):
        store.workdir(bad)
    assert not store.exists(bad)


def test_an_unknown_status_is_refused(store):
    p = store.create("a-film")
    p.status = "shipped"
    with pytest.raises(ValueError):
        store.save(p)


def test_productions_of_two_channels_stay_apart(rt):
    from conftest import write_channel

    from studio.core import channel as ch
    from studio.core.production import ProductionStore
    write_channel(rt.cfg().channels_dir, "one")
    write_channel(rt.cfg().channels_dir, "two")
    a, b = ProductionStore(ch.get("one")), ProductionStore(ch.get("two"))
    a.create("same-id", "A")
    b.create("same-id", "B")
    assert a.get("same-id").title == "A" and b.get("same-id").title == "B"
    assert len(a.all()) == 1 and a.workdir("same-id") != b.workdir("same-id")
