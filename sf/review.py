"""The director's review: Gemini watches the finished video (Files API, free tier) and returns scores and
timestamped problems, which are mapped back to beats; ffmpeg checks for black and frozen stretches."""
import re
import subprocess
import time
from pathlib import Path

import requests

from sf import llm, runtime
from sf.llm import LLMError, QuotaExhausted  # noqa: F401 - re-exported for callers

API = "https://generativelanguage.googleapis.com"
SEVERE = {"high", "medium"}


class Rejected(RuntimeError):
    """The film scored too low to publish, even after the redo."""


def parse_ts(text) -> float | None:
    """'1:02', '00:01:05', '75', '0:07.5' -> seconds."""
    if isinstance(text, (int, float)):
        return float(text)
    m = re.fullmatch(r"\s*(?:(\d+):)?(?:(\d+):)?(\d+(?:\.\d+)?)\s*", str(text or ""))
    if not m:
        return None
    a, b, c = m.groups()
    parts = [float(x) for x in (a, b) if x is not None] + [float(c)]
    sec = 0.0
    for x in parts:
        sec = sec * 60 + x
    return sec


def beats_at(problems: list[dict], windows, lead: float, story: float, ids: list[str] | None = None) -> list[str]:
    """Beat ids under the serious problems; anything in the bumper or end screen maps to no beat."""
    ids = ids or [f"b{i + 1}" for i in range(len(windows))]
    out = []
    for p in problems or []:
        if str(p.get("severity", "medium")).lower() not in SEVERE:
            continue
        s = parse_ts(p.get("start"))
        if s is None:
            continue
        e = parse_ts(p.get("end")) or s + 1.0
        s, e = s - lead, max(s, e) - lead
        if e < 0 or s > story:
            continue
        for bid, (ws, we) in zip(ids, windows):
            if ws < e and we > max(0.0, s) and bid not in out:
                out.append(bid)
    return out


def _headers():
    return {"x-goog-api-key": runtime.cfg().gemini_key}


def _upload(path: Path) -> dict:
    data = Path(path).read_bytes()
    r = requests.post(f"{API}/upload/v1beta/files", headers={
        **_headers(), "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Length": str(len(data)), "X-Goog-Upload-Header-Content-Type": "video/mp4",
        "Content-Type": "application/json"}, json={"file": {"display_name": Path(path).name}}, timeout=60)
    url = r.headers.get("x-goog-upload-url")
    if not url:
        raise LLMError(f"gemini upload start {r.status_code}: {r.text[:200]}")
    r = requests.post(url, headers={"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize"},
                      data=data, timeout=1800)
    f = r.json().get("file") or {}
    for _ in range(120):
        if f.get("state") != "PROCESSING":
            break
        time.sleep(5)
        f = requests.get(f"{API}/v1beta/{f['name']}", headers=_headers(), timeout=60).json()
    if f.get("state") != "ACTIVE":
        raise LLMError(f"gemini file not ready: {f.get('state')}")
    return f


def num(x, default=10.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


CLIP_PROMPT = """TASK: clip_check
This is one shot of a hand-painted animated film, shown frame by frame. The intended motion: "{intent}".
Look at every frame like a strict animation supervisor. Any of these is a failure (score 4 or less):
a face, body, hand or animal that melts, smears, warps or changes shape; a character that splits, doubles or
appears twice; limbs that appear, vanish or merge; a character turning into another (other breed, face, clothes);
objects that morph; smoke or steam that blends into a face; a sudden flash, jump or glitch.
Otherwise score 7-10 by how clean and natural the motion is.
Return JSON {{"score": 1-10, "problems": ["..."]}}"""


def clip_check(path: Path, intent: str) -> dict:
    """Gemini watches one clip at 8 fps and scores morphing, melting and duplication."""
    return watch(path, CLIP_PROMPT.format(intent=intent.replace('"', "'")), fps=8)


def watch(path: Path, text: str, fps: float | None = None) -> dict:
    """Upload the video, ask every Gemini model in turn (overload rounds like llm.complete), delete the upload."""
    f = _upload(path)
    try:
        part = {"file_data": {"mime_type": "video/mp4", "file_uri": f["uri"]}}
        if fps:
            part["video_metadata"] = {"fps": fps}
        body = {"contents": [{"parts": [part, {"text": text}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
        quota = False
        for rnd in range(llm.GEMINI_ROUNDS):
            for model in llm.GEMINI_MODELS:
                r = requests.post(f"{API}/v1beta/models/{model}:generateContent", headers=_headers(), json=body,
                                  timeout=600)
                if r.status_code == 200:
                    cands = r.json().get("candidates") or []
                    if cands:
                        out = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", [])
                                      if not p.get("thought"))
                        return llm.parse_json(out)
                quota = quota or r.status_code == 429
            time.sleep(30 * (rnd + 1))
        if quota:
            raise QuotaExhausted("gemini video review: daily quota used up")
        raise LLMError("gemini video review: no model answered")
    finally:
        requests.delete(f"{API}/v1beta/{f['name']}", headers=_headers(), timeout=60)


def _ffmpeg() -> str | None:
    import shutil
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return None


def auto_checks(path: Path, skip_until: float = 0.0, skip_after: float | None = None) -> dict:
    """Black frames (>= 1 s) and frozen picture (>= 4 s) outside the bumper and end screen."""
    exe = _ffmpeg()
    if not exe:
        return {"black": [], "freeze": [], "skipped": "no ffmpeg"}
    r = subprocess.run([exe, "-v", "info", "-i", str(path), "-an", "-vf",
                        "blackdetect=d=1:pix_th=0.06,freezedetect=n=0.002:d=4", "-f", "null", "-"],
                       capture_output=True, text=True)
    black = [float(x) for x in re.findall(r"black_start:([\d.]+)", r.stderr)]
    freeze = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]

    def inside(t):
        return t >= skip_until and (skip_after is None or t < skip_after)
    return {"black": [t for t in black if inside(t)], "freeze": [t for t in freeze if inside(t)]}
