"""The owner's Google Drive: where a finished film is kept for the owner to watch, so the server's disk holds only
work in progress (the owner, 11 November 2026). Signed in once, as the owner, with the narrowest scope: the studio sees
only the files it made itself."""
from pathlib import Path

from studio.core import jsonio, runtime

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER = "application/vnd.google-apps.folder"
FOLDER_NAME = "Studio films"
CHUNK = 64 * 1024 * 1024


class NotSignedIn(RuntimeError):
    """No Drive sign-in yet: the film goes on without its Drive copy."""


def token_path() -> Path:
    return runtime.cfg().secrets_dir / "drive" / "owner.json"


def auth_cli(client_secret: Path) -> Path:
    """Run once on a computer with a browser, signed in as the owner. Deploy copies the token to the server."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    creds = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES).run_local_server(port=0, prompt="consent", access_type="offline")
    p = token_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(creds.to_json())
    print("saved", p)
    return p


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    p = token_path()
    if not p.exists():
        raise NotSignedIn("no Drive sign-in yet (python -m studio drive-auth)")
    creds = Credentials.from_authorized_user_file(str(p))
    if not creds.valid:
        creds.refresh(Request())
        p.write_text(creds.to_json())
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _media(f: Path):
    from googleapiclient.http import MediaFileUpload
    return MediaFileUpload(str(f), mimetype="video/mp4", chunksize=CHUNK, resumable=True)


def _folder(files) -> str:
    """One folder for every film, made once and remembered."""
    path = runtime.cfg().data_dir / "drive.json"
    known = jsonio.read(path, {})
    if known.get("folder"):
        return known["folder"]
    q = f"name = '{FOLDER_NAME}' and mimeType = '{FOLDER}' and trashed = false"
    found = files.list(q=q, fields="files(id)", spaces="drive").execute().get("files", [])
    fid = found[0]["id"] if found else files.create(body={"name": FOLDER_NAME, "mimeType": FOLDER}, fields="id").execute()["id"]
    path.parent.mkdir(parents=True, exist_ok=True)
    jsonio.write(path, {**known, "folder": fid})
    return fid


def save(f: Path, name: str) -> dict:
    """Uploads f into the studio's folder (resumable, in chunks). Returns its id and the link the owner opens."""
    files = _service().files()
    req = files.create(body={"name": name, "parents": [_folder(files)]}, fields="id,webViewLink", media_body=_media(f))
    if not hasattr(req, "next_chunk"):
        out = req.execute()
    else:
        out = None
        while out is None:
            _, out = req.next_chunk(num_retries=5)
    return {"id": out["id"], "link": out.get("webViewLink", "")}


def delete(fid: str) -> None:
    from googleapiclient.errors import HttpError
    try:
        _service().files().delete(fileId=fid).execute()
    except HttpError as e:
        if getattr(e, "status_code", None) != 404 and getattr(e.resp, "status", None) != 404:  # already gone is done
            raise
