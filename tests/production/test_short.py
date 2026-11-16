import json
import subprocess

import imageio_ffmpeg
from conftest import TOPIC

from studio.core import jsonio
from studio.production import short
from studio.providers import youtube

FF = imageio_ffmpeg.get_ffmpeg_exe()


def _script(sentences):
    return {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": s, "sources": []} for s in sentences]}]}


def _words(sentences, every=0.5):
    out, t = [], 0.0
    for s in sentences:
        for w in s.split():
            out.append({"word": " " + w, "start": t, "end": t + every * .9})
            t += every
    return out


def test_the_short_is_the_films_opening_ending_on_a_whole_sentence_under_a_minute():
    said = ["one two three four five six seven eight nine ten."] * 14  # 5 s a sentence
    a, b = short.window(_script(said), _words(said), 70.0)
    assert a == 0 and 50 <= b <= short.LONGEST + short.TAIL
    assert abs((b - short.TAIL) % 5 - 4.95) < 0.2 or (b - short.TAIL) % 5 < 0.2  # at a sentence's end


def test_captions_come_in_a_few_words_at_a_time_each_timed_to_its_words():
    said = ["The pound fell, and the bank lost a fortune that morning."]
    cues = short.cues(_words(said), 0, 30)
    assert all(1 <= len(c[2].split()) <= short.CAPTION_WORDS for c in cues)
    assert " ".join(c[2] for c in cues) == said[0]
    assert all(a < b for a, b, _ in cues) and cues[0][0] == 0


def _film(path, seconds=12):
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s=1920x1080:r=30:d={seconds}", "-f", "lavfi",
                    "-i", f"sine=f=440:d={seconds}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)


def _probe(path):
    out = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True).stderr
    return out


def test_a_short_is_drawn_upright_with_its_title_and_captions(tmp_path):
    _film(tmp_path / "final.mp4")
    said = ["How a small bank broke the pound in one day.", "Nobody saw it coming."]
    out = short.make(tmp_path, "Why the Pound Fell Overnight", _words(said), 0, 8)
    info = _probe(out)
    assert "1080x1920" in info and "Audio" in info
    assert "Duration: 00:00:08" in info or "Duration: 00:00:07.9" in info


def test_the_short_goes_up_private_linking_the_full_film_and_never_stops_the_film(store, monkeypatch):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    _film(wd / "final.mp4")
    said = ["How a small bank broke the pound in one day.", "Nobody saw it coming."]
    jsonio.write(wd / "script.json", _script(said))
    (wd / "audio").mkdir()
    jsonio.write(wd / "audio" / "words.json", {"words": _words(said), "seconds": 10.0})
    store.mark(p, "package", title="Why the Pound Fell Overnight", description="Summary.\n\nmore", tags=["pound"])
    store.mark(p, "upload", video_id="LONG1", at="2026-11-14T00:00:00+00:00", extras={})
    sent = []
    monkeypatch.setattr(youtube, "upload", lambda ch, path, meta: sent.append((path.name, meta)) or "SHORT1")
    got = short.run(store, p)
    assert got["video_id"] == "SHORT1" and p.steps["short"]["video_id"] == "SHORT1"
    name, meta = sent[0]
    assert "https://youtu.be/LONG1" in meta["description"].split("\n")[0] and "#Shorts" in meta["description"]
    assert short.run(store, p)["video_id"] == "SHORT1" and len(sent) == 1  # never uploaded twice
    (wd / "final.mp4").unlink()
    p.steps.pop("short")
    assert short.run(store, p)["video_id"] is None  # no film to cut: the long one still goes on


def test_the_short_goes_public_with_its_film(store, monkeypatch):
    from studio.providers import notify
    from studio.publishing import approval
    p = store.create("a-film", TOPIC, "T")
    store.mark(p, "upload", video_id="LONG1", at="2026-11-14T00:00:00+00:00", extras={"thumb": "done", "captions": "done", "playlist": "done"})
    store.mark(p, "short", video_id="SHORT1")
    p.status = "ready"
    store.save(p)
    public = []
    monkeypatch.setattr(youtube, "make_public", lambda ch, vid: public.append(vid))
    monkeypatch.setattr(notify, "send", lambda m: None)
    approval.approve(store, p)
    assert public == ["SHORT1", "LONG1"]
    json.dumps(p.steps)


SAID = [f"Sentence {i} says one two three four five six seven eight." for i in range(60)]  # 11 words: 5.5 s a sentence, 330 s


def _long_film(store, monkeypatch, picks):
    from studio.providers import llm
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(b"film")  # make() is replaced: the file need only be there
    jsonio.write(wd / "script.json", _script(SAID))
    (wd / "audio").mkdir()
    jsonio.write(wd / "audio" / "words.json", {"words": _words(SAID), "seconds": 330.0})
    store.mark(p, "package", title="Why the Buffets Went", description="Summary.", tags=[])
    store.mark(p, "upload", video_id="LONG1", at="2026-11-14T00:00:00+00:00", extras={})
    asked = []
    monkeypatch.setattr(llm, "complete", lambda prompt, **k: asked.append(prompt) or picks)
    monkeypatch.setattr(short, "make", lambda wd, title, words, a, b: [(wd / "short.mp4").write_bytes(b"v"), wd / "short.mp4"][1])
    return p, wd, asked


