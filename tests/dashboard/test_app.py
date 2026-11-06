import base64
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from http.server import ThreadingHTTPServer

import pytest

from conftest import write_channel

from studio.core import channel as channels
from studio.core import runtime
from studio.core.production import ProductionStore
from studio.dashboard import app as dash
from studio.providers import youtube

PASS = "s3cret"


def _ready(store, title="An Old Dog <Saves> A Town", pid="a-film"):
    p = store.create(pid)
    p.status = "ready"
    p.steps["package"] = {"title": title, "description": "When the ice broke.\n\n#anime", "tags": ["Togo", "Balto"]}
    store.save(p)
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(bytes(range(256)) * 4)
    (wd / "thumb.jpg").write_bytes(b"\xff\xd8jpeg")
    return p


def _audit(rt):
    d = rt.cfg().channels_dir / "test-channel" / "channel.toml"
    d.write_text(d.read_text(encoding="utf-8").replace("audited = false", "audited = true"), encoding="utf-8")


@pytest.fixture
def site(rt):
    cfg = replace(runtime.cfg(), dash_password=PASS)
    runtime.set(cfg=cfg, ledger=rt.ledger())
    write_channel(cfg.channels_dir, "test-channel")
    store = ProductionStore(channels.get("test-channel"))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), dash.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield store, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _call(url, data=None, password=PASS, headers=None):
    head = dict(headers or {})
    if password is not None:
        head["Authorization"] = "Basic " + base64.b64encode(f"owner:{password}".encode()).decode()
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=head)
    try:
        with urllib.request.build_opener(_NoRedirect).open(req) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def _wait(check):
    for _ in range(1500):
        if check():
            return True
        time.sleep(0.02)
    return False


def test_everything_asks_for_the_password(site):
    store, url = site
    v = _ready(store)
    for path in ("/studio/", f"/studio/v/test-channel/{v.id}/final.mp4", "/studio/status.json"):
        assert _call(url + path, password=None)[0] == 401
        assert _call(url + path, password="wrong")[0] == 401


def test_no_password_configured_means_no_entry(site):
    _, url = site
    runtime.set(cfg=replace(runtime.cfg(), dash_password=""), ledger=runtime.ledger())
    assert _call(url + "/studio/", password="")[0] == 401


def test_page_lists_ready_videos_with_the_title_escaped(site):
    store, url = site
    _ready(store)
    code, body, head = _call(url + "/studio/")
    text = body.decode()
    assert code == 200 and "An Old Dog &lt;Saves&gt; A Town" in text and "<Saves>" not in text
    assert "no-store" in head["Cache-Control"]


def test_before_the_audit_the_page_offers_the_hand_route_not_the_button(site):
    store, url = site
    _ready(store)
    text = _call(url + "/studio/")[1].decode()
    assert "studio.youtube.com" in text and "mark/" in text and "publish/" not in text


def test_after_the_audit_the_page_offers_the_button(site):
    store, url = site
    _ready(store)
    _audit(runtime)
    assert "publish/" in _call(url + "/studio/")[1].decode()


def test_publish_is_refused_before_the_audit(site, monkeypatch):
    store, url = site
    v = _ready(store)
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: pytest.fail("a locked private upload"))
    assert _call(f"{url}/studio/publish/test-channel/{v.id}", {})[0] == 409
    assert store.get(v.id).status == "ready"


def test_publish_uploads_in_the_background_and_reports_progress(site, monkeypatch):
    store, url = site
    v = _ready(store)
    _audit(runtime)
    seen = []

    def upload(channel, path, meta, publish_at=None, on_chunk=None):
        seen.append(meta["title"])
        on_chunk(0.5)
        return "abc123DEF45"
    monkeypatch.setattr(youtube, "upload", upload)
    monkeypatch.setattr(youtube, "set_thumbnail", lambda *a: None)
    assert _call(f"{url}/studio/publish/test-channel/{v.id}", {})[0] == 303
    assert _wait(lambda: store.get(v.id).status == "published")
    assert seen and store.get(v.id).steps["upload"]["video_id"] == "abc123DEF45"
    assert _wait(lambda: json.loads(_call(url + "/studio/status.json")[1])["busy"] is None)


def test_a_failed_publish_shows_on_the_page(site, monkeypatch):
    store, url = site
    v = _ready(store)
    _audit(runtime)

    def boom(*a, **k):
        raise ValueError("quota gone")
    monkeypatch.setattr(youtube, "upload", boom)
    _call(f"{url}/studio/publish/test-channel/{v.id}", {})
    assert _wait(lambda: store.get(v.id).fails == 1)
    assert "quota gone" in _call(url + "/studio/")[1].decode()
    assert store.get(v.id).status == "ready"


@pytest.mark.parametrize("link", ["https://youtu.be/abc123DEF45", "https://www.youtube.com/watch?v=abc123DEF45&t=3",
                                  "https://youtube.com/shorts/abc123DEF45", "abc123DEF45",
                                  "https://studio.youtube.com/video/abc123DEF45/edit"])
