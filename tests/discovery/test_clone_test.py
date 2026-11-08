from datetime import datetime, timedelta, timezone

import pytest
from conftest import write_channel

from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.discovery import clone_test
from studio.providers import youtube_public

NOW = datetime(2026, 11, 7, tzinfo=timezone.utc)


def ch_stat(median, titles=("Why this place is empty", "How a river moved a border", "The map nobody draws"), cid="c"):
    return {"channel_id": cid, "median_views": median, "titles": list(titles)}


def test_it_counts_the_unwatched_and_the_ones_who_got_out():
    got = clone_test.measure([ch_stat(20, cid=f"c{i}") for i in range(30)] + [ch_stat(5000, cid=f"d{i}") for i in range(10)])
    assert got["channels"] == 40 and got["under_100"] == 0.75 and got["escaped"] == 0.25


def test_the_top_tenth_is_measured_on_its_own():
    got = clone_test.measure([ch_stat(10 * i, cid=f"c{i}") for i in range(1, 101)])
    assert got["top_tenth_median"] == 955


def test_the_same_title_opening_across_many_channels_is_a_template():
    copy = ("These 5 Places Are Secret", "These 7 Places Are Hidden", "These 9 Places Are Lost")
    got = clone_test.measure([ch_stat(500, copy, cid=f"c{i}") for i in range(8)] + [ch_stat(500, cid=f"d{i}", titles=(f"Unique title number {i}", f"Another story {i}")) for i in range(2)])
    assert got["templated"] == 0.8


def row(name, escaped, control=False, channels=100):
    return {"name": name, "escaped": escaped, "control": control, "channels": channels}


NOVEMBER = [row("geography", 0.055, channels=200), row("economics", 0.09, channels=332), row("physics", 0.036, channels=221),
            row("sleep (control)", 0.011, control=True, channels=272), row("listicles (control)", 0.111, control=True, channels=199)]


def test_a_niche_must_clearly_beat_the_clone_filled_floor_not_the_best_of_the_rejected_niches():
    """The first real run: listicles turned out to let 11% of new channels out, so beating every control chose nothing."""
    assert clone_test.choose(NOVEMBER)["name"] == "economics"


def test_the_highest_escape_rate_wins_among_those_that_pass():
    rows = [row("a", 0.10, channels=300), row("b", 0.20, channels=300), row("clones", 0.01, control=True, channels=300)]
    assert clone_test.choose(rows)["name"] == "b"


def test_a_lead_over_the_floor_within_noise_is_not_a_pass():
    assert clone_test.choose([row("a", 0.03, channels=60), row("clones", 0.01, control=True, channels=60)]) is None


def test_no_niche_above_the_floor_means_no_choice():
    assert clone_test.choose([row("a", 0.05), row("clones", 0.10, control=True)]) is None


def test_a_saved_result_is_judged_again_by_the_current_rule():
    assert clone_test.verdict({"chosen": None, "rows": NOVEMBER}) == "economics"
    assert clone_test.verdict({"chosen": "geography"}) == "geography"  # an old file with no rows keeps its answer


def test_without_a_control_there_is_no_verdict():
    assert clone_test.choose([row("a", 0.50)]) is None


def test_a_niche_with_too_few_channels_cannot_pass():
    assert clone_test.choose([row("a", 0.50, channels=5), row("clones", 0.01, control=True)]) is None


def test_channels_in_another_language_are_left_out(monkeypatch):
    young = {"id": "young", "created": NOW - timedelta(days=100), "uploads": "u1"}
    other = {"id": "other", "created": NOW - timedelta(days=100), "uploads": "u2"}
    monkeypatch.setattr(youtube_public, "channels", lambda ids: [young, other])
    vids = {"u1": [video(c, 50, 5, title="Why this map matters") for c in "abc"], "u2": [video(c, 50, 5, title="\u09ae\u09be\u09a8\u099a\u09bf\u09a4\u09cd\u09b0 \u0995\u09c7\u09a8") for c in "def"]}
    monkeypatch.setattr(youtube_public, "recent_uploads", lambda pl: vids[pl])
    assert [c["channel_id"] for c in clone_test.sample(["young", "other"], NOW)] == ["young"]


def video(vid, views, days_old, minutes=8, title="A title"):
    return {"id": vid, "views": views, "published": NOW - timedelta(days=days_old), "seconds": minutes * 60, "title": title}


