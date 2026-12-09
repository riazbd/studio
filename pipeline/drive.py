"""The owner's Google Drive is the studio's only store: every step reads its inputs from the episode's folder and puts
its results back, so no server keeps any media. Signed in once as the owner (scope drive.file: the studio sees only
what it made). Plain REST, no client library.
Layout:  Studio/series/...   Studio/<episode>/<file>   (sub-paths are flattened: voice/scene_001.wav -> voice__scene_001.wav)"""
import json
import mimetypes
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from .config import env

API = "https://www.googleapis.com/drive/v3/files"
UP = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
_tok = {}


def _token():
    if _tok.get("exp", 0) > time.time() + 60:
        return _tok["t"]
    d = env()["drive"]
    data = urllib.parse.urlencode({"client_id": d["client_id"], "client_secret": d["client_secret"],
                                   "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}).encode()
    r = json.load(urllib.request.urlopen(d.get("token_uri", "https://oauth2.googleapis.com/token"), data=data, timeout=60))
    _tok.update(t=r["access_token"], exp=time.time() + r.get("expires_in", 3600))
    return _tok["t"]


def _req(method, url, body=None, headers=None, raw=False, timeout=300):
    for attempt in range(6):
        h = {"Authorization": "Bearer " + _token(), **(headers or {})}
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, data=body, method=method, headers=h), timeout=timeout)
            return r if raw else (json.load(r) if r.length != 0 else {})
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 5:
                time.sleep(5 * 2 ** attempt); continue
            raise RuntimeError(f"Drive {method} {e.code}: {e.read()[:300]!r}")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < 5:
                time.sleep(5 * 2 ** attempt); continue
            raise


def _q(q):
    out, page = {}, None
    while True:
        p = {"q": q, "fields": "nextPageToken,files(id,name,size)", "pageSize": 1000, "spaces": "drive"}
        if page:
            p["pageToken"] = page
        r = _req("GET", API + "?" + urllib.parse.urlencode(p))
        for f in r.get("files", []):
            out[f["name"]] = f
        page = r.get("nextPageToken")
        if not page:
            return out


def folder(name, parent=None):
    """Find or make a folder (by name, under parent or at the top)."""
    q = f"name = '{name}' and mimeType = '{FOLDER}' and trashed = false" + (f" and '{parent}' in parents" if parent else "")
    found = _q(q)
    if found:
        return found[name]["id"]
    body = {"name": name, "mimeType": FOLDER, **({"parents": [parent]} if parent else {})}
    return _req("POST", API + "?fields=id", body)["id"]


def find(name, parent=None):
    """A folder's id (by name, under parent or at the top), or None: never makes one."""
    q = f"name = '{name}' and mimeType = '{FOLDER}' and trashed = false" + (f" and '{parent}' in parents" if parent else "")
    f = _q(q).get(name)
    return f["id"] if f else None


def delete(file_id):
    """Delete for good (a folder with everything in it), not to the bin: the point is to free the space."""
    _req("DELETE", f"{API}/{file_id}")


def root():
    return folder("Studio")


def ls(fid):
    """{name: {id, size}} of the files in a folder."""
    return _q(f"'{fid}' in parents and trashed = false")


def flat(rel):
    return rel.replace("\\", "/").replace("/", "__")


class _Dropped(Exception):
    pass


def put(local, fid, name=None, existing=None, starts=4):
    """Upload (resumable) into folder fid, replacing a file of the same name. A session Drive drops mid-way
    (410 Gone or 404: ep015, 8 Dec 2026) cannot be resumed; the file is sent again from the start in a new one."""
    for n in range(starts):
        try:
            return _put(local, fid, name, existing)
        except _Dropped as e:
            if n == starts - 1:
                raise RuntimeError(f"Drive upload {e}") from None
            time.sleep(5 * 2 ** n)


def _put(local, fid, name, existing):
    name = name or os.path.basename(local)
    have = (existing if existing is not None else ls(fid)).get(name)
    size = os.path.getsize(local)
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if have:
        url = f"{UP}/{have['id']}?uploadType=resumable&fields=id"
        meta, method = {}, "PATCH"
    else:
        url = f"{UP}?uploadType=resumable&fields=id"
        meta, method = {"name": name, "parents": [fid]}, "POST"
    r = _req(method, url, meta, headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(size)}, raw=True)
    loc = r.headers["Location"]
    chunk = 32 * 1024 * 1024
    with open(local, "rb") as f:
        pos = 0
        while True:
            data = f.read(chunk)
            end = pos + len(data) - 1
            h = {"Content-Length": str(len(data)), "Content-Range": f"bytes {pos}-{end}/{size}" if data else f"bytes */{size}"}
            for attempt in range(6):
                try:
                    rr = urllib.request.urlopen(urllib.request.Request(loc, data=data, method="PUT", headers=h), timeout=600)
                    return json.load(rr)["id"]
                except urllib.error.HTTPError as e:
                    if e.code == 308:
                        break
                    if e.code in (500, 502, 503, 504) and attempt < 5:
                        time.sleep(5 * 2 ** attempt); continue
                    if e.code in (404, 410):
                        raise _Dropped(f"{e.code}: {e.read()[:200]!r}")
                    raise RuntimeError(f"Drive upload {e.code}: {e.read()[:200]!r}")
                except (urllib.error.URLError, TimeoutError, ConnectionError):
                    if attempt < 5:
                        time.sleep(5 * 2 ** attempt); continue
                    raise
            pos = end + 1


def get(file_id, local):
    os.makedirs(os.path.dirname(os.path.abspath(local)), exist_ok=True)
    r = _req("GET", f"{API}/{file_id}?alt=media", raw=True, timeout=600)
    with open(local + ".part", "wb") as f:
        while True:
            b = r.read(8 * 1024 * 1024)
            if not b:
                break
            f.write(b)
    os.replace(local + ".part", local)
    return local


def get_json(fid, name, default=None):
    f = ls(fid).get(name)
    if not f:
        return default
    r = _req("GET", f"{API}/{f['id']}?alt=media", raw=True)
    return json.loads(r.read().decode("utf-8"))


def put_json(fid, name, obj):
    import tempfile
    p = os.path.join(tempfile.gettempdir(), f"_drive_{os.getpid()}_{name}")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    try:
        return put(p, fid, name)
    finally:
        os.remove(p)


def pull(fid, local_dir, prefixes=None):
    """Download every file of the folder (or those whose flattened name starts with a prefix), unflattening paths."""
    got = []
    for name, f in ls(fid).items():
        if prefixes and not any(name.startswith(p) for p in prefixes):
            continue
        dest = os.path.join(local_dir, *name.split("__"))
        if os.path.exists(dest) and f.get("size") and os.path.getsize(dest) == int(f["size"]):
            continue
        get(f["id"], dest); got.append(name)
    return got


def push(fid, local_dir, rels):
    have = ls(fid)
    for rel in rels:
        put(os.path.join(local_dir, rel), fid, flat(rel), existing=have)


def link(file_id):
    return f"https://drive.google.com/file/d/{file_id}/view"
