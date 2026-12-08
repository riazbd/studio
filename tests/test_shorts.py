"""Offline checks for the Shorts: a real ffmpeg cut of a tiny film, the metadata, and a single upload per slot.

Run: python tests/test_shorts.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import shorts


class FakeEp:
    def __init__(self, root):
        self.name, self.dir, self.fid = "ep001", str(root), "fid"
        self.pushed = []

    def path(self, rel):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def load_json(self, rel, default=None):
        p = os.path.join(self.dir, rel)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default

    def save_json(self, rel, obj):
        json.dump(obj, open(self.path(rel), "w", encoding="utf-8"), indent=1)
        self.pushed.append(rel)

    def push(self, *rels):
        self.pushed.extend(rels)

    def pull(self, *prefixes):
        pass


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", path], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return d["streams"][0]["width"], d["streams"][0]["height"], float(d["format"]["duration"])


root = Path(tempfile.mkdtemp(prefix="shorttest_"))
film = str(root / "film.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=60",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=60", "-c:v", "libx264", "-preset", "ultrafast",
                "-crf", "30", "-c:a", "aac", "-shortest", film], check=True)

ep = FakeEp(root)
plan = {"title": "A Test Film", "scenes": [{"id": i, "text": f"Scene {i} begins here. Then something turns."} for i in range(1, 11)]}
meta = {"description": "A small test story.", "tags": ["test", "story"]}
shots = [{"name": f"scene_{i:03d}", "start": (i - 1) * 6.0, "dur": 6.0} for i in range(1, 11)]

old = shorts.SHORT_SECONDS
shorts.SHORT_SECONDS = 6                       # keep the test's encode small; the real cut is 50 s
try:
    data = shorts.make(ep, plan, meta, shots, film, "https://youtu.be/long", lambda *a: None)
finally:
    shorts.SHORT_SECONDS = old

assert len(data["items"]) == 4, data
for item in data["items"]:
    p = os.path.join(ep.dir, item["file"])
    assert os.path.exists(p), p
    w, h, dur = probe(p)
    assert (w, h) == (1080, 1920), (w, h)
    assert 5.4 <= dur <= 7.0, dur
    assert item["title"].endswith("#shorts") and len(item["title"]) <= 100
    assert "Watch the full story: https://youtu.be/long" in item["description"]
    assert "shorts" in item["tags"]
assert os.path.exists(os.path.join(ep.dir, "shorts.json"))
assert {i["slot"] for i in data["items"]} == {1, 2, 3, 4}
print("PASS four 1080x1920 clips, titles, descriptions, shorts.json")

assert shorts._tags({"tags": "a, b"})[:2] == ["a", "b"]
assert shorts._tags({"tags": ["x"]})[0] == "x"
print("PASS tags accept a list or a string")

# a second make is a no-op
again = shorts.make(ep, plan, meta, shots, film, "https://youtu.be/long", lambda *a: None)
assert again == data
print("PASS made Shorts are kept")

# one upload per slot
sent = []
real = shorts.youtube.upload
shorts.youtube.upload = lambda *a, **k: sent.append((a, k)) or "vid123"
try:
    rec = shorts.upload(ep, {"slot": 2}, lambda *a: None)
    assert rec["id"] == "vid123" and rec["url"] == "https://youtu.be/vid123"
    assert len(sent) == 1 and sent[0][1]["privacy"] == "public"
    again = shorts.upload(ep, {"slot": 2}, lambda *a: None)
    assert again.get("already") is True and len(sent) == 1
finally:
    shorts.youtube.upload = real
print("PASS one public upload per slot (owner, 8 Dec 2026: everything is published from now on)")

# the channel's playlist follows the same rule: one made unlisted earlier is made public when next used
calls = []
def api(method, path, params=None, body=None):
    calls.append((method, path, body))
    if method == "GET":
        return {"items": [{"id": "PL1", "snippet": {"title": "Stories", "description": "d"}, "status": {"privacyStatus": "unlisted"}}]}
    return {"id": "PL1"}
real_api = shorts.youtube._api
shorts.youtube._api = api
try:
    assert shorts.youtube.playlist("Stories", "d", privacy="public") == "PL1"
    put = [c for c in calls if c[0] == "PUT"]
    assert len(put) == 1 and put[0][2]["status"]["privacyStatus"] == "public" and put[0][2]["snippet"]["title"] == "Stories"
    calls.clear()
    shorts.youtube.playlist("Stories", "d", privacy="unlisted")
    assert not [c for c in calls if c[0] == "PUT"]
finally:
    shorts.youtube._api = real_api
print("PASS an unlisted playlist is made public when the rule says public")

# an earlier upload is made public by changing only its privacy: the rest of its status is sent back as it was
calls = []
def api(method, path, params=None, body=None):
    calls.append((method, path, params, body))
    if method == "GET":
        return {"items": [{"id": "v1", "status": {"uploadStatus": "processed", "privacyStatus": "unlisted", "license": "youtube",
                                                  "embeddable": True, "publicStatsViewable": True, "madeForKids": False,
                                                  "selfDeclaredMadeForKids": False}}]}
    return {"id": "v1"}
shorts.youtube._api = api
try:
    assert shorts.youtube.set_privacy("v1", "public") is True
    put = [c for c in calls if c[0] == "PUT"][0]
    st_ = put[3]["status"]
    assert put[2]["part"] == "status" and put[3]["id"] == "v1" and st_["privacyStatus"] == "public"
    assert st_["embeddable"] is True and st_["selfDeclaredMadeForKids"] is False and "uploadStatus" not in st_ and "madeForKids" not in st_
    calls.clear()
    assert shorts.youtube.set_privacy("v1", "unlisted") is False and not [c for c in calls if c[0] == "PUT"]
finally:
    shorts.youtube._api = real_api
print("PASS an earlier upload is made public, the rest of its status unchanged")

print("\nALL SHORTS TESTS PASSED")
