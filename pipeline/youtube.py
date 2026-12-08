"""The channel: upload a finished film (resumable), public, with its captions and thumbnail; keep the stories'
playlist; read how each video is watched (YouTube Analytics) so the next story learns from the audience. Signed in
once as the owner (secrets/youtube/why-here.json)."""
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
    title = " ".join(title.replace("<", "").replace(">", "").split())[:100]
    description = description.replace("<", "‹").replace(">", "›")[:4900]
    meta = {"snippet": {"title": title, "description": description, "tags": clean_tags(tags), "categoryId": "24",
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


def _api(method, path, params=None, body=None, base="https://www.googleapis.com/youtube/v3"):
    url = f"{base}/{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Authorization": "Bearer " + _token(), "Content-Type": "application/json; charset=UTF-8"})
    return json.load(_open(req, timeout=120))


_chan = {}


def channel():
    """-> {"id", "handle", "title"} of the signed-in channel."""
    if not _chan:
        it = _api("GET", "channels", {"part": "snippet", "mine": "true"})["items"][0]
        _chan.update(id=it["id"], handle=it["snippet"].get("customUrl", ""), title=it["snippet"]["title"])
    return _chan


def subscribe_url():
    c = channel()
    base = f"https://www.youtube.com/{c['handle']}" if c.get("handle") else f"https://www.youtube.com/channel/{c['id']}"
    return base + "?sub_confirmation=1"


def playlist(title, description="", privacy="unlisted"):
    """The channel's playlist with this title (made the first time)."""
    page = None
    while True:
        p = {"part": "snippet,status", "mine": "true", "maxResults": 50, **({"pageToken": page} if page else {})}
        r = _api("GET", "playlists", p)
        for it in r.get("items", []):
            if it["snippet"]["title"].strip().lower() == title.strip().lower():
                if privacy == "public" and it.get("status", {}).get("privacyStatus") != "public":
                    sn = it["snippet"]       # made unlisted while nothing was public (owner, 8 Dec 2026: now it is)
                    _api("PUT", "playlists", {"part": "snippet,status"},
                         {"id": it["id"], "snippet": {"title": sn["title"], "description": sn.get("description", "")},
                          "status": {"privacyStatus": "public"}})
                return it["id"]
        page = r.get("nextPageToken")
        if not page:
            break
    r = _api("POST", "playlists", {"part": "snippet,status"},
             {"snippet": {"title": title, "description": description[:4900], "defaultLanguage": "en"},
              "status": {"privacyStatus": privacy}})
    return r["id"]


READ_ONLY_STATUS = ("uploadStatus", "failureReason", "rejectionReason", "madeForKids")


def set_privacy(video_id, privacy):
    """Change an upload's privacy only (owner, 8 Dec 2026: the earlier unlisted ones made public). The rest of its
    status goes back as it was: fields left out of an update are reset. -> True if it changed."""
    items = _api("GET", "videos", {"part": "status", "id": video_id}).get("items", [])
    if not items:
        raise RuntimeError(f"video {video_id} not found")
    st = {k: v for k, v in items[0]["status"].items() if k not in READ_ONLY_STATUS}
    if st.get("privacyStatus") == privacy:
        return False
    st["privacyStatus"] = privacy
    st.pop("publishAt", None)
    _api("PUT", "videos", {"part": "status"}, {"id": video_id, "status": st})
    return True


def add_to_playlist(playlist_id, video_id, first=True):
    """Newest story first, so the playlist always opens on the latest one."""
    body = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
    if first:
        body["snippet"]["position"] = 0
    try:
        _api("POST", "playlistItems", {"part": "snippet"}, body)
    except RuntimeError as e:          # a playlist sorted automatically refuses a position
        if not first:
            raise
        print("playlist position refused, appended:", str(e)[:120], flush=True)
        add_to_playlist(playlist_id, video_id, first=False)


def comment(video_id, text):
    """A top-level comment from the channel itself (pinning it is not possible through the API)."""
    _api("POST", "commentThreads", {"part": "snippet"},
         {"snippet": {"videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text[:9000]}}}})


def stats(video_ids, days=90):
    """{video_id: {"views", "avg_pct", "avg_sec", "likes", "subs"}} from YouTube Analytics (empty if unavailable)."""
    if not video_ids:
        return {}
    end = time.strftime("%Y-%m-%d")
    start = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400))
    try:
        r = _api("GET", "reports", {"ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "video",
                                    "metrics": "views,averageViewPercentage,averageViewDuration,likes,subscribersGained",
                                    "filters": "video==" + ",".join(video_ids[:200]), "maxResults": 200},
                 base="https://youtubeanalytics.googleapis.com/v2")
    except Exception as e:
        print("analytics unavailable:", str(e)[:200], flush=True)
        return {}
    out = {}
    for row in r.get("rows", []) or []:
        vid, views, pct, sec, likes, subs = row
        out[vid] = {"views": int(views), "avg_pct": round(float(pct), 1), "avg_sec": int(sec), "likes": int(likes), "subs": int(subs)}
    return out


def clean_tags(tags, limit=480):
    """YouTube refuses the whole upload if the tags pass 500 characters (a tag with spaces counts its quotes)."""
    if isinstance(tags, str):
        tags = tags.split(",")
    out, n = [], 0
    for t in tags or []:
        t = " ".join(str(t).replace("<", "").replace(">", "").replace('"', "").lstrip("#").split())[:100]
        if not t or t.lower() in {o.lower() for o in out}:
            continue
        cost = len(t) + (2 if " " in t else 0) + (1 if out else 0)
        if n + cost > limit:
            continue
        out.append(t); n += cost
    return out
