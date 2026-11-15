"""What viewers did with each published film (15 Nov 2026; the owner: "use audience retention as a real feedback
mechanism ... never fabricate analytics"). YouTube Analytics gives a film's retention curve; the steepest drops are tied
to the words the narrator was saying then (the film's own captions), and the lesson is kept beside the film for the
next film's director. A film with too few views has no curve and teaches nothing."""
from datetime import datetime, timedelta, timezone

from studio.core import jsonio
from studio.learning import retention
from studio.production import direction
from studio.providers import youtube

SRT = """1
00:00:00,000 --> 00:00:04,000
On 13 January 2025 the dollar index peaked.

2
00:00:04,000 --> 00:00:09,000
The U.S. dollar faced pressure for a multitude of reasons.

3
00:00:09,000 --> 00:01:40,000
Long ago, Abraham Lincoln created Demand Notes.
"""
CURVE = [(0.01, 1.0, 0.34), (0.02, 0.84, 0.36), (0.03, 0.74, 0.37), (0.04, 0.72, 0.4)] + [(round(0.05 + i * 0.01, 2), 0.7 - i * 0.005, 0.45) for i in range(96)]


def test_the_lesson_names_where_viewers_left_and_what_was_being_said():
    got = retention.lesson({"views": 41, "avg_percent": 31.3, "curve": CURVE}, 100.0, retention.captions(SRT))
    assert "57% of viewers were still watching at 0:30" in got["text"] and "31%" in got["text"]
    assert got["drops"][0]["said"].startswith("On 13 January 2025") and got["drops"][0]["at"] < 4


def test_a_film_with_no_curve_teaches_nothing():
    assert retention.lesson({"views": 1, "avg_percent": 30, "curve": []}, 100.0, []) is None


def test_published_films_are_measured_once_a_day_after_two_days(store, monkeypatch):
    from conftest import TOPIC
    now = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)
    p = store.create("a-film", TOPIC, "T")
    p.status = "published"
    store.mark(p, "upload", video_id="vid1", at=(now - timedelta(days=3)).isoformat())
    store.mark(p, "publish", at=(now - timedelta(days=3)).isoformat())
    (store.workdir(p) / "captions.srt").write_text(SRT, encoding="utf-8")
    store.mark(p, "voice", seconds=100.0, words=10, chunks=1)
    asked = []
    monkeypatch.setattr(youtube, "retention", lambda ch, vid, start, end: asked.append(vid) or {"views": 41, "avg_seconds": 250, "avg_percent": 31.3, "curve": CURVE})
    retention.refresh(store, now)
    retention.refresh(store, now + timedelta(hours=3))
    kept = jsonio.read(store.workdir(p) / "retention.json", {})
    assert asked == ["vid1"] and kept["lesson"]["text"] and kept["views"] == 41


def test_the_next_films_director_reads_what_viewers_did(store):
    from conftest import TOPIC
    first, second = store.create("first", TOPIC, "A"), store.create("second", TOPIC, "B")
    jsonio.write(store.workdir(first) / "direction.json", {"look": "Old maps.", "grade": "warm", "motifs": []})
    jsonio.write(store.workdir(first) / "retention.json", {"lesson": {"text": "Viewers left fastest at 0:02, while hearing: pressure for a multitude of reasons."}})
    past = direction.past(store, second)
    assert "multitude of reasons" in direction._past(past)
