"""The critic (15 Nov 2026; the owner: "do not declare a film production-ready merely because rendering completed"). After
the render, a model looks at a contact sheet of the finished film, every few seconds from first to last, and says what
a viewer would: a slideshow, repeated pictures, pictures that have nothing to do with the words, broken frames. It never
stops the film (the owner, 11 Nov 2026: nothing after a step refuses it); what it says reaches the owner and the next
film's director."""
import shutil
import subprocess

import pytest

from studio.core import jsonio
from studio.core.errors import QuotaExhausted
from studio.production import critic, direction
from studio.providers import llm

VERDICT = {"slideshow": 2, "repetitive": ["the same map at 1:10 and 4:20"], "irrelevant": [], "technical": ["text cut off at 3:05"],
           "verdict": "Mostly real photographs; two cards too many.", "next_time": "Open on a photograph, not a chart."}


@pytest.fixture
def film(store, tmp_path):
    from conftest import TOPIC
    p = store.create("a-film", TOPIC, "T")
    ff = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10", "-t", "30", str(store.workdir(p) / "final.mp4")], check=True)
    return p


def test_the_critic_looks_at_the_whole_finished_film_and_keeps_what_it_saw(store, film, monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: seen.append(k.get("image_paths")) or VERDICT)
    got = critic.run(store, film)
    sheets = seen[0]
    assert sheets and all(p.exists() for p in sheets) and got["slideshow"] == 2
    assert jsonio.read(store.workdir(film) / "critique.json", {})["next_time"] == "Open on a photograph, not a chart."


def test_the_critic_never_stops_a_film(store, film, monkeypatch):
    def spent(prompt, **k):
        raise QuotaExhausted("gemini")
    monkeypatch.setattr(llm, "complete", spent)
    assert critic.run(store, film)["skipped"]
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: "not json")
    assert critic.run(store, film)["skipped"]


def test_the_next_films_director_hears_what_the_critic_said(store, monkeypatch):
    from conftest import TOPIC
    first, second = store.create("first", TOPIC, "A"), store.create("second", TOPIC, "B")
    jsonio.write(store.workdir(first) / "direction.json", {"look": "Old maps.", "grade": "warm", "motifs": []})
    jsonio.write(store.workdir(first) / "critique.json", VERDICT)
    past = direction.past(store, second)
    assert past[0]["critique"] == "Open on a photograph, not a chart." and "Open on a photograph" in direction._past(past)


HEARD = {"opening": 4, "clarity": 4, "voice": 5, "sound": 3, "engagement": 4, "notes": ["the music sits a little high under the opening"],
         "next_time": "Let the first question land before the music rises."}


def test_the_critic_also_listens_to_the_opening_voice_music_and_story(store, film, monkeypatch):
    """The owner, 16 Nov 2026: the critic must evaluate "opening strength, narrative clarity ... voice performance, sound
    design ... overall viewing experience" from the real rendered film, not only its frames."""
    import json
    wd = store.workdir(film)
    ff = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=10", "-f", "lavfi", "-i", "sine=f=220",
                    "-t", "30", "-shortest", str(wd / "final.mp4")], check=True)
    sent = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: VERDICT)
    monkeypatch.setattr(llm, "generate", lambda body, accept, models=None: sent.append(body) or accept(json.dumps(HEARD)))
    got = critic.run(store, film)
    parts = sent[0]["contents"][0]["parts"]
    assert parts[0]["inline_data"]["mime_type"] == "audio/mpeg" and got["heard"]["voice"] == 5
    assert jsonio.read(wd / "critique.json", {})["heard"]["next_time"].startswith("Let the first question")


def test_a_film_without_sound_is_still_judged_by_its_frames(store, film, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: VERDICT)
    got = critic.run(store, film)
    assert got["slideshow"] == 2 and got.get("heard") in (None, {})


def test_the_next_director_hears_what_the_critic_heard_too(store, monkeypatch):
    from conftest import TOPIC
    a = store.create("a-old", TOPIC, "Old")
    jsonio.write(store.workdir(a) / "direction.json", {"look": "x", "grade": "warm", "motifs": []})
    jsonio.write(store.workdir(a) / "critique.json", {**VERDICT, "heard": HEARD})
    b = store.create("b-new", TOPIC, "New")
    got = direction.past(store, b)
    assert "Open on a photograph" in got[0]["critique"] and "Let the first question land" in got[0]["critique"]
