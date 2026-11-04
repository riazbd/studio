import pytest

from sf import timeline as tl


def whisper_words(n, step=0.5):
    return [{"word": f" w{i}", "start": i * step, "end": i * step + 0.4} for i in range(n)]


def test_frames_for():
    assert tl.frames_for(2.0) == 41
    assert tl.frames_for(3.2) == 53
    assert tl.frames_for(9) == 81
    for s in [0.1, 1.7, 2.55, 3.0, 4.4, 5.06, 7.5]:
        f = tl.frames_for(s)
        assert (f - 1) % 4 == 0 and 41 <= f <= 81


def test_clip_seconds():
    assert tl.clip_seconds(41) == pytest.approx(41 / 16)


def test_beat_windows_scale():
    words = whisper_words(10)
    win = tl.beat_windows(words, [4, 6], total=5.4)
    assert win[0] == (0.0, pytest.approx(words[4]["start"] - 0.05))
    assert win[1] == (pytest.approx(words[4]["start"] - 0.05), 5.4)


def test_beat_windows_scale_when_counts_differ():
    words = whisper_words(20)  # whisper heard 20 words, the plan has 10: index scales by 2
    win = tl.beat_windows(words, [5, 5], total=10.0)
    assert win[1][0] == pytest.approx(words[10]["start"] - 0.05)


def test_timeline_never_freezes_long():
    # 4.0 s window, 2.5 s clip: stretch 1.25 covers 3.125 s, then at most 0.3 s hold
    assert tl.stretch(2.5, 4.0) == pytest.approx(1.25)
    assert tl.frame_index(3.42, 2.5, 4.0) == int(2.5 * 32) - 1
    assert tl.frame_index(3.43, 2.5, 4.0) is None
    assert tl.frame_index(1.0, 2.5, 4.0) == int(1.0 / 1.25 * 32)
    assert tl.needs_longer(2.5, 4.0) and not tl.needs_longer(3.0, 4.0)


def test_short_window_no_slowdown():
    assert tl.stretch(3.0, 2.0) == 1.0 and tl.frame_index(0.5, 3.0, 2.0) == 16


def test_motion_frames_cover_window():
    for window in [1.5, 2.6, 3.9, 5.5, 6.5]:
        f = tl.motion_frames(window)
        assert not tl.needs_longer(tl.clip_seconds(f), window) or f == 81


def test_chunk_captions():
    words = [{"word": w, "start": i, "end": i + 0.9} for i, w in enumerate(
        " In 1924, a professor in Tokyo adopted a small puppy named Hachiko.".split(" ")[1:])]
    chunks = tl.chunk_captions(words)
    texts = [c[2] for c in chunks]
    assert texts[0] == "In 1924,"
    assert all(len(t.split()) <= 3 for t in texts)
    assert "a professor in" in texts and all(len(t) <= 16 or len(t.split()) == 1 for t in texts)
    assert texts[-1].endswith("Hachiko.")
    for a, b in zip(chunks, chunks[1:]):
        assert a[1] == b[0]  # no caption gaps between chunks


def test_pan_path_is_slow_and_smooth():
    path = tl.pan_path(5.0, "wide")
    assert len(path) == 150
    scales = [p[0] for p in path]
    assert all(1.0 <= s <= 1.15 for s in scales)
    steps = [abs(b[1] - a[1]) + abs(b[2] - a[2]) for a, b in zip(path, path[1:])]
    assert max(steps) < 0.002
    assert tl.pan_path(5.0, "close", seed=1) != tl.pan_path(5.0, "close", seed=2)


def test_beat_windows_align_words_when_whisper_drops_some():
    plan = ["In 1924, a professor", "adopted a puppy.", "And the next. And the next.", "Today a statue stands."]
    heard = "In 1924 a professor adopted a puppy and the next today a statue stands".split()
    words = [{"word": " " + w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate(heard)]
    win = tl.beat_windows(words, [len(tl.tokens(p)) for p in plan], total=9.0, beat_texts=plan)
    today = heard.index("today")
    assert win[3][0] == pytest.approx(words[today]["start"] - 0.05)
    assert win[1][0] == pytest.approx(words[heard.index("adopted")]["start"] - 0.05)