def test_a_hand_upload_is_marked_from_its_link(site, link):
    store, url = site
    v = _ready(store)
    assert _call(f"{url}/studio/mark/test-channel/{v.id}", {"link": link})[0] == 303
    done = store.get(v.id)
    assert done.status == "published" and done.steps["upload"]["video_id"] == "abc123DEF45"
    assert done.steps["upload"]["at"]


def test_a_bad_link_marks_nothing(site):
    store, url = site
    v = _ready(store)
    assert _call(f"{url}/studio/mark/test-channel/{v.id}", {"link": "not a video"})[0] == 400
    assert store.get(v.id).status == "ready"


def test_drop_retires_a_video_and_keeps_its_files(site):
    store, url = site
    v = _ready(store)
    assert _call(f"{url}/studio/drop/test-channel/{v.id}", {})[0] == 303
    assert store.get(v.id).status == "dropped" and (store.workdir(v) / "final.mp4").exists()


def test_a_post_from_another_site_is_refused(site):
    store, url = site
    v = _ready(store)
    code = _call(f"{url}/studio/drop/test-channel/{v.id}", {}, headers={"Origin": "https://evil.example"})[0]
    assert code == 403 and store.get(v.id).status == "ready"


def test_actions_only_touch_ready_videos(site):
    store, url = site
    v = _ready(store)
    v.status = "published"
    store.save(v)
    assert _call(f"{url}/studio/drop/test-channel/{v.id}", {})[0] == 409


def test_video_plays_with_range_requests_and_downloads_by_title(site):
    store, url = site
    v = _ready(store)
    code, body, head = _call(f"{url}/studio/v/test-channel/{v.id}/final.mp4", headers={"Range": "bytes=10-19"})
    assert code == 206 and body == bytes(range(10, 20)) and head["Content-Range"] == "bytes 10-19/1024"
    code, body, head = _call(f"{url}/studio/v/test-channel/{v.id}/final.mp4?download=1")
    assert code == 200 and len(body) == 1024 and "attachment" in head["Content-Disposition"]
    assert "<" not in head["Content-Disposition"]


@pytest.mark.parametrize("path", ["/studio/v/../../token.json", "/studio/v/test-channel/..%2f..%2ftoken.json/final.mp4",
                                  "/studio/v/test-channel/nope/final.mp4", "/studio/v/test-channel/a-film/state.json",
                                  "/studio/v/no-channel/a-film/final.mp4"])
def test_only_a_video_and_its_thumbnail_are_served(site, path):
    store, url = site
    _ready(store)
    assert _call(url + path)[0] == 404


def test_two_channels_show_side_by_side_and_keep_their_videos_apart(site, rt):
    store, url = site
    _ready(store, "Film of the first")
    write_channel(runtime.cfg().channels_dir, "other-channel", name="Second Channel")
    other = ProductionStore(channels.get("other-channel"))
    v = _ready(other, "Film of the second", pid="other-film")
    text = _call(url + "/studio/")[1].decode()
    assert "Film of the first" in text and "Film of the second" in text and "Second Channel" in text
    assert _call(f"{url}/studio/v/test-channel/other-film/final.mp4")[0] == 404
    assert _call(f"{url}/studio/v/other-channel/{v.id}/final.mp4")[0] == 200


def test_a_channel_opens_its_own_upload_page(site):
    store, url = site
    _ready(store)
    assert "studio.youtube.com/channel/UCtesttest-channel/" in _call(url + "/studio/")[1].decode()


def test_a_ready_video_with_no_file_says_so(site):
    store, url = site
    p = _ready(store)
    (store.workdir(p) / "final.mp4").unlink()
    text = _call(url + "/studio/")[1].decode()
    assert "mark/" not in text and "publish/" not in text


def test_publish_waits_for_a_fresh_lock_but_takes_over_a_stale_one(store, monkeypatch):
    v = _ready(store)
    calls = []
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: calls.append(1) or "abc123DEF45")
    monkeypatch.setattr(youtube, "set_thumbnail", lambda *a: None)
    lock = store.workdir(v) / "upload.lock"
    lock.write_text("x")
    assert youtube.publish(store, v) is False and not calls
    old = time.time() - youtube.LOCK_STALE_S - 5
    os.utime(lock, (old, old))
    assert youtube.publish(store, v) is True and calls and not lock.exists()


def test_a_video_already_uploaded_by_someone_else_is_not_uploaded_twice(store, monkeypatch):
    v = _ready(store)
    stale = store.get(v.id)
    store.mark(v, "upload", video_id="abc123DEF45", privacy="public", at="2026-11-07T00:00:00+00:00")
    monkeypatch.setattr(youtube, "upload", lambda *a, **k: pytest.fail("uploaded twice"))
    assert youtube.publish(store, stale) is True
