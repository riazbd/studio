"""Gemini, best model only, every key in turn. The owner keeps several keys (one per Google project) to stretch the
free allowance: a key that hits a per-minute limit rests for the delay Google gives; a key out of its daily allowance
rests until midnight Pacific; a key with no quota in its region, or one Google refuses, is dropped for the session.
When no key can answer within the step's time budget, QuotaWait/StepTimeout is raised: the step saves its progress and
the orchestrator starts it again later. Limits are per Google project, so two keys of one project simply both rest."""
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
MAX_5XX = 4                  # 5xx/network failures in one call before giving up (or waiting for the daily reset)


class QuotaWait(Exception):
    def __init__(self, ready_at, model):
        super().__init__(f"{model}: every key is out of allowance until {datetime.fromtimestamp(ready_at, timezone.utc):%Y-%m-%d %H:%M} UTC")
        self.ready_at, self.model = ready_at, model


class Refused(Exception):
    """The model answered with nothing usable (safety block, empty answer)."""


class StepTimeout(Exception):
    """The step used its whole time budget; the kernel stops and the orchestrator retries it."""


_deadline = None


def set_deadline(seconds):
    """Give this step a wall-clock budget; a stuck model can no longer hold a kernel for hours."""
    global _deadline
    _deadline = time.time() + seconds if seconds else None


def log(*a):
    print("gem", time.strftime("%H:%M:%S"), *a, flush=True)


_labels = {}


def _ensure_labels():
    """Number the keys once, before any rotation, so the logs always name the same key."""
    if not _labels:
        for i, key in enumerate(env()["GEMINI_KEYS"], 1):
            _labels[key] = i


def _key_no(k):
    return _labels.get(k, "?")


def _rotate(k):
    ks = env()["GEMINI_KEYS"]
    if k in ks:
        ks.append(ks.pop(ks.index(k)))


def _classify_429(text):
    """What a 429 means for this key: 'zero' (no quota in this region), 'daily' (out until midnight Pacific)
    or 'minute' (a short rest)."""
    if re.search(r'"quota_limit_value"\s*:\s*"0(?:\.0+)?"', text):
        return "zero"
    if re.search(r"per day|PerDay|RequestsPerDay", text, re.I):
        return "daily"
    return "minute"


def _daily_ready(model, now):
    """The earliest daily reset, if a live key is resting that long."""
    return min((t for (k, m), t in _rest.items() if k not in _dead and m == model and t - now > LONG_WAIT), default=None)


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
    _ensure_labels()
    tries_5xx = 0
    while True:
        now = time.time()
        if _deadline and now > _deadline:
            raise StepTimeout(f"{model}: the step's time budget is spent")
        keys = _keys()
        if not keys:
            raise RuntimeError("no working Gemini key: every key was refused or has no quota")
        free = [k for k in keys if _rest.get((k, model), 0) <= now]
        if not free:
            ready = min(_rest.get((k, model), 0) for k in keys)
            if ready - now > LONG_WAIT:
                raise QuotaWait(ready, model)
            nap = max(1.0, ready - now)
            if _deadline:
                nap = min(nap, max(1.0, _deadline - now))       # wake at the budget, not after it
            time.sleep(nap)
            continue
        k = free[0]
        call_timeout = max(10, min(timeout, int(_deadline - now))) if _deadline else timeout
        req = urllib.request.Request(URL.format(m=model), data=json.dumps(body).encode(),
                                     headers={"x-goog-api-key": k, "Content-Type": "application/json"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=call_timeout))
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code == 429:
                kind = _classify_429(text)
                if kind == "zero":                       # this project has no quota in its region at all
                    _dead.add(k)
                    log(f"{model}: key {_key_no(k)} has no quota in its region; dropped")
                elif kind == "daily":                    # out until midnight Pacific, not a per-minute wait
                    _rest[(k, model)] = pacific_midnight()
                    log(f"{model}: key {_key_no(k)} is out for the day; rests until the Pacific midnight")
                else:
                    m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', text)
                    wait = float(m.group(1)) + 1 if m else 60
                    _rest[(k, model)] = now + wait
                    log(f"{model}: key {_key_no(k)} is rate-limited; rests {wait:.0f}s")
                _rotate(k)
                continue
            if e.code in (401, 403) and ("PERMISSION_DENIED" in text or "API_KEY_INVALID" in text):
                _dead.add(k)
                log(f"{model}: key {_key_no(k)} is refused ({e.code}); dropped")
                continue
            if e.code in (500, 502, 503, 504):
                tries_5xx += 1
                if tries_5xx > MAX_5XX:
                    ready = _daily_ready(model, now)
                    if ready:                            # the other key is only waiting for its daily reset
                        raise QuotaWait(ready, model)
                    raise RuntimeError(f"Gemini {model} is unavailable (HTTP {e.code} after {MAX_5XX} tries): {text[:300]}")
                wait = min(15 * tries_5xx, 180)
                _rest[(k, model)] = now + wait
                _rotate(k)
                log(f"{model}: key {_key_no(k)} got {e.code}; rests {wait}s ({tries_5xx}/{MAX_5XX})")
                continue
            raise RuntimeError(f"Gemini {model} HTTP {e.code}: {text[:300]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            tries_5xx += 1
            if tries_5xx > MAX_5XX:
                ready = _daily_ready(model, now)
                if ready:
                    raise QuotaWait(ready, model)
                raise
            wait = min(15 * tries_5xx, 180)
            _rest[(k, model)] = now + wait
            _rotate(k)
            log(f"{model}: key {_key_no(k)} network error ({type(e).__name__}); rests {wait}s ({tries_5xx}/{MAX_5XX})")
            continue
        _rotate(k)                                      # spread the load over every project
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
