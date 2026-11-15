import pytest
from conftest import TOPIC

from studio.providers import notify, youtube
from studio.publishing import approval


@pytest.fixture
def sent(monkeypatch):
    msgs = []
    monkeypatch.setattr(notify, "send", lambda t: msgs.append(t))
    return msgs


def packaged(store):
    p = store.create("a-film", TOPIC, "T")
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(b"\0" * 10)
    (wd / "thumb.jpg").write_bytes(b"\xff\xd8")
    store.mark(p, "package", title="T", description="d", tags=[])
    return p


def uploaded(store, p):
    store.mark(p, "upload", video_id="VID123", at="2026-11-07T00:00:00+00:00")
    p.status = "ready"
    store.save(p)
    return p


def test_the_upload_step_records_the_id_before_anything_can_crash(store, sent, monkeypatch):
    p = packaged(store)
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: "VID123")

    def boom(*a):
        raise RuntimeError("later")
    monkeypatch.setattr(youtube, "set_thumbnail", boom)
    with pytest.raises(RuntimeError):
        approval.upload_private(store, p)
    assert store.get(p.id).steps["upload"]["video_id"] == "VID123"


def test_a_retried_upload_step_never_uploads_twice(store, sent, monkeypatch):
    p = packaged(store)
    calls = []
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: calls.append(1) or "VID123")
    monkeypatch.setattr(youtube, "set_thumbnail", lambda *a: None)
    approval.upload_private(store, p)
    approval.upload_private(store, store.get(p.id))
    assert calls == [1]


def test_approve_makes_it_public_and_records_when(store, sent, monkeypatch):
    p = uploaded(store, packaged(store))
    went = []
    monkeypatch.setattr(youtube, "make_public", lambda c, v: went.append(v))
    approval.approve(store, p)
    again = store.get(p.id)
    assert went == ["VID123"] and again.status == "published" and again.steps["publish"]["at"] and "youtu.be/VID123" in sent[0]


def test_a_failed_approve_leaves_it_waiting_and_says_why(store, sent, monkeypatch):
    p = uploaded(store, packaged(store))

    def boom(*a):
        raise RuntimeError("quota gone")
    monkeypatch.setattr(youtube, "make_public", boom)
    with pytest.raises(RuntimeError):
        approval.approve(store, p)
    again = store.get(p.id)
    assert again.status == "ready" and "quota gone" in again.note and "publish" not in again.steps


@pytest.mark.parametrize("status", ["working", "published", "dropped", "held"])
def test_only_a_video_waiting_for_approval_can_be_approved(store, sent, monkeypatch, status):
    p = uploaded(store, packaged(store))
    p.status = status
    store.save(p)
    monkeypatch.setattr(youtube, "make_public", lambda *a: pytest.fail("went public"))
    with pytest.raises(ValueError):
        approval.approve(store, p)


def test_reject_removes_it_from_youtube_keeps_the_reason_and_the_files(store, sent, monkeypatch):
    p = uploaded(store, packaged(store))
    gone = []
    monkeypatch.setattr(youtube, "delete", lambda c, v: gone.append(v))
    approval.reject(store, p, "the map is wrong")
    again = store.get(p.id)
    assert gone == ["VID123"] and again.status == "dropped" and "the map is wrong" in again.note
    assert (store.workdir(p) / "final.mp4").exists()


def test_reject_still_stands_if_youtube_cannot_delete(store, sent, monkeypatch):
    p = uploaded(store, packaged(store))

    def boom(*a):
        raise RuntimeError("network")
    monkeypatch.setattr(youtube, "delete", boom)
    approval.reject(store, p, "no")
    again = store.get(p.id)
    assert again.status == "dropped" and "VID123" in sent[0]


# Not offered for approval until YouTube has made the HD version: early viewers of a blurry first hour leave (8 November 2026).

def _state(upload="processed", processing="succeeded", definition="hd"):
    return {"upload": upload, "processing": processing, "definition": definition}


