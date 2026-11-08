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


def test_a_processing_failure_holds_the_video_for_a_person(store, sent, monkeypatch):
    from studio.core.errors import CheckFailed
    p = packaged(store)
    store.mark(p, "upload", video_id="VID123", at="2026-11-08T20:00:00+00:00")
    monkeypatch.setattr(youtube, "processing", lambda c, v: _state(upload="failed", processing="failed"))
    with pytest.raises(CheckFailed):
        approval.wait_for_hd(store, p)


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
