"""YouTube for one channel at a time: sign-in, private uploads, going public, deleting, and the reporting jobs."""
import functools
import time
from pathlib import Path

from studio.core.channel import Channel
from studio.core.errors import QuotaExhausted

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/youtube.force-ssl",  # captions and comments need it
          "https://www.googleapis.com/auth/yt-analytics.readonly", "https://www.googleapis.com/auth/yt-analytics-monetary.readonly"]
SERVER_RETRIES = 4
QUOTA_REASONS = ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "uploadLimitExceeded")


def spent(e: Exception) -> bool:
    """YouTube saying the day's quota is used up: a reason to wait for the reset, never a fault in the video."""
    return any(r in str(e) or r in str(getattr(e, "content", b"")) for r in QUOTA_REASONS)


def _waits_on_quota(fn):
    @functools.wraps(fn)
    def run(*a, **k):
        try:
            return fn(*a, **k)
        except QuotaExhausted:
            raise
        except Exception as e:
            if spent(e):
                raise QuotaExhausted(f"YouTube's daily quota is used up ({fn.__name__}); it resets at midnight Pacific time") from e
            raise
    return run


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


def _credentials(channel: Channel):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    p = channel.token_path
    # no scopes passed: a refresh asking for more than the token was granted fails outright
    creds = Credentials.from_authorized_user_file(str(p))
    if not creds.valid:
        creds.refresh(Request())
        p.write_text(creds.to_json())
    return creds


def _service(channel: Channel):
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=_credentials(channel), cache_discovery=False)


def _reporting(channel: Channel):
    from googleapiclient.discovery import build
    return build("youtubereporting", "v1", credentials=_credentials(channel), cache_discovery=False)


def _status(channel: Channel, privacy: str) -> dict:
    return {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": channel.synthetic_media, "embeddable": True}


@_waits_on_quota
def upload(channel: Channel, path: Path, meta: dict, on_chunk=None) -> str:
    """Always private: nothing reaches the public before the owner approves it."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    body = {"snippet": {"title": meta["title"], "description": meta.get("description", ""), "tags": meta.get("tags", []),
                        "categoryId": channel.category, "defaultLanguage": channel.language,
                        "defaultAudioLanguage": channel.language}, "status": _status(channel, "private")}
    if meta.get("localizations"):  # the title and description in other languages, shown to viewers who use them
        body["localizations"] = meta["localizations"]
    req = _service(channel).videos().insert(part="snippet,status,localizations" if meta.get("localizations") else "snippet,status", body=body,
                                            media_body=MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4"))
    resp, tries = None, 0
    while resp is None:
        try:
            sent, resp = req.next_chunk()
            if sent and on_chunk:
                on_chunk(sent.progress())
        except HttpError as e:
            if e.resp.status < 500 or tries >= SERVER_RETRIES:
                raise
            tries += 1
            time.sleep(2 ** tries)
    return resp["id"]


@_waits_on_quota
def make_public(channel: Channel, video_id: str) -> None:
    """Asks YouTube, then reads the answer back: a reply saying yes is not the same as the video being public."""
    yt = _service(channel)
    yt.videos().update(part="status", body={"id": video_id, "status": _status(channel, "public")}).execute()
    got = yt.videos().list(part="status", id=video_id).execute()["items"][0]["status"]["privacyStatus"]
    if got != "public":
        raise RuntimeError(f"{video_id} is still {got} after asking for public")


def channel_stats(channel: Channel) -> dict:
    """The channel's own public numbers: one unit of quota."""
    it = _service(channel).channels().list(part="snippet,statistics", mine=True).execute()["items"][0]
    st = it["statistics"]
    return {"title": it["snippet"]["title"], "subscribers": int(st.get("subscriberCount", 0)), "views": int(st.get("viewCount", 0)),
            "videos": int(st.get("videoCount", 0)), "thumb": it["snippet"].get("thumbnails", {}).get("default", {}).get("url", "")}


@_waits_on_quota
def processing(channel: Channel, video_id: str) -> dict:
    """How far YouTube has got with an upload: upload status, processing status, and whether HD is out yet. One unit."""
    it = _service(channel).videos().list(part="status,processingDetails,contentDetails", id=video_id).execute()["items"][0]
    return {"upload": it["status"].get("uploadStatus", ""), "processing": it.get("processingDetails", {}).get("processingStatus", ""),
            "definition": it.get("contentDetails", {}).get("definition", "")}


@_waits_on_quota
def delete(channel: Channel, video_id: str) -> None:
    _service(channel).videos().delete(id=video_id).execute()


@_waits_on_quota
def set_thumbnail(channel: Channel, video_id: str, thumbnail: Path) -> bool:
    """True once set. False when YouTube refuses it (an unverified channel); a spent quota is a wait."""
    from googleapiclient.http import MediaFileUpload
    try:
        _service(channel).thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail), mimetype="image/jpeg")).execute()
        return True
    except Exception as e:  # noqa: BLE001 - a refusal, or the network blinked; the wrapper turns a spent quota into a wait
        if spent(e):
            raise
        print("thumbnail not set:", e)
        return False


