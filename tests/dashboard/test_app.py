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
from studio.dashboard import auth as dash_auth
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
    monkeypatch.setattr(dash_auth, "_fails", {})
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


def _raw(url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=dict(headers or {}))
    try:
        with urllib.request.build_opener(_NoRedirect).open(req) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def _login(url, password, ip="203.0.113.7"):
    """Signs in through the login form; returns the session cookie, or None when refused."""
    root = url.split("/studio")[0]
    code, body, head = _raw(root + "/studio/login", {"password": password}, {"X-Real-IP": ip})
    for c in head.get_all("Set-Cookie") or []:
        if c.startswith("studio=") and not c.startswith("studio=;"):
            return c.split(";")[0]
    return None


def _call(url, data=None, password=PASS, headers=None):
    head = dict(headers or {})
    cookie = _login(url, password) if password is not None else None
    if cookie:
        head["Cookie"] = cookie
    code, body, h = _raw(url, data, head)
    return code, body, dict(h)


def test_everything_asks_for_the_password(site):
    store, url = site
    v = _ready(store)
    for password in (None, "wrong"):
        code, _, head = _call(url + "/studio/", password=password)
        assert code == 303 and head["Location"] == "/studio/login"
        assert _call(f"{url}/studio/v/test-channel/{v.id}/final.mp4", password=password)[0] == 401
    assert _call(f"{url}/studio/approve/test-channel/{v.id}", {}, password="wrong")[0] == 401
    assert store.get(v.id).status == "ready"


def test_the_login_is_a_real_page_and_never_the_browser_popup(site):
    _, url = site
    code, body, head = _raw(url + "/studio/login")
    assert code == 200 and 'type="password"' in body.decode() and "WWW-Authenticate" not in head
    code, _, head = _raw(url + "/studio/", headers={"Authorization": "Basic " + base64.b64encode(f"owner:{PASS}".encode()).decode()})
    assert code == 303 and "WWW-Authenticate" not in head


def test_the_right_password_gives_a_long_session_the_page_scripts_cannot_read(site):
    _, url = site
    code, _, head = _raw(url + "/studio/login", {"password": PASS}, {"X-Real-IP": "203.0.113.1"})
    cookie = head["Set-Cookie"]
    assert code == 303 and head["Location"] == "/studio/"
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=Strict" in cookie and "Max-Age=2592000" in cookie


def test_a_wrong_password_says_so_and_gives_no_session(site):
    _, url = site
    code, body, head = _raw(url + "/studio/login", {"password": "nope"}, {"X-Real-IP": "203.0.113.2"})
    assert code == 401 and "ভুল" in body.decode() and not head.get("Set-Cookie")


def test_five_wrong_tries_lock_that_address_out_for_a_while(site):
    _, url = site
    for _ in range(5):
        _login(url, "guess", ip="198.51.100.9")
    assert _login(url, PASS, ip="198.51.100.9") is None
    assert _login(url, PASS, ip="203.0.113.3") is not None  # the owner elsewhere still gets in


def test_a_made_up_or_old_session_is_refused(site):
    _, url = site
    assert _raw(url + "/studio/", headers={"Cookie": "studio=9999999999.deadbeef"})[0] == 303
    cookie = _login(url, PASS)
    runtime.set(cfg=replace(runtime.cfg(), dash_password="changed"), ledger=runtime.ledger())
    assert _raw(url + "/studio/", headers={"Cookie": cookie})[0] == 303  # a new password ends every old session


def test_sign_out_ends_the_session(site):
    _, url = site
    cookie = _login(url, PASS)
    code, _, head = _raw(url + "/studio/logout", {}, {"Cookie": cookie})
    assert code == 303 and head["Set-Cookie"].startswith("studio=;")


def test_no_password_configured_means_no_entry(site):
    _, url = site
    runtime.set(cfg=replace(runtime.cfg(), dash_password=""), ledger=runtime.ledger())
    assert _login(url, "") is None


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


def test_a_waiting_video_with_no_file_links_its_youtube_upload(site):
    """No copy in Drive since 16 Nov 2026: a film that left the server is watched on YouTube."""
    store, url = site
    p = _ready(store)
    (store.workdir(p) / "final.mp4").unlink()
    text = _call(url + "/studio/")[1].decode()
    assert "<video controls" not in text and "youtu.be/" in text


def test_a_film_kept_in_drive_plays_from_drive_in_the_dashboard(site):
    """Finished films leave the server for the owner's Drive (11 Nov 2026); the owner still watches them in the studio."""
    store, url = site
    p = _ready(store)
    (store.workdir(p) / "final.mp4").unlink()
    store.mark(p, "keep", drive="1AbC-x_9", link="https://drive.google.com/file/d/1AbC-x_9/view")
    text = _call(url + "/studio/")[1].decode()
    assert 'src="https://drive.google.com/file/d/1AbC-x_9/preview"' in text and "নেই" not in text


def test_a_held_film_is_sent_back_to_work_from_the_studio(site):
    store, url = site
    p = store.create("stuck", TOPIC, "Stuck film")
    p.status, p.note = "held", "script: 64 problems"
    store.save(p)
    assert _call(f"{url}/studio/retry/test-channel/stuck", {})[0] == 303
    assert store.get("stuck").status == "working"
    assert "retry/test-channel/stuck" not in _call(url + "/studio/")[1].decode()


def test_the_studio_offers_a_retry_on_held_films(site):
    store, url = site
    p = store.create("stuck", TOPIC, "Stuck film")
    p.status, p.note = "held", "script: 64 problems"
    store.save(p)
    assert 'action="retry/test-channel/stuck"' in _call(url + "/studio/")[1].decode()


def test_the_two_other_thumbnails_are_shown_and_served_for_test_and_compare(site):
    store, url = site
    p = _ready(store)
    for n in ("thumb_2.jpg", "thumb_3.jpg"):
        (store.workdir(p) / n).write_bytes(b"\xff\xd8alt")
    code, body, _ = _call(url + "/studio/v/test-channel/a-film/thumb_2.jpg")
    assert code == 200 and body == b"\xff\xd8alt"
    assert _call(url + "/studio/v/test-channel/a-film/thumb_4.jpg")[0] == 404
    from studio.dashboard import view
    assert "v/test-channel/a-film/thumb_3.jpg" in view._alternates(store, p)


def test_the_other_titles_are_shown_for_test_and_compare(site):
    store, url = site
    p = _ready(store)
    p.steps["package"]["titles"] = ["Best <one>", "Second title", "Third title"]
    store.save(p)
    from studio.dashboard import view
    html = view._alternates(store, store.get(p.id))
    assert "Second title" in html and "Third title" in html and "Best" not in html