def test_a_video_waits_until_youtube_has_its_hd_version_before_the_owner_is_asked(store, sent, monkeypatch):
    from studio.core.errors import BudgetWait
    p = packaged(store)
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T20:00:00+00:00")
    monkeypatch.setattr(approval, "_now_dt", lambda: __import__("datetime").datetime(2026, 11, 8, 20, 30, tzinfo=__import__("datetime").timezone.utc))
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state(definition="sd"))
    with pytest.raises(BudgetWait):
        approval.wait_for_hd(store, p)
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state())
    assert approval.wait_for_hd(store, p)["hd"] is True


def test_a_processing_failure_uploads_the_film_again(store, sent, monkeypatch):
    from studio.core.errors import CheckFailed
    p = packaged(store)
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T20:00:00+00:00")
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state(upload="failed", processing="failed"))
    with pytest.raises(CheckFailed) as e:
        approval.wait_for_hd(store, p)
    assert e.value.redo == "upload"


def test_after_twelve_hours_without_hd_the_owner_is_asked_anyway(store, sent, monkeypatch):
    from datetime import datetime, timezone
    p = packaged(store)
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T00:00:00+00:00")
    monkeypatch.setattr(approval, "_now_dt", lambda: datetime(2026, 11, 8, 13, tzinfo=timezone.utc))
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state(definition="sd"))
    assert approval.wait_for_hd(store, p)["hd"] is False


def test_an_uploaded_video_goes_into_its_series_playlist_which_is_made_only_once(store, sent, monkeypatch):
    from studio.core import jsonio
    made = []

    def add(channel, title, description, video_id, known):
        if title not in known:
            made.append(title)
            known = {**known, title: f"PL{len(made)}"}
        return known
    monkeypatch.setattr(youtube, "add_to_playlist", add)
    monkeypatch.setattr(youtube, "set_thumbnail", lambda *a: None)
    monkeypatch.setattr(youtube, "set_captions", lambda *a: None)
    for n in ("one", "two"):
        p = store.create(n, {**TOPIC, "name": n}, n)
        (store.workdir(p) / "final.mp4").write_bytes(b"\0")
        store.mark(p, "package", title=n, description="d", tags=[], series="Currency Crises")
        monkeypatch.setattr(youtube, "upload", lambda *a, **k: f"VID-{n}")
        approval.upload_private(store, p)
    assert made == ["Currency Crises"] and jsonio.read(store.channel.data / "playlists.json", {}) == {"Currency Crises": "PL1"}


# 9 November 2026: the first film went up while the quota was spent. Its thumbnail, captions and playlist were lost for
# good, and six quota refusals while waiting for HD held it as if it were broken.

def _extras(monkeypatch, thumb=lambda *a: True, captions=lambda *a: True, playlist=None):
    calls = []
    monkeypatch.setattr(youtube, "set_thumbnail", lambda *a: calls.append("thumb") or thumb(*a))
    monkeypatch.setattr(youtube, "set_captions", lambda *a: calls.append("captions") or captions(*a))
    monkeypatch.setattr(youtube, "add_to_playlist", playlist or (lambda c, t, d, v, known: calls.append("playlist") or {**known, t: "PL1"}))
    return calls


def _no_quota(*a):
    from studio.core.errors import QuotaExhausted
    raise QuotaExhausted("spent")


def test_what_the_quota_stopped_at_upload_is_done_later_once_and_only_once(store, sent, monkeypatch):
    from studio.core.errors import QuotaExhausted
    p = packaged(store)
    (store.workdir(p) / "captions.srt").write_text("1\n", encoding="utf-8")
    store.mark(p, "package", title="T", description="d", tags=[], series="Currency Crises")
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: "VID123")
    calls = _extras(monkeypatch, thumb=_no_quota)
    with pytest.raises(QuotaExhausted):
        approval.upload_private(store, p)
    p = store.get(p.id)
    assert p.steps["upload"]["video_id"] == "VID123" and p.steps["upload"]["extras"].get("thumb") is None
    calls = _extras(monkeypatch)
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state())
    assert approval.wait_for_hd(store, p)["hd"] is True
    approval.wait_for_hd(store, store.get(p.id))
    assert calls == ["thumb", "captions", "playlist"]
    assert store.get(p.id).steps["upload"]["extras"] == {"thumb": "done", "captions": "done", "playlist": "done"}


