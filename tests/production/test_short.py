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
