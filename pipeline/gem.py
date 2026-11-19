"""Gemini, best model only, every key in turn. A key that hits a per-minute limit rests for the delay Google gives; a
key out of its daily allowance rests until midnight Pacific. When every key is out for the day, QuotaWait is raised
with the time the allowance comes back: the step saves its progress and the orchestrator starts it again then.
Limits are per Google project, so two keys of one project simply both rest."""
import base64
import io
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from .config import TEXT_MODEL, TTS_MODEL, VOICE, env

URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
LONG_WAIT = 20 * 60          # a rest longer than this ends the kernel's session instead of idling it


class QuotaWait(Exception):
    def __init__(self, ready_at, model):
        super().__init__(f"{model}: every key is out of allowance until {datetime.fromtimestamp(ready_at, timezone.utc):%Y-%m-%d %H:%M} UTC")
        self.ready_at, self.model = ready_at, model


class Refused(Exception):
    """The model answered with nothing usable (safety block, empty answer)."""


def pacific_midnight(now=None):
    now = now or time.time()
    pt = timezone(timedelta(hours=-8 if not _dst(now) else -7))
    t = datetime.fromtimestamp(now, pt)
    return (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() + 120


def _dst(now):
    try:
        from zoneinfo import ZoneInfo
        return bool(datetime.fromtimestamp(now, ZoneInfo("America/Los_Angeles")).dst())
    except Exception:
        return False


_rest = {}        # (key, model) -> epoch when it may be asked again
_dead = set()     # keys Google refuses outright


def _keys():
    return [k for k in env()["GEMINI_KEYS"] if k not in _dead]


def _call(model, body, timeout=600):
    tries_5xx = 0
    while True:
        now = time.time()
        free = [k for k in _keys() if _rest.get((k, model), 0) <= now]
        if not free:
            if not _keys():
                raise RuntimeError("no working Gemini key")
            ready = min(_rest.get((k, model), 0) for k in _keys())
            if ready - now > LONG_WAIT:
                raise QuotaWait(ready, model)
            time.sleep(max(1.0, ready - now))
            continue
        k = free[0]
        req = urllib.request.Request(URL.format(m=model), data=json.dumps(body).encode(),
                                     headers={"x-goog-api-key": k, "Content-Type": "application/json"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code == 429:
                m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', text)
                daily = re.search(r"PerDay|per day|RequestsPerDay", text, re.I)
                _rest[(k, model)] = pacific_midnight() if daily else now + (float(m.group(1)) + 1 if m else 60)
                # the key goes to the back of the line
                ks = env()["GEMINI_KEYS"]; ks.append(ks.pop(ks.index(k)))
                continue
            if e.code in (401, 403) and "PERMISSION_DENIED" in text or "API_KEY_INVALID" in text:
                _dead.add(k)
                continue
            if e.code in (500, 502, 503, 504) and tries_5xx < 8:
                tries_5xx += 1; time.sleep(15 * tries_5xx); continue
            raise RuntimeError(f"Gemini {model} HTTP {e.code}: {text[:300]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if tries_5xx < 8:
                tries_5xx += 1; time.sleep(15 * tries_5xx); continue
            raise
        ks = env()["GEMINI_KEYS"]; ks.append(ks.pop(ks.index(k)))       # spread the load over every project
        cands = r.get("candidates") or []
        if not cands or not cands[0].get("content", {}).get("parts"):
            raise Refused(json.dumps(r)[:300])
        return cands[0]["content"]["parts"]


def _jpeg(path_or_img, max_side=1536):
    from PIL import Image
    im = Image.open(path_or_img).convert("RGB") if isinstance(path_or_img, str) else path_or_img.convert("RGB")
    im.thumbnail((max_side, max_side))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}


def _json(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except Exception:
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def text(prompt, system=None, temperature=0.9, max_tokens=16000, json_mode=False, images=(), video=None):
    parts = [_jpeg(i) for i in images]
    if video:
        parts.append({"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(open(video, "rb").read()).decode()}})
    parts.append({"text": prompt})
    cfg = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    for attempt in range(3):
        out = "".join(p.get("text", "") for p in _call(TEXT_MODEL, body) if not p.get("thought"))
        if not json_mode:
            return out.strip()
        try:
            return _json(out)
        except Exception:
            if attempt == 2:
                raise
    return None


def tts(prompt, voice=VOICE):
    """-> mono float32 at 24 kHz."""
    import numpy as np
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    parts = _call(TTS_MODEL, body)
    pcm = base64.b64decode(next(p for p in parts if "inlineData" in p)["inlineData"]["data"])
    return np.frombuffer(pcm, "<i2").astype(np.float32) / 32768
