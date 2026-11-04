import httplib2
import pytest
from googleapiclient.errors import HttpError
from PIL import Image

from sf import meta, telegram, thumb, youtube
from sf.config import Config
from sf.script import Beat, Script
from sf.state import VideoStore


@pytest.fixture
def sent(monkeypatch):
    msgs = []
    monkeypatch.setattr(telegram, "send", lambda text: msgs.append(text))
    return msgs


class FakeRequest:
    def __init__(self, fail_status=None):
        self.fail_status = fail_status

    def next_chunk(self, num_retries=0):
        if self.fail_status:
            raise HttpError(httplib2.Response({"status": self.fail_status}), b'{"error": "boom"}')
        return None, {"id": "VID123"}

    def execute(self):
        return {}


class FakeService:
    def __init__(self, fail_status=None):
        self.fail_status = fail_status
        self.bodies = []

    def videos(self):
        return self

    def thumbnails(self):
        return self

    def insert(self, part, body, media_body):
        self.bodies.append(body)
        return FakeRequest(self.fail_status)

    def set(self, videoId, media_body):
        return FakeRequest()


def ready_video(tmp_path, title="The Dog Who Waited"):
    store = VideoStore(tmp_path / "videos")
    v = store.new("short")
    (store.workdir(v) / "final.mp4").write_bytes(b"\0" * 100)
    store.mark(v, "meta", title=title, description="d", tags=["anime"])
    v.status = "ready"
    store.save(v)
    return store, v


def test_upload_failure_keeps_ready(tmp_path, sent, monkeypatch):
    store, v = ready_video(tmp_path)
    monkeypatch.setattr(youtube, "_service", lambda: FakeService(fail_status=500))
    monkeypatch.setattr(youtube.time, "sleep", lambda s: None)
    assert youtube.publish(store, v) is False
    again = store.get(v.id)
    assert again.status == "ready" and "upload" not in again.steps
    assert len(sent) == 1 and "fail" in sent[0].lower()
    youtube.publish(store, again)  # a second failure doesn't spam
    assert len(sent) == 1


def test_unaudited_private_note(tmp_path, sent, rt, monkeypatch):
    rt.set(cfg=Config(audited=False, data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda: svc)
    store, v = ready_video(tmp_path)
    assert youtube.publish(store, v) is True
    body = svc.bodies[0]
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["containsSyntheticMedia"] is True and body["status"]["selfDeclaredMadeForKids"] is False
    assert store.get(v.id).status == "published" and store.get(v.id).steps["upload"]["video_id"] == "VID123"
    assert "studio.youtube.com/video/VID123" in sent[0]


def test_audited_uploads_public(tmp_path, sent, rt, monkeypatch):
    rt.set(cfg=Config(audited=True, data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda: svc)
    store, v = ready_video(tmp_path)
    youtube.publish(store, v)
    assert svc.bodies[0]["status"]["privacyStatus"] == "public"
    assert "youtu.be/VID123" in sent[0]


def test_title_length():
    t = meta.clip_title("The Dog Who Waited Ten Years at Shibuya Station Every Single Evening for His Owner")
    assert len(t) <= 70 and not t.endswith(" ") and "Owner" not in t
    assert meta.clip_title("Short title") == "Short title"


def _script(kind="short", teaser_of=None):
    b = Beat(id="b01", words="w", cast=[], image="i", motion="m")
    return Script(title="Hachiko", kind=kind, narration="n", cast={}, beats=[b], teaser_of=teaser_of,
                  chapters=["The Puppy", "The Wait"] if kind == "long" else [])


def test_meta_shorts_and_teaser(fake_llm):
    fake_llm(meta={"title": "This Dog Waited 10 Years For His Owner", "description": "A true story.",
                   "tags": ["hachiko", "anime"], "thumb_words": "HE NEVER CAME"})
    m = meta.write(_script(teaser_of="v1"), "short")
    assert "#shorts" in m["description"] and "shorts" in m["tags"]
    assert "Full story on the channel" in m["description"]
    assert len(m["title"]) <= 70


def test_meta_long_has_chapters(fake_llm):
    fake_llm(meta={"title": "Hachiko", "description": "A true story.", "tags": ["x"], "thumb_words": "TEN YEARS"})
    m = meta.write(_script("long"), "long", chapter_starts=[0.0, 185.4])
    assert "0:00 The Puppy" in m["description"] and "3:05 The Wait" in m["description"]
    assert "#shorts" not in m["description"] and m["thumb_words"] == "TEN YEARS"


def test_thumb_size_and_words(tmp_path):
    key = tmp_path / "k.png"
    Image.new("RGB", (1344, 768), (90, 140, 200)).save(key)
    out = thumb.make(key, "he never came back", tmp_path / "thumb.jpg")
    im = Image.open(out)
    assert im.size == (1280, 720) and out.stat().st_size < 2_000_000
    assert thumb.words("one two three four five six") == "ONE TWO THREE FOUR"


def test_thumbnail_network_error_never_reuploads(tmp_path, sent, rt, monkeypatch):
    class ThumbTimeout(FakeService):
        def set(self, videoId, media_body):
            raise TimeoutError("thumbnail upload timed out")
    svc = ThumbTimeout()
    monkeypatch.setattr(youtube, "_service", lambda: svc)
    store, v = ready_video(tmp_path)
    v.kind = "long"
    (store.workdir(v) / "thumb.jpg").write_bytes(b"jpg")
    store.save(v)
    assert youtube.publish(store, v) is True
    assert store.get(v.id).status == "published" and len(svc.bodies) == 1


def test_video_id_recorded_even_if_later_steps_crash(tmp_path, sent, rt, monkeypatch):
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda: svc)
    store, v = ready_video(tmp_path)

    def boom(text):
        raise RuntimeError("telegram exploded")
    monkeypatch.setattr(telegram, "send", boom)
    try:
        youtube.publish(store, v)
    except RuntimeError:
        pass
    again = store.get(v.id)
    assert again.steps["upload"]["video_id"] == "VID123" and again.status == "published"
    assert youtube.publish(store, again) is True and len(svc.bodies) == 1  # never uploaded twice