def test_three_shorts_the_opening_and_two_moments_that_stand_alone(store, monkeypatch):
    """The owner, 16 Nov 2026: one Short a film is too few. Two more are moments from inside the film, each a whole story
    under a minute with its own title, chosen by a model and cut by code on whole sentences."""
    picks = {"moments": [{"from": 20, "to": 28, "title": "The Rent Nobody Saw Coming"}, {"from": 40, "to": 70, "title": "Who Paid for the Food"}]}
    p, wd, asked = _long_film(store, monkeypatch, picks)
    sent = []
    monkeypatch.setattr(youtube, "upload", lambda ch, path, meta: sent.append(meta) or f"S{len(sent)}")
    got = short.run(store, p)
    assert [v["video_id"] for v in got["videos"]] == ["S1", "S2", "S3"] and got["video_id"] == "S1"
    assert [m["title"] for m in sent] == ["Why the Buffets Went", "The Rent Nobody Saw Coming", "Who Paid for the Food"]
    starts = [v["start"] for v in got["videos"]]
    assert starts[0] == 0 and abs(starts[1] - 110) < 0.6 and abs(starts[2] - 220) < 0.6
    assert all(v["end"] - v["start"] <= short.LONGEST + short.TAIL for v in got["videos"])
    assert all("https://youtu.be/LONG1" in m["description"] for m in sent)
    assert short.run(store, p)["videos"] == got["videos"] and len(sent) == 3 and len(asked) == 1  # nothing twice


def test_with_no_model_the_moments_are_chapter_openings(store, monkeypatch):
    from studio.core.errors import LLMError
    p, wd, asked = _long_film(store, monkeypatch, {})
    script = {"title": "T", "chapters": [{"title": c, "sentences": [{"text": s, "sources": []} for s in SAID[i * 20:(i + 1) * 20]]} for i, c in enumerate("ABC")]}
    jsonio.write(wd / "script.json", script)

    def down(prompt, **k):
        raise LLMError("down")
    monkeypatch.setattr(short.llm, "complete", down)
    monkeypatch.setattr(youtube, "upload", lambda ch, path, meta: "S")
    got = short.run(store, p)
    assert [round(v["start"]) for v in got["videos"]] == [0, 110, 220]


def test_a_moment_too_short_or_overlapping_another_is_left_out(store, monkeypatch):
    picks = {"moments": [{"from": 2, "to": 6, "title": "Overlaps the opening"}, {"from": 30, "to": 31, "title": "Too short"}, {"from": 40, "to": 50, "title": "Fine"}]}
    p, wd, asked = _long_film(store, monkeypatch, picks)
    monkeypatch.setattr(youtube, "upload", lambda ch, path, meta: "S")
    got = short.run(store, p)
    assert [v["title"] for v in got["videos"]] == ["Why the Buffets Went", "Fine"]


def test_the_later_shorts_go_public_one_a_day_after_their_film(store, monkeypatch):
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone

    from studio.core.state import ProductionStore
    from studio.pipeline import housekeeping
    ch = replace(store.channel, auto_publish=True)
    st = ProductionStore(ch)
    p = st.create("a-film", TOPIC, "T")
    st.mark(p, "short", video_id="S1", videos=[{"video_id": "S1"}, {"video_id": "S2"}, {"video_id": "S3"}])
    p.status = "published"
    st.mark(p, "publish", at="2026-11-16T15:00:00+00:00")
    public = []
    monkeypatch.setattr(youtube, "make_public", lambda c, vid: public.append(vid))
    day = datetime(2026, 11, 16, housekeeping.SHORT_HOUR, tzinfo=timezone.utc)
    assert housekeeping.shorts(ch, day - timedelta(hours=1)) == "not yet"
    assert housekeeping.shorts(ch, day) == "public S2" and housekeeping.shorts(ch, day + timedelta(hours=2)) == "not yet"
    assert housekeeping.shorts(ch, day + timedelta(days=1)) == "public S3"
    assert housekeeping.shorts(ch, day + timedelta(days=2)) == "none waiting" and public == ["S2", "S3"]


def test_a_rejected_film_takes_all_its_shorts_with_it(store, monkeypatch):
    from studio.providers import notify
    from studio.publishing import approval
    p = store.create("a-film", TOPIC, "T")
    store.mark(p, "upload", video_id="LONG1", at="2026-11-14T00:00:00+00:00", extras={})
    store.mark(p, "short", video_id="S1", videos=[{"video_id": "S1"}, {"video_id": "S2"}])
    p.status = "ready"
    store.save(p)
    gone = []
    monkeypatch.setattr(youtube, "delete", lambda ch, vid: gone.append(vid))
    monkeypatch.setattr(notify, "send", lambda m: None)
    approval.reject(store, p, "no")
    assert sorted(gone) == ["LONG1", "S1", "S2"]
