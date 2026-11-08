import httplib2
import pytest
from conftest import write_channel
from googleapiclient.errors import HttpError

from studio.core import channel as channels
from studio.providers import youtube


class FakeRequest:
    def __init__(self, result=None, fail_status=None):
        self.result, self.fail_status = result, fail_status

    def next_chunk(self):
        if self.fail_status:
            raise HttpError(httplib2.Response({"status": self.fail_status}), b'{"error": "boom"}')
        return None, {"id": "VID123"}

    def execute(self):
        return self.result


class FakeService:
    def __init__(self, fail_status=None, public_after_update="public"):
        self.fail_status, self.public_after_update = fail_status, public_after_update
        self.inserted, self.updated, self.deleted = [], [], []

    def videos(self):
        return self

    def insert(self, part, body, media_body):
        self.inserted.append(body)
        return FakeRequest(fail_status=self.fail_status)

    def update(self, part, body):
        self.updated.append(body)
        return FakeRequest({})

    def list(self, part, id):
        return FakeRequest({"items": [{"status": {"privacyStatus": self.public_after_update}}]})

    def delete(self, id):
        self.deleted.append(id)
        return FakeRequest({})


@pytest.fixture
def ch(rt):
    write_channel(rt.cfg().channels_dir, "one")
    return channels.get("one")


@pytest.fixture
def clip(tmp_path):
    p = tmp_path / "final.mp4"
    p.write_bytes(b"\0" * 100)
    return p


META = {"title": "T", "description": "d", "tags": ["maps"]}


def test_an_upload_always_says_private_out_loud(ch, clip, monkeypatch):
    """YouTube may make an upload public when no status is given, and nothing goes public before the owner approves."""
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda c: svc)
    assert youtube.upload(ch, clip, META) == "VID123"
    assert svc.inserted[0]["status"]["privacyStatus"] == "private"


def test_a_client_error_is_not_retried(ch, clip, monkeypatch):
    slept = []
    monkeypatch.setattr(youtube.time, "sleep", slept.append)
    monkeypatch.setattr(youtube, "_service", lambda c: FakeService(fail_status=403))
    with pytest.raises(HttpError):
        youtube.upload(ch, clip, META)
    assert not slept


def test_a_server_error_is_retried_then_gives_up(ch, clip, monkeypatch):
    slept = []
    monkeypatch.setattr(youtube.time, "sleep", slept.append)
    monkeypatch.setattr(youtube, "_service", lambda c: FakeService(fail_status=500))
    with pytest.raises(HttpError):
        youtube.upload(ch, clip, META)
    assert len(slept) == 4


def test_going_public_is_checked_by_reading_it_back(ch, monkeypatch):
    svc = FakeService()
    monkeypatch.setattr(youtube, "_service", lambda c: svc)
    youtube.make_public(ch, "VID123")
    assert svc.updated[0]["status"]["privacyStatus"] == "public"


def test_youtube_quietly_keeping_it_private_is_an_error(ch, monkeypatch):
    monkeypatch.setattr(youtube, "_service", lambda c: FakeService(public_after_update="private"))
    with pytest.raises(RuntimeError, match="private"):
        youtube.make_public(ch, "VID123")


def test_a_token_from_before_the_new_scopes_still_loads(ch, rt, monkeypatch):
    """Asking for scopes a token never had would fail its refresh, and stop uploads until someone signs in again."""
    from google.oauth2.credentials import Credentials
    asked = []

    class Fine:
        valid = True

    def load(path, scopes=None):
        asked.append(scopes)
        return Fine()

    monkeypatch.setattr(Credentials, "from_authorized_user_file", load)
    assert youtube._credentials(ch).valid
    assert asked == [None]


def test_every_report_type_gets_one_job_and_none_twice(ch, monkeypatch):
    created = []

    class Jobs:
        def list(self):
            return FakeRequest({"jobs": [{"reportTypeId": "channel_basic_a3"}]})

        def create(self, body):
            created.append(body["reportTypeId"])
            return FakeRequest({})

    class Types:
        def list(self):
            return FakeRequest({"reportTypes": [{"id": "channel_basic_a3"}, {"id": "channel_reach_basic_a1"}, {"id": "old_a1", "deprecateTime": "2020"}]})

    class Reporting:
        jobs = Jobs
        reportTypes = Types

    monkeypatch.setattr(youtube, "_reporting", lambda c: Reporting)
    assert youtube.ensure_report_jobs(ch) == ["channel_reach_basic_a1"]
    assert created == ["channel_reach_basic_a1"]


def test_branding_changes_only_the_about_keywords_and_banner_and_keeps_the_rest(ch, tmp_path, monkeypatch):
    calls = {}

    class Branding:
        def channels(self):
            return self

        def channelBanners(self):
            return self

        def list(self, **k):
            return FakeRequest({"items": [{"id": "UC1", "brandingSettings": {"channel": {"title": "Kinako Station", "country": "BD"}}}]})

        def insert(self, media_body):
            calls["banner"] = True
            return FakeRequest({"url": "https://yt3/banner"})

        def update(self, part, body):
            calls["update"] = body
            return FakeRequest({})
    monkeypatch.setattr(youtube, "_service", lambda c: Branding())
    monkeypatch.setattr("googleapiclient.http.MediaFileUpload", lambda *a, **k: None)
    banner = tmp_path / "b.jpg"
    banner.write_bytes(b"\xff\xd8")
    youtube.set_branding(ch, "About us", "economics, money", banner)
    got = calls["update"]["brandingSettings"]
    assert got["channel"] == {"title": "Kinako Station", "country": "BD", "description": "About us", "keywords": "economics, money"}
    assert got["image"]["bannerExternalUrl"] == "https://yt3/banner" and calls["update"]["id"] == "UC1"