def test_an_extra_youtube_refuses_is_noted_and_not_tried_again(store, sent, monkeypatch):
    p = packaged(store)
    (store.workdir(p) / "captions.srt").write_text("1\n", encoding="utf-8")
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T20:00:00+00:00")
    calls = _extras(monkeypatch, captions=lambda *a: False)
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state())
    approval.wait_for_hd(store, p)
    approval.wait_for_hd(store, store.get(p.id))
    assert calls == ["thumb", "captions"] and store.get(p.id).steps["upload"]["extras"]["captions"] == "refused"


def test_a_spent_quota_while_waiting_for_hd_is_a_wait_not_a_failure(store, sent, monkeypatch):
    from studio.core.errors import QuotaExhausted
    p = packaged(store)
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T20:00:00+00:00", extras={"thumb": "done"})
    monkeypatch.setattr(youtube, "processing", _no_quota)
    with pytest.raises(QuotaExhausted):
        approval.wait_for_hd(store, p)


def test_a_video_never_goes_public_without_its_thumbnail(store, sent, monkeypatch):
    p = uploaded(store, packaged(store))
    calls = _extras(monkeypatch)
    monkeypatch.setattr(youtube, "make_public", lambda c, v: calls.append("public"))
    approval.approve(store, p)
    assert calls == ["thumb", "public"]


def test_youtubes_quota_refusal_becomes_a_wait(monkeypatch, tmp_path):
    import httplib2
    from googleapiclient.errors import HttpError
    from studio.core.errors import QuotaExhausted

    class Spent:
        def __getattr__(self, name):
            return lambda *a, **k: self

        def execute(self):
            raise HttpError(httplib2.Response({"status": 403}), b'{"error": {"errors": [{"reason": "quotaExceeded"}]}}')
    monkeypatch.setattr(youtube, "_service", lambda channel: Spent())
    ch = type("Channel", (), {"synthetic_media": False})()
    (tmp_path / "t.jpg").write_bytes(bytes([0xFF, 0xD8]))
    for call in (lambda: youtube.processing(ch, "V"), lambda: youtube.make_public(ch, "V"), lambda: youtube.set_thumbnail(ch, "V", tmp_path / "t.jpg")):
        with pytest.raises(QuotaExhausted):
            call()


def test_once_public_the_films_drive_copy_is_deleted_and_the_record_kept(store, sent, monkeypatch):
    """The owner, 14-15 Nov 2026: why keep a film YouTube already has. Deleted only after YouTube says it is public."""
    from studio.providers import drive
    p = uploaded(store, packaged(store))
    store.mark(p, "keep", drive="DRIVE1", link="https://drive/1")
    gone = []
    monkeypatch.setattr(drive, "delete", lambda fid: gone.append(fid))
    monkeypatch.setattr(youtube, "make_public", lambda c, v: None)
    approval.approve(store, p)
    keep = store.get(p.id).steps["keep"]
    assert gone == ["DRIVE1"] and keep["drive"] is None and keep["deleted"] == "DRIVE1" and "public" in keep["why"]


def test_a_film_that_failed_to_go_public_keeps_its_drive_copy(store, sent, monkeypatch):
    from studio.providers import drive
    p = uploaded(store, packaged(store))
    store.mark(p, "keep", drive="DRIVE1", link="https://drive/1")
    monkeypatch.setattr(drive, "delete", lambda fid: (_ for _ in ()).throw(AssertionError("never before it is public")))
    monkeypatch.setattr(youtube, "make_public", lambda c, v: (_ for _ in ()).throw(RuntimeError("quota gone")))
    with pytest.raises(RuntimeError):
        approval.approve(store, p)
    assert store.get(p.id).steps["keep"]["drive"] == "DRIVE1"


def test_a_drive_that_cannot_delete_never_unpublishes_anything(store, sent, monkeypatch):
    from studio.providers import drive
    p = uploaded(store, packaged(store))
    store.mark(p, "keep", drive="DRIVE1", link="https://drive/1")
    monkeypatch.setattr(drive, "delete", lambda fid: (_ for _ in ()).throw(RuntimeError("no sign-in")))
    monkeypatch.setattr(youtube, "make_public", lambda c, v: None)
    approval.approve(store, p)
    again = store.get(p.id)
    assert again.status == "published" and again.steps["keep"]["drive"] == "DRIVE1"  # the oldest-first rolling deletes it later
