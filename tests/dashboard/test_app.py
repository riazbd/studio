import base64
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from http.server import ThreadingHTTPServer

import pytest
from conftest import TOPIC, write_channel

from studio.core import channel as channels
from studio.core import runtime
from studio.core.state import ProductionStore
from studio.dashboard import app as dash
from studio.providers import notify, youtube

PASS = "s3cret"


def _ready(store, title="Why <This> Town Has No Roads", pid="a-film"):
    p = store.create(pid, TOPIC, title)
    p.status = "ready"
    p.steps["package"] = {"title": title, "description": "d", "tags": []}
    p.steps["upload"] = {"video_id": "abc123DEF45", "at": "2026-11-07T00:00:00+00:00"}
    store.save(p)
    wd = store.workdir(p)
    (wd / "final.mp4").write_bytes(bytes(range(256)) * 4)
    (wd / "thumb.jpg").write_bytes(b"\xff\xd8jpeg")
    return p


@pytest.fixture
def site(rt, monkeypatch):
    monkeypatch.setattr(notify, "send", lambda t: None)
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


def test_everything_asks_for_the_password(site):
    store, url = site
    v = _ready(store)
    for path in ("/studio/", f"/studio/v/test-channel/{v.id}/final.mp4"):
        assert _call(url + path, password=None)[0] == 401
        assert _call(url + path, password="wrong")[0] == 401
    assert _call(f"{url}/studio/approve/test-channel/{v.id}", {}, password="wrong")[0] == 401
    assert store.get(v.id).status == "ready"


def test_no_password_configured_means_no_entry(site):
    _, url = site
    runtime.set(cfg=replace(runtime.cfg(), dash_password=""), ledger=runtime.ledger())
    assert _call(url + "/studio/", password="")[0] == 401


def test_page_lists_waiting_videos_with_the_title_escaped_and_the_reason_shown(site):
    store, url = site
    _ready(store)
    code, body, head = _call(url + "/studio/")
    text = body.decode()
    assert code == 200 and "Why &lt;This&gt; Town" in text and "<This>" not in text
    assert "no-store" in head["Cache-Control"] and TOPIC["why"] in text
    assert "approve/test-channel/a-film" in text and "reject/test-channel/a-film" in text


def test_approve_makes_it_public(site, monkeypatch):
    store, url = site
    v = _ready(store)
    went = []
    monkeypatch.setattr(youtube, "make_public", lambda c, vid: went.append(vid))
    assert _call(f"{url}/studio/approve/test-channel/{v.id}", {})[0] == 303
    assert went == ["abc123DEF45"] and store.get(v.id).status == "published"


def test_a_failed_approve_shows_why_and_leaves_it_waiting(site, monkeypatch):
    store, url = site
    v = _ready(store)

    def boom(*a):
        raise RuntimeError("quota gone")
    monkeypatch.setattr(youtube, "make_public", boom)
    code, body, _ = _call(f"{url}/studio/approve/test-channel/{v.id}", {})
    assert code == 502 and "quota gone" in body.decode()
    assert store.get(v.id).status == "ready" and "quota gone" in _call(url + "/studio/")[1].decode()


def test_reject_keeps_the_reason_and_the_files(site, monkeypatch):
    store, url = site
    v = _ready(store)
    gone = []
    monkeypatch.setattr(youtube, "delete", lambda c, vid: gone.append(vid))
    assert _call(f"{url}/studio/reject/test-channel/{v.id}", {"reason": "ম্যাপ ভুল"})[0] == 303
    again = store.get(v.id)
    assert again.status == "dropped" and "ম্যাপ ভুল" in again.note and gone == ["abc123DEF45"]
    assert (store.workdir(v) / "final.mp4").exists()


def test_a_post_from_another_site_is_refused(site):
    store, url = site
    v = _ready(store)
    code = _call(f"{url}/studio/reject/test-channel/{v.id}", {}, headers={"Origin": "https://evil.example"})[0]
    assert code == 403 and store.get(v.id).status == "ready"


def test_actions_only_touch_waiting_videos(site, monkeypatch):
    store, url = site
    v = _ready(store)
    v.status = "published"
    store.save(v)
    monkeypatch.setattr(youtube, "delete", lambda *a: pytest.fail("deleted a public video"))
    assert _call(f"{url}/studio/reject/test-channel/{v.id}", {"reason": "x"})[0] == 409


def test_video_plays_with_range_requests(site):
    store, url = site
    v = _ready(store)
    code, body, head = _call(f"{url}/studio/v/test-channel/{v.id}/final.mp4", headers={"Range": "bytes=10-19"})
    assert code == 206 and body == bytes(range(10, 20)) and head["Content-Range"] == "bytes 10-19/1024"


@pytest.mark.parametrize("path", ["/studio/v/../../token.json", "/studio/v/test-channel/..%2f..%2ftoken.json/final.mp4",
                                  "/studio/v/test-channel/nope/final.mp4", "/studio/v/test-channel/a-film/state.json",
                                  "/studio/v/no-channel/a-film/final.mp4"])
def test_only_a_video_and_its_thumbnail_are_served(site, path):
    store, url = site
    _ready(store)
    assert _call(url + path)[0] == 404


def test_two_channels_show_side_by_side_and_keep_their_videos_apart(site):
    store, url = site
    _ready(store, "Film of the first")
    write_channel(runtime.cfg().channels_dir, "other-channel", name="Second Channel")
    other = ProductionStore(channels.get("other-channel"))
    v = _ready(other, "Film of the second", pid="other-film")
    text = _call(url + "/studio/")[1].decode()
    assert "Film of the first" in text and "Film of the second" in text and "Second Channel" in text
    assert _call(f"{url}/studio/v/test-channel/other-film/final.mp4")[0] == 404
    assert _call(f"{url}/studio/v/other-channel/{v.id}/final.mp4")[0] == 200


def test_a_waiting_video_with_no_file_says_so(site):
    store, url = site
    p = _ready(store)
    (store.workdir(p) / "final.mp4").unlink()
    text = _call(url + "/studio/")[1].decode()
    assert "<video" not in text and "নেই" in text