def test_only_channels_born_this_year_and_still_active_are_sampled(monkeypatch):
    young = {"id": "young", "created": NOW - timedelta(days=100), "uploads": "u1"}
    old = {"id": "old", "created": NOW - timedelta(days=800), "uploads": "u2"}
    idle = {"id": "idle", "created": NOW - timedelta(days=200), "uploads": "u3"}
    monkeypatch.setattr(youtube_public, "channels", lambda ids: [young, old, idle])
    vids = {"u1": [video("a", 50, 5), video("b", 70, 20), video("c", 90, 40)],
            "u3": [video("d", 50, 200), video("e", 70, 210), video("f", 90, 220)]}
    monkeypatch.setattr(youtube_public, "recent_uploads", lambda pl: vids.get(pl, []))
    got = clone_test.sample(["young", "old", "idle"], NOW)
    assert [c["channel_id"] for c in got] == ["young"] and got[0]["median_views"] == 70


def test_shorts_do_not_count_towards_a_channels_median(monkeypatch):
    young = {"id": "young", "created": NOW - timedelta(days=100), "uploads": "u1"}
    monkeypatch.setattr(youtube_public, "channels", lambda ids: [young])
    monkeypatch.setattr(youtube_public, "recent_uploads", lambda pl: [video(f"s{i}", 90000, 5, minutes=0.5) for i in range(9)] + [video("a", 10, 5), video("b", 20, 6), video("c", 30, 7)])
    assert clone_test.sample(["young"], NOW)[0]["median_views"] == 20


def test_a_run_saves_what_it_found_with_its_date(rt, monkeypatch):
    write_channel(rt.cfg().channels_dir, "one")
    monkeypatch.setattr(youtube_public, "search_channels", lambda q, after: {"c1"})
    monkeypatch.setattr(clone_test, "sample", lambda ids, now: [ch_stat(800, cid=f"c{i}") for i in range(30)])
    candidates = [channels.Niche("maps", ("why this place", "map explained")), channels.Niche("clones", ("x",), control=True)]
    out = clone_test.run(candidates, NOW)
    assert [r["name"] for r in out["rows"]] == ["maps", "clones"] and out["rows"][1]["control"] is True
    saved = jsonio.read(runtime.cfg().data_dir / "discovery" / "clone_test-2026-11.json", None)
    assert saved["rows"][0]["name"] == "maps" and "titles" not in str(saved)


@pytest.mark.parametrize("age,kept", [(29, True), (31, False)])
def test_other_peoples_numbers_are_gone_after_thirty_days(rt, age, kept):
    p = runtime.cfg().data_dir / "discovery" / "clone_test-2026-10.json"
    jsonio.write(p, {"at": (NOW - timedelta(days=age)).isoformat()})
    clone_test.purge(NOW)
    assert p.exists() is kept


def test_one_channel_failing_does_not_lose_the_others(monkeypatch):
    a = {"id": "a", "created": NOW - timedelta(days=100), "uploads": "bad"}
    b = {"id": "b", "created": NOW - timedelta(days=100), "uploads": "good"}
    monkeypatch.setattr(youtube_public, "channels", lambda ids: [a, b])

    def uploads(pl):
        if pl == "bad":
            raise youtube_public.PublicDataError("network")
        return [video("x", 10, 5), video("y", 20, 6), video("z", 30, 7)]
    monkeypatch.setattr(youtube_public, "recent_uploads", uploads)
    assert [c["channel_id"] for c in clone_test.sample(["a", "b"], NOW)] == ["b"]


def test_searches_already_paid_for_are_not_repeated_after_a_crash(rt, monkeypatch):
    calls = []
    monkeypatch.setattr(youtube_public, "search_channels", lambda q, after: calls.append(q) or {"c1"})

    def boom(ids, now):
        raise RuntimeError("crash after the searches")
    monkeypatch.setattr(clone_test, "sample", boom)
    candidates = [channels.Niche("maps", ("one", "two"))]
    with pytest.raises(RuntimeError):
        clone_test.run(candidates, NOW)
    monkeypatch.setattr(clone_test, "sample", lambda ids, now: [])
    clone_test.run(candidates, NOW)
    assert calls == ["one", "two"]


def test_the_list_of_channels_is_gone_once_the_run_finishes(rt, monkeypatch):
    monkeypatch.setattr(youtube_public, "search_channels", lambda q, after: {"c1"})
    monkeypatch.setattr(clone_test, "sample", lambda ids, now: [])
    clone_test.run([channels.Niche("maps", ("one",))], NOW)
    assert sorted(p.name for p in (runtime.cfg().data_dir / "discovery").glob("*")) == ["clone_test-2026-11.json"]
