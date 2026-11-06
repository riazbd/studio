"""YouTube Data API: one-time OAuth, resumable uploads, and publishing a ready video."""
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from sf import runtime, telegram

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]
CATEGORY_FILM = "1"
LOCK_STALE_S = 600  # a running upload touches its lock with every chunk; silence this long means it died


def _token_path() -> Path:
    return runtime.cfg().data_dir / "token.json"


def auth_cli(client_secret: str = "client_secret.json") -> Path:
    """Run once on a computer with a browser; copy data/token.json to the VPS (deploy.sh does it)."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(client_secret, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    p = _token_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(creds.to_json())
    print("saved", p)
    return p


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    p = _token_path()
    creds = Credentials.from_authorized_user_file(str(p), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        p.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(path: Path, meta: dict, publish_at: datetime | None = None, on_chunk=None) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    audited = runtime.cfg().audited
    status = {"privacyStatus": "public" if audited and not publish_at else "private",
              "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True, "embeddable": True}
    if audited and publish_at:
        status["publishAt"] = publish_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    body = {"snippet": {"title": meta["title"], "description": meta.get("description", ""),
                        "tags": meta.get("tags", []), "categoryId": CATEGORY_FILM, "defaultLanguage": "en",
                        "defaultAudioLanguage": "en"}, "status": status}
    yt = _service()
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True,
                                                        mimetype="video/mp4"))
    resp, tries = None, 0
    while resp is None:
        try:
            sent, resp = req.next_chunk()
            if sent and on_chunk:
                on_chunk(sent.progress())
        except HttpError as e:
            tries += 1
            if e.resp.status < 500 or tries > 4:
                raise
            time.sleep(2 ** tries)
    return resp["id"]


def set_thumbnail(video_id: str, thumbnail: Path) -> None:
    """Best effort, after the video is safely recorded: a failure here must never cause a re-upload."""
    from googleapiclient.http import MediaFileUpload
    try:
        _service().thumbnails().set(videoId=video_id,
                                    media_body=MediaFileUpload(str(thumbnail), mimetype="image/jpeg")).execute()
    except Exception as e:  # noqa: BLE001 - needs a verified channel, or the network blinked
        print("thumbnail not set:", e)


def _take_lock(lock: Path) -> bool:
    if lock.exists() and time.time() - lock.stat().st_mtime > LOCK_STALE_S:
        lock.unlink(missing_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def publish(store, v, progress=None) -> bool:
    """One upload per video, whoever asks (the slot or the dashboard): False while another is running."""
    lock = store.workdir(v) / "upload.lock"
    if not _take_lock(lock):
        return False
    try:
        fresh = store.get(v.id)  # the other one may have finished while this copy of v sat in memory
        v.steps, v.status = fresh.steps, fresh.status
        return _publish(store, v, lock, progress)
    finally:
        lock.unlink(missing_ok=True)


def _publish(store, v, lock: Path, progress) -> bool:
    """Upload a ready video. On failure it stays 'ready' for the next slot, and the owner hears about it once."""
    from google.auth.exceptions import GoogleAuthError
    from googleapiclient.errors import HttpError

    def on_chunk(done: float) -> None:
        os.utime(lock)
        if progress:
            progress(done)

    m = v.steps["meta"]
    wd = store.workdir(v)
    if "upload" in v.steps:  # uploaded before but not finished bookkeeping: never upload twice
        v.status = "published"
        store.save(v)
        return True
    film = v.steps.get("story", {}).get("teaser_of")
    if film:  # a trailer links to its film, which is out by now (tick never publishes it earlier)
        try:
            fid = store.get(film).steps.get("upload", {}).get("video_id")
        except (OSError, TypeError):
            fid = None
        if fid:
            m = {**m, "description": m["description"].replace("Full story on the channel.",
                                                              f"Full story: https://youtu.be/{fid}")}
    try:
        yt_id = upload(wd / "final.mp4", m, None, on_chunk=on_chunk)
    except (HttpError, GoogleAuthError, OSError, ValueError, KeyError) as e:
        v.fails += 1
        v.note = f"upload failed: {str(e)[:300]}"
        store.save(v)
        if v.fails == 1 or v.fails % 12 == 0:
            telegram.send(f"Upload failed for \"{m['title']}\" ({v.kind}): {str(e)[:300]}\nIt stays ready and will be "
                          "retried at the next check.")
        return False
    audited = runtime.cfg().audited
    v.status, v.note, v.fails = "published", "", 0
    store.mark(v, "upload", video_id=yt_id, privacy="public" if audited else "private",
               at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    thumb = wd / "thumb.jpg"
    if v.kind == "long" and thumb.exists():
        set_thumbnail(yt_id, thumb)
    if audited:
        telegram.send(f"Published {v.kind}: {m['title']}\nhttps://youtu.be/{yt_id}")
    else:
        telegram.send(f"Uploaded {v.kind} as PRIVATE (the API project isn't audited yet): {m['title']}\n"
                      f"Make it public in Studio: https://studio.youtube.com/video/{yt_id}/edit")
    return True
