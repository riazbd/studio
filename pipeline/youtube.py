"""Upload a finished film to the channel (resumable), unlisted, with its captions and thumbnail. Signed in once as
the owner (secrets/youtube/why-here.json)."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import env

_tok = {}


def _token():
    if _tok.get("exp", 0) > time.time() + 60:
        return _tok["t"]
    d = env()["youtube"]
    data = urllib.parse.urlencode({"client_id": d["client_id"], "client_secret": d["client_secret"],
                                   "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}).encode()
    r = json.load(urllib.request.urlopen(d.get("token_uri", "https://oauth2.googleapis.com/token"), data=data, timeout=60))
    _tok.update(t=r["access_token"], exp=time.time() + r.get("expires_in", 3600))
    return _tok["t"]


def _open(req, timeout=600):
    for attempt in range(6):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (500, 502, 503, 504) and attempt < 5:
                time.sleep(10 * 2 ** attempt); continue
            raise RuntimeError(f"YouTube {e.code}: {e.read()[:400]!r}")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < 5:
                time.sleep(10 * 2 ** attempt); continue
            raise


def upload(video, title, description, tags, privacy="unlisted"):
    meta = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:30], "categoryId": "24",
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "embeddable": True}}
    size = os.path.getsize(video)
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                                 data=json.dumps(meta).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + _token(), "Content-Type": "application/json; charset=UTF-8",
                                          "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    loc = _open(req).headers["Location"]
    chunk, pos = 64 * 1024 * 1024, 0
    with open(video, "rb") as f:
        while True:
            data = f.read(chunk)
            end = pos + len(data) - 1
            r = urllib.request.Request(loc, data=data, method="PUT",
                                       headers={"Authorization": "Bearer " + _token(), "Content-Length": str(len(data)),
                                                "Content-Range": f"bytes {pos}-{end}/{size}"})
            try:
                out = json.load(urllib.request.urlopen(r, timeout=900))
                return out["id"]
            except urllib.error.HTTPError as e:
                if e.code != 308:
                    raise RuntimeError(f"YouTube upload {e.code}: {e.read()[:400]!r}")
            pos = end + 1


def thumbnail(video_id, jpg):
    try:
        req = urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
                                     data=open(jpg, "rb").read(), method="POST",
                                     headers={"Authorization": "Bearer " + _token(), "Content-Type": "image/jpeg"})
        _open(req, timeout=120)
        return True
    except Exception as e:                      # custom thumbnails need a verified channel: not fatal
        print("thumbnail not set:", str(e)[:200], flush=True)
        return False


def captions(video_id, srt_path, name="English"):
    try:
        boundary = "studio_srt_boundary"
        meta = json.dumps({"snippet": {"videoId": video_id, "language": "en", "name": name, "isDraft": False}})
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + open(srt_path, "rb").read() + f"\r\n--{boundary}--".encode()
        req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet",
                                     data=body, method="POST",
                                     headers={"Authorization": "Bearer " + _token(), "Content-Type": f"multipart/related; boundary={boundary}"})
        _open(req, timeout=120)
        return True
    except Exception as e:
        print("captions not added:", str(e)[:200], flush=True)
        return False
