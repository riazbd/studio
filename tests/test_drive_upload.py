"""Offline check of drive.put: an upload whose session Drive has dropped (410 Gone / 404) starts over with a new
session (ep015, 8 Dec 2026: the images job stopped on "Drive upload 410" with the pictures half sent).

Run: python tests/test_drive_upload.py
"""
import io
import json
import os
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import drive


class Resp:
    def __init__(self, body=b"", headers=None):
        self.body, self.headers = body, headers or {}

    def read(self, *a):
        return self.body


sessions, puts = [], []


def fake_req(method, url, body=None, headers=None, raw=False, timeout=300):
    sessions.append(method)
    return Resp(headers={"Location": f"https://upload/session{len(sessions)}"})


def make_open(fail_code):
    def fake_open(req, timeout=None):
        puts.append((req.full_url, req.data))
        if req.full_url.endswith("session1"):
            raise urllib.error.HTTPError(req.full_url, fail_code, "gone", {}, io.BytesIO(b'{"error": "internal"}'))
        return Resp(json.dumps({"id": "new-file"}).encode())
    return fake_open


src = os.path.join(tempfile.mkdtemp(), "cands__scene_002_s2.png")
with open(src, "wb") as f:
    f.write(b"x" * 1000)
drive._req = fake_req
drive.time.sleep = lambda s: None

for code in (410, 404):
    sessions.clear(); puts.clear()
    drive.urllib.request.urlopen = make_open(code)
    assert drive.put(src, "fid", existing={}) == "new-file"
    assert sessions == ["POST", "POST"], sessions
    assert [u for u, _ in puts] == ["https://upload/session1", "https://upload/session2"], puts
    assert puts[1][1] == b"x" * 1000                 # the whole file again, from its first byte
    print(f"PASS an upload session Drive dropped ({code}) is started over")


def always_gone(req, timeout=None):
    puts.append(req.full_url)
    raise urllib.error.HTTPError(req.full_url, 410, "gone", {}, io.BytesIO(b""))


sessions.clear(); puts.clear()
drive.urllib.request.urlopen = always_gone
try:
    drive.put(src, "fid", existing={})
    raise AssertionError("an upload Drive keeps dropping must fail in the end")
except RuntimeError as e:
    assert "410" in str(e)
assert 2 <= len(sessions) <= 5, sessions
print("PASS an upload Drive keeps dropping fails after a few fresh starts, not forever")

print("\nALL DRIVE UPLOAD TESTS PASSED")
