"""A finished film lives on YouTube only, not on the server's disk (the owner, 11 November 2026) and not in Drive (16
November 2026). Nothing about keeping it may ever stop the film."""
from conftest import TOPIC

from studio.pipeline import steps
from studio.providers import drive
from studio.publishing import keep


def _made(store):
    p = store.create("a-film", TOPIC, "A film")
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(b"film")
    (wd / "render").mkdir()
    (wd / "render" / "0000000.mp4").write_bytes(b"part")
    (wd / "assets" / "clip3").mkdir(parents=True)
    (wd / "assets" / "clip3" / "f.jpg").write_bytes(b"still")
    (wd / "assets" / "picture_1.jpg").write_bytes(b"photo")
    (wd / "audio").mkdir()
    (wd / "audio" / "voice.wav").write_bytes(b"voice")
    (wd / "thumb.jpg").write_bytes(b"thumb")
    (wd / "script.json").write_text("{}")
    (wd / "reel.html").write_text("page")
    (wd / "shots.json").write_text("{}")
    return p, wd


def test_a_film_youtube_has_leaves_the_server_and_never_goes_to_drive(store, monkeypatch):
    p, wd = _made(store)
    monkeypatch.setattr(drive, "save", lambda f, name: (_ for _ in ()).throw(AssertionError("sent to Drive")))
    out = keep.run(store, p)
    assert out["drive"] is None and "only home" in out["why"]
    assert not (wd / "final.mp4").exists() and not (wd / "render").exists() and not (wd / "assets" / "clip3").exists()
    # the owner, 14 Nov 2026: nothing bulky stays on the server; what an appeal needs is the script, sources and record
    assert not any((wd / f).exists() for f in ("audio", "assets", "reel.html", "shots.json"))
    assert all((wd / f).exists() for f in ("thumb.jpg", "script.json", "state.json"))


def test_the_film_is_kept_once_youtube_has_made_it():
    order = steps.get("explainer").order
    assert order[-1] == "keep" and order.index("keep") > order.index("hd")


def test_drive_says_not_signed_in_without_its_token(rt, tmp_path):
    import pytest
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x")
    with pytest.raises(drive.NotSignedIn):
        drive.save(f, "x.mp4")


def test_drive_puts_every_film_in_one_studio_folder(rt, tmp_path, monkeypatch):
    calls = {"folders": 0, "files": []}

    class Req:
        def __init__(self, v):
            self.v = v

        def execute(self):
            return self.v

    class Files:
        def list(self, **k):
            return Req({"files": []})

        def create(self, body, fields, media_body=None):
            if body.get("mimeType") == drive.FOLDER:
                calls["folders"] += 1
                return Req({"id": "folder1"})
            calls["files"].append(body)
            return Req({"id": "file1", "webViewLink": "https://drive/file1"})

    class Service:
        def files(self):
            return Files()
    monkeypatch.setattr(drive, "_service", lambda: Service())
    monkeypatch.setattr(drive, "_media", lambda f: None)
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x")
    assert drive.save(f, "One.mp4") == {"id": "file1", "link": "https://drive/file1"}
    drive.save(f, "Two.mp4")
    assert calls["folders"] == 1 and [b["parents"] for b in calls["files"]] == [["folder1"], ["folder1"]]
