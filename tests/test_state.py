from sf.state import STEPS, VideoStore, next_step


def test_resume_skips_done_steps(tmp_path):
    store = VideoStore(tmp_path)
    v = store.new("short")
    for s in ["story", "script", "cast"]:
        store.mark(v, s, ok=True)
    store.mark(v, "keys", files=["b01.png"])
    assert next_step(v) == "motion"
    again = VideoStore(tmp_path).get(v.id)
    assert next_step(again) == "motion"
    assert again.steps["keys"]["files"] == ["b01.png"]


def test_new_video_starts_at_story(tmp_path):
    v = VideoStore(tmp_path).new("long")
    assert v.kind == "long" and next_step(v) == STEPS[0]


def test_all_steps_done_returns_none(tmp_path):
    store = VideoStore(tmp_path)
    v = store.new("short")
    for s in STEPS:
        store.mark(v, s)
    assert next_step(v) is None
    assert [x.id for x in store.all()] == [v.id]
