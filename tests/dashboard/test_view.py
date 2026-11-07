from datetime import datetime, timezone

from conftest import TOPIC

from studio.core import jsonio, runtime
from studio.dashboard import view

NOW = datetime(2026, 11, 8, 8, 0, tzinfo=timezone.utc)  # 14:00 in Bangladesh


def _tick(slug, plan, at="2026-11-08T07:50:00+00:00"):
    jsonio.write(runtime.cfg().data_dir / "tick.json", {"last": {"at": at, "plans": {slug: plan}}})


def test_the_page_says_what_the_machine_is_doing_and_when_it_last_looked(store):
    _tick(store.channel.slug, "waiting: YouTube channels quota is used up for today")
    text = view.page(NOW)
    assert "কোটা" in text and "১৩:৫০" in text  # 07:50 UTC is 13:50 in Bangladesh


def test_a_tick_that_never_ran_is_said_plainly(store):
    assert "এখনো একবারও চেক হয়নি" in view.page(NOW)


def test_a_film_in_making_shows_every_step_with_what_each_finished_step_found(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    store.mark(p, "evidence", facts=41, sources=9)
    store.mark(p, "script", attempts=2, cut=1, title="Why <Ships> Avoid Suez")
    text = view.page(NOW)
    assert "Why &lt;Ships&gt; Avoid Suez" in text
    assert "৪১টা তথ্য" in text and "৯টা উৎস" in text
    assert text.count('class="step done"') == 2 and text.count('class="step now"') == 1


def test_a_failing_step_shows_the_error_and_when_it_tries_again(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    p.status, p.note, p.retry_after = "working", "voice failed: 429 Too Many Requests", "2026-11-08T08:30:00+00:00"
    store.save(p)
    text = view.page(NOW)
    assert "voice failed: 429" in text and "১৪:৩০" in text


def test_render_shows_how_much_of_the_film_is_drawn(store):
    p = store.create("suez-canal", TOPIC, "Suez Canal")
    for s in ("evidence", "script", "voice", "shots", "assets"):
        store.mark(p, s)
    wd = store.workdir(p)
    jsonio.write(wd / "shots.json", {"seconds": 300.0, "shots": []})  # 9024 frames: 6 chunks
    (wd / "render").mkdir()
    for n in (0, 1800):
        (wd / "render" / f"{n:07d}.mp4").write_bytes(b"x")
    (wd / "render" / "0003600.part.mp4").write_bytes(b"x")  # half drawn: does not count
    assert "৬ অংশের ২টা" in view.page(NOW)


def test_the_next_subjects_show_with_their_reason(store):
    jsonio.write(runtime.cfg().data_dir / "channels" / store.channel.slug / "topics.json",
                 {"at": "2026-11-08T08:00:00+00:00", "niche": "geography", "topics": [{"name": "Suez <Canal>", "angle": "why ships turn back", "score": 8.2, "why": "3 channels broke out"}], "explore": []})
    text = view.page(NOW)
    assert "Suez &lt;Canal&gt;" in text and "3 channels broke out" in text and "why ships turn back" in text


def test_subjects_already_made_are_not_listed_as_next(store):
    store.create("suez-canal", {**TOPIC, "name": "Suez Canal"}, "Suez Canal")
    jsonio.write(runtime.cfg().data_dir / "channels" / store.channel.slug / "topics.json",
                 {"at": "2026-11-08T08:00:00+00:00", "topics": [{"name": "Suez Canal", "score": 8, "why": "w"}, {"name": "Panama Canal", "score": 7, "why": "w"}]})
    nxt = view.page(NOW).split("পরের বিষয়")[1]
    assert "Panama Canal" in nxt and "Suez Canal" not in nxt


def test_the_free_credit_left_is_shown(store):
    text = view.page(NOW)
    assert "Modal" in text and "Cloudflare" in text
