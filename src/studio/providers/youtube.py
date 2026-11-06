"""YouTube Data API for one channel at a time: one-time OAuth, resumable uploads, and publishing a ready production."""
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from studio.core.channel import Channel
from studio.providers import notify

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]
LOCK_STALE_S = 600  # a running upload touches its lock with every chunk; silence this long means it died


def auth_cli(channel: Channel) -> Path:
    """Run once per channel on a computer with a browser, signed in as that channel. Deploy copies the token to the VPS."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(channel.client_secret), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    p = channel.token_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(creds.to_json())
    print("saved", p)
    return p


def _service(channel: Channel):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    p = channel.token_path
    creds = Credentials.from_authorized_user_file(str(p), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        p.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(channel: Channel, path: Path, meta: dict, publish_at: datetime | None = None, on_chunk=None) -> str:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    # an unaudited project's uploads lock private, so it never asks for anything else
    status = {"privacyStatus": "public" if channel.audited and not publish_at else "private",
              "selfDeclaredMadeForKids": False, "containsSyntheticMedia": channel.synthetic_media, "embeddable": True}
    if channel.audited and publish_at:
        status["publishAt"] = publish_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    body = {"snippet": {"title": meta["title"], "description": meta.get("description", ""), "tags": meta.get("tags", []),
                        "categoryId": channel.category, "defaultLanguage": channel.language,
                        "defaultAudioLanguage": channel.language}, "status": status}
    yt = _service(channel)
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4"))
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


def set_thumbnail(channel: Channel, video_id: str, thumbnail: Path) -> None:
    """Best effort, after the video is safely recorded: a failure here must never cause a re-upload."""
    from googleapiclient.http import MediaFileUpload
    try:
        _service(channel).thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail), mimetype="image/jpeg")).execute()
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


def publish(store, p, progress=None) -> bool:
    """One upload per production, whoever asks (a slot or the dashboard): False while another is running."""
    lock = store.workdir(p) / "upload.lock"
    if not _take_lock(lock):
        return False
    try:
        fresh = store.get(p.id)  # the other one may have finished while this copy sat in memory
        p.steps, p.status = fresh.steps, fresh.status
        return _publish(store, p, lock, progress)
    finally:
        lock.unlink(missing_ok=True)


def _publish(store, p, lock: Path, progress) -> bool:
    """Upload a ready production. On failure it stays ready, and the owner hears about it once."""
    from google.auth.exceptions import GoogleAuthError
    from googleapiclient.errors import HttpError

    def on_chunk(done: float) -> None:
        os.utime(lock)
        if progress:
            progress(done)

    channel = store.channel
    m = p.steps["package"]
    wd = store.workdir(p)
    if "upload" in p.steps:  # uploaded before but not finished bookkeeping: never upload twice
        p.status = "published"
        store.save(p)
        return True
    try:
        yt_id = upload(channel, wd / "final.mp4", m, None, on_chunk=on_chunk)
    except (HttpError, GoogleAuthError, OSError, ValueError, KeyError) as e:
        p.fails += 1
        p.note = f"upload failed: {str(e)[:300]}"
        store.save(p)
        if p.fails == 1 or p.fails % 12 == 0:
            notify.send(f"Upload failed for \"{m['title']}\" ({channel.name}): {str(e)[:300]}\nIt stays ready; try again from the dashboard.")
        return False
    p.status, p.note, p.fails = "published", "", 0
    store.mark(p, "upload", video_id=yt_id, privacy="public" if channel.audited else "private",
               at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    thumb = wd / "thumb.jpg"
    if thumb.exists():
        set_thumbnail(channel, yt_id, thumb)
    notify.send(f"Published on {channel.name}: {m['title']}\nhttps://youtu.be/{yt_id}")
    return True
