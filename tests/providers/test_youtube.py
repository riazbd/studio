import httplib2
import pytest
from conftest import write_channel
from googleapiclient.errors import HttpError

from studio.core import channel as channels
from studio.core.production import ProductionStore
from studio.providers import notify, youtube


@pytest.fixture
def sent(monkeypatch):
    msgs = []
    monkeypatch.setattr(notify, "send", lambda text: msgs.append(text))
    return msgs


class FakeRequest:
    def __init__(self, fail_status=None, fail=None):
        self.fail_status, self.fail = fail_status, fail

    def next_chunk(self, num_retries=0):
        if self.fail_status:
            raise HttpError(httplib2.Response({"status": self.fail_status}), b'{"error": "boom"}')
        return None, {"id": "VID123"}

    def execute(self):
        if self.fail:
            raise self.fail
        return {}


class FakeService:
    def __init__(self, fail_status=None, thumb_fail=None):
        self.fail_status, self.thumb_fail = fail_status, thumb_fail
        self.bodies = []
        self.thumbs = 0

    def videos(self):
        return self

    def thumbnails(self):
        return self

    def insert(self, part, body, media_body):
        self.bodies.append(body)
        return FakeRequest(self.fail_status)

    def set(self, videoId, media_body):
        self.thumbs += 1
        return FakeRequest(fail=self.thumb_fail)


def ready(rt, audited="false", slug="film-channel"):
    write_channel(rt.cfg().channels_dir, slug, audited=audited)
    store = ProductionStore(channels.get(slug))
    p = store.create("a-film")
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(b"\0" * 100)
    (wd / "thumb.jpg").write_bytes(b"\xff\xd8")
    p.status = "ready"
    store.mark(p, "package", title="Why Here", description="d", tags=["maps"])
    return store, p


def test_upload_failure_keeps_ready_and_tells_the_owner_once(rt, sent, monkeypatch):
    store, p = ready(rt)
    monkeypatch.setattr(youtube, "_service", lambda ch: FakeService(fail_status=500))
    monkeypatch.setattr(youtube.time, "sleep", lambda s: None)
    assert youtube.publish(store, p) is False
    again = store.get(p.id)
    assert again.status == "ready" and "upload" not in again.steps and again.fails == 1
    assert len(sent) == 1 and "Upload failed" in sent[0]


def test_before_the_audit_an_upload_asks_for_private(rt, sent, monkeypatch):
    store, p = ready(rt)
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda ch: svc)
    assert youtube.publish(store, p) is True
    assert svc.bodies[0]["status"]["privacyStatus"] == "private"
    assert store.get(p.id).steps["upload"]["privacy"] == "private"


def test_after_the_audit_an_upload_goes_public(rt, sent, monkeypatch):
    store, p = ready(rt, audited="true")
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda ch: svc)
    assert youtube.publish(store, p) is True
    assert svc.bodies[0]["status"]["privacyStatus"] == "public"
    assert store.get(p.id).status == "published" and store.get(p.id).steps["upload"]["video_id"] == "VID123"


def test_each_channel_uploads_with_its_own_credentials(rt, sent, monkeypatch):
    a, pa = ready(rt, slug="one")
    b, pb = ready(rt, slug="two")
    seen = []
    monkeypatch.setattr(youtube, "_service", lambda ch: seen.append(ch.slug) or FakeService())
    youtube.publish(a, pa)
    youtube.publish(b, pb)
    assert "one" in seen and "two" in seen and seen.index("one") < seen.index("two")
    assert a.channel.token_path != b.channel.token_path


def test_a_failed_thumbnail_never_causes_a_second_upload(rt, sent, monkeypatch):
    store, p = ready(rt, audited="true")
    svc = FakeService(thumb_fail=TimeoutError("thumbnail upload timed out"))
    monkeypatch.setattr(youtube, "_service", lambda ch: svc)
    assert youtube.publish(store, p) is True
    assert store.get(p.id).status == "published" and len(svc.bodies) == 1


def test_the_video_id_is_recorded_before_anything_else_can_crash(rt, sent, monkeypatch):
    store, p = ready(rt)
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda ch: svc)

    def boom(*a):
        raise RuntimeError("later")
    monkeypatch.setattr(youtube, "set_thumbnail", boom)
    with pytest.raises(RuntimeError):
        youtube.publish(store, p)
    again = store.get(p.id)
    assert again.steps["upload"]["video_id"] == "VID123" and again.status == "published"