def set_branding(channel: Channel, description: str, keywords: str, banner: Path | None = None) -> dict:
    """The channel's About text, keywords and banner. The name, handle and picture can only be changed in YouTube Studio.
    brandingSettings is replaced whole, so what is there is read first and only these fields change."""
    from googleapiclient.http import MediaFileUpload
    yt = _service(channel)
    item = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    branding = item.get("brandingSettings", {})
    branding.setdefault("channel", {}).update({"description": description, "keywords": keywords})
    if banner:
        url = yt.channelBanners().insert(media_body=MediaFileUpload(str(banner), mimetype="image/jpeg")).execute()["url"]
        branding.setdefault("image", {})["bannerExternalUrl"] = url
    yt.channels().update(part="brandingSettings", body={"id": item["id"], "brandingSettings": branding}).execute()
    return branding


@_waits_on_quota
def set_captions(channel: Channel, video_id: str, srt: Path, language: str = "en") -> bool:
    """Exact captions from the script (400 units). True once set; False on a refusal (YouTube's own captions remain)."""
    from googleapiclient.http import MediaFileUpload
    try:
        _service(channel).captions().insert(part="snippet", body={"snippet": {"videoId": video_id, "language": language, "name": "", "isDraft": False}},
                                            media_body=MediaFileUpload(str(srt), mimetype="application/octet-stream")).execute()
        return True
    except Exception as e:  # noqa: BLE001 - a refusal, such as a token without the captions scope
        if spent(e):
            raise
        print("captions not set:", e)
        return False


def ensure_report_jobs(channel: Channel) -> list[str]:
    """One reporting job per report type. A new job only reaches 30 days back, so these must exist before the data matters."""
    yt = _reporting(channel)
    have = {j["reportTypeId"] for j in yt.jobs().list().execute().get("jobs", [])}
    made = []
    for kind in yt.reportTypes().list().execute().get("reportTypes", []):
        if "deprecateTime" not in kind and kind["id"] not in have:
            yt.jobs().create(body={"reportTypeId": kind["id"], "name": kind["id"]}).execute()
            made.append(kind["id"])
    return made


def new_reports(channel: Channel, since: dict[str, str]) -> list[dict]:
    """Report files YouTube made since the last fetch, per job: [{"type", "created", "start", "url"}]. since maps a
    report type to the createTime of the newest file already kept."""
    yt = _reporting(channel)
    out = []
    for job in yt.jobs().list().execute().get("jobs", []):
        kind, token = job["reportTypeId"], None
        while True:
            args = {"jobId": job["id"], **({"createdAfter": since[kind]} if since.get(kind) else {}), **({"pageToken": token} if token else {})}
            page = yt.jobs().reports().list(**args).execute()
            out += [{"type": kind, "created": r["createTime"], "start": r["startTime"], "url": r["downloadUrl"]} for r in page.get("reports", [])]
            token = page.get("nextPageToken")
            if not token:
                break
    return out


def download_report(channel: Channel, url: str) -> bytes:
    from google.auth.transport.requests import AuthorizedSession
    r = AuthorizedSession(_credentials(channel)).get(url, timeout=120)
    r.raise_for_status()
    return r.content


@_waits_on_quota
def add_to_playlist(channel: Channel, title: str, description: str, video_id: str, known: dict) -> dict:
    """Puts the video in the series playlist called title, making the playlist the first time. known maps titles to
    playlist ids and is returned updated. A private video in a public playlist shows once it goes public."""
    yt = _service(channel)
    pid = known.get(title)
    if not pid:
        made = yt.playlists().insert(part="snippet,status", body={"snippet": {"title": title, "description": description,
                                     "defaultLanguage": channel.language}, "status": {"privacyStatus": "public"}}).execute()
        pid = known[title] = made["id"]
    yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    return known

