"""The studio's models. Text is Groq (free), the narrator is Kokoro (local, no key), and pictures are judged by Gemini.

Gemini keeps two keys (one per Google project) only for vision: a key that hits a per-minute limit rests for the delay
Google gives; a key out of its daily allowance rests until midnight Pacific; a key with no quota in its region, or one
Google refuses, is dropped for the session. When no key can answer within the step's time budget, QuotaWait/StepTimeout
is raised: the step saves its progress and the orchestrator starts it again later. Limits are per Google project, so
two keys of one project simply both rest."""
import base64
import io
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from .config import GROQ_MODEL, KOKORO_VOICE, TTS_MODEL, TTS_VOICE, MISTRAL_MODEL, NVIDIA_TEXT_MODEL, NVIDIA_VISION_MODEL, VISION_MODEL, env

URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
LONG_WAIT = 20 * 60          # a rest longer than this ends the kernel's session instead of idling it
MAX_5XX = 4                  # 5xx/network failures in one call before a cooldown
COOLDOWN = 120               # how long a key that keeps failing 5xx rests before the same step tries it again


class QuotaWait(Exception):
    def __init__(self, ready_at, model):
        super().__init__(f"{model}: every key is out of allowance until {datetime.fromtimestamp(ready_at, timezone.utc):%Y-%m-%d %H:%M} UTC")
        self.ready_at, self.model = ready_at, model


class Refused(Exception):
    """The model answered with nothing usable (safety block, empty answer)."""


class StepTimeout(Exception):
    """The step used its whole time budget; the kernel stops and the orchestrator retries it."""


_deadline = None
_overload = 0     # 5xx answers and network timeouts seen in this run: a crowded server, not a fault of ours


def set_deadline(seconds):
    """Give this step a wall-clock budget; a stuck model can no longer hold a kernel for hours. A new step's count of
    overloaded answers starts at zero."""
    global _deadline, _overload
    _deadline = time.time() + seconds if seconds else None
    _overload = 0


def note_overload():
    global _overload
    _overload += 1


def overloaded():
    """How many 5xx answers and network timeouts this run has met."""
    return _overload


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


def _short_rest(model, now):
    """The soonest short rest (a 5xx or per-minute limit), if any live key will be back before long."""
    return min((t for (k, m), t in _rest.items() if k not in _dead and m == model and now < t <= now + LONG_WAIT),
               default=None)


def _cool_or_give_up(model, now, error):
    """After the 5xx retries: if a key is only cooling down, wait for it; if the only other key is daily-resting,
    wait until that reset; otherwise the model is really down."""
    soon = _short_rest(model, now)
    if soon:
        wait = min(max(1.0, soon - now), COOLDOWN)
        if _deadline:
            wait = min(wait, max(1.0, _deadline - now))
        log(f"{model}: cooling down {wait:.0f}s before the next try")
        time.sleep(wait)
        return True
    ready = _daily_ready(model, now)
    if ready:
        raise QuotaWait(ready, model)
    raise error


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
    tries_5xx = cooled = 0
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
                note_overload()
                if tries_5xx > MAX_5XX:
                    _rest[(k, model)] = now + COOLDOWN  # its own cooldown, so the others' daily reset is not the only wait
                    err = RuntimeError(f"Gemini {model} is unavailable (HTTP {e.code} after {MAX_5XX} tries): {text[:300]}")
                    if cooled:                          # a second round of failures: Gemini is down, the backups answer
                        raise err
                    _cool_or_give_up(model, now, err)
                    tries_5xx, cooled = 0, 1
                    continue
                wait = min(15 * tries_5xx, 180)
                _rest[(k, model)] = now + wait
                _rotate(k)
                log(f"{model}: key {_key_no(k)} got {e.code}; rests {wait}s ({tries_5xx}/{MAX_5XX})")
                continue
            raise RuntimeError(f"Gemini {model} HTTP {e.code}: {text[:300]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            tries_5xx += 1
            note_overload()
            if tries_5xx > MAX_5XX:
                _rest[(k, model)] = now + COOLDOWN
                if cooled:
                    raise RuntimeError(f"Gemini {model} is unreachable: {type(e).__name__}: {e}")
                _cool_or_give_up(model, now, e)
                tries_5xx, cooled = 0, 1
                continue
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


NVIDIA_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
PROVIDERS = {   # OpenAI-style free chat APIs: (url, env key, model)
    "groq": (GROQ_URL, "GROQ_API_KEY", GROQ_MODEL),
    "nvidia": (NVIDIA_URL, "NVIDIA_API_KEY", NVIDIA_TEXT_MODEL),
    "nvidia-vl": (NVIDIA_URL, "NVIDIA_API_KEY", NVIDIA_VISION_MODEL),
    "mistral": (MISTRAL_URL, "MISTRAL_API_KEY", MISTRAL_MODEL),
}


def _chat(provider, messages, temperature=0.9, max_tokens=16000, json_mode=False, timeout=600):
    """One OpenAI-style chat call with rests and retries. Raises QuotaWait when the provider is out for long."""
    url, key_name, model = PROVIDERS[provider]
    key = env().get(key_name)
    if not key:
        raise RuntimeError(f"{key_name} is missing")
    tries_5xx = 0
    blind_waits = 0
    while True:
        now = time.time()
        if _deadline and now > _deadline:
            raise StepTimeout(f"{model}: the step's time budget is spent")
        body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if json_mode and provider == "groq":
            body["response_format"] = {"type": "json_object"}
        call_timeout = max(10, min(timeout, int(_deadline - now))) if _deadline else timeout
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "studio/1.0"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=call_timeout))
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code == 429:
                try:
                    wait = float(e.headers.get("retry-after")) + 1
                    blind_waits = 0
                except (TypeError, ValueError):
                    blind_waits += 1                 # no reset time given: assume the daily allowance after three tries
                    if blind_waits > 3:
                        raise QuotaWait(now + LONG_WAIT + 1, model)
                    wait = 30.0
                if wait > LONG_WAIT:
                    raise QuotaWait(now + wait, model)
                if _deadline:
                    wait = min(wait, max(1.0, _deadline - now))
                log(f"{provider} is rate-limited; rests {wait:.0f}s")
                time.sleep(wait)
                continue
            if e.code in (401, 402, 403):
                raise RuntimeError(f"{provider} refused the key (HTTP {e.code}): {text[:200]}")
            if e.code in (500, 502, 503, 504, 529):
                tries_5xx += 1
                note_overload()
                if tries_5xx > MAX_5XX:
                    raise RuntimeError(f"{provider} is unavailable (HTTP {e.code} after {MAX_5XX} tries): {text[:200]}")
                wait = min(15 * tries_5xx, 180)
                if _deadline:
                    wait = min(wait, max(1.0, _deadline - now))
                log(f"{provider} got {e.code}; rests {wait}s ({tries_5xx}/{MAX_5XX})")
                time.sleep(wait)
                continue
            raise RuntimeError(f"{provider} HTTP {e.code}: {text[:300]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            tries_5xx += 1
            note_overload()
            if tries_5xx > MAX_5XX:
                raise RuntimeError(f"{provider} network error after {MAX_5XX} tries: {type(e).__name__}")
            wait = min(15 * tries_5xx, 180)
            if _deadline:
                wait = min(wait, max(1.0, _deadline - now))
            log(f"{provider} network error ({type(e).__name__}); rests {wait}s ({tries_5xx}/{MAX_5XX})")
            time.sleep(wait)
            continue
        choice = (r.get("choices") or [{}])[0]
        out = re.sub(r"<think>.*?</think>", "", (choice.get("message") or {}).get("content") or "", flags=re.S)
        if not out.strip():
            raise Refused(json.dumps(r)[:300])
        return out


def _groq(messages, temperature=0.9, max_tokens=16000, json_mode=False, timeout=600):
    return _chat("groq", messages, temperature, max_tokens, json_mode, timeout)


def to_openai(parts, flat=False):
    """Gemini parts ({"text"} / {"inline_data"}) -> OpenAI-style message content (flat: Mistral's image_url string)."""
    out = []
    for p in parts:
        if "text" in p:
            out.append({"type": "text", "text": p["text"]})
        elif "inline_data" in p:
            d = p["inline_data"]
            url = f"data:{d['mime_type']};base64,{d['data']}"
            out.append({"type": "image_url", "image_url": url if flat else {"url": url}})
    return out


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


def _gemini_text(prompt, system, temperature, max_tokens, json_mode, images, video):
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
        # an overloaded Gemini can sit silent for ten minutes: wait in proportion to the answer asked for
        out = "".join(p.get("text", "") for p in _call(VISION_MODEL, body, timeout=min(600, 150 + max_tokens // 40))
                      if not p.get("thought"))
        if not json_mode:
            return out.strip()
        try:
            return _json(out)
        except Exception:
            if attempt == 2:
                raise
    return None


def _chat_text(provider, prompt, system, temperature, max_tokens, json_mode):
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    for attempt in range(3):
        out = _chat(provider, messages, temperature=temperature, max_tokens=max_tokens, json_mode=json_mode)
        if not json_mode:
            return out.strip()
        try:
            return _json(out)
        except Exception:
            if attempt == 2:
                raise


def text(prompt, system=None, temperature=0.9, max_tokens=16000, json_mode=False, images=(), video=None):
    """Gemini writes and sees (it wrote the best stories in a side-by-side test, 29 Nov 2026). Text-only work moves to
    NVIDIA's free Nemotron Ultra, then Groq, only when Gemini cannot answer, so the story never waits for tomorrow."""
    if images or video:
        return _gemini_text(prompt, system, temperature, max_tokens, json_mode, images, video)
    errors = []
    for provider in ("gemini", "nvidia", "mistral", "groq"):
        if provider != "gemini" and not env().get(PROVIDERS[provider][1]):
            continue
        try:
            if provider == "gemini":
                return _gemini_text(prompt, system, temperature, max_tokens, json_mode, (), None)
            return _chat_text(provider, prompt, system, temperature, max_tokens, json_mode)
        except (QuotaWait, Refused, RuntimeError, ValueError) as e:
            errors.append(e)
            log(f"text: {provider} did not answer ({type(e).__name__}: {str(e)[:120]}); trying the next")
    qw = [e for e in errors if isinstance(e, QuotaWait)]
    raise min(qw, key=lambda e: e.ready_at) if qw else errors[-1]


_KOKORO = None
KOKORO_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"


def _kokoro_paths():
    """The ONNX narrator's two files, downloaded once per kernel (Kaggle keeps nothing between runs)."""
    base = os.environ.get("STUDIO_KOKORO_DIR") or os.path.join(tempfile.gettempdir(), "kokoro-onnx")
    os.makedirs(base, exist_ok=True)
    for name in KOKORO_FILES:
        p = os.path.join(base, name)
        if os.path.exists(p) and os.path.getsize(p) > 1_000_000:
            continue
        log(f"Kokoro: downloading {name}")
        urllib.request.urlretrieve(KOKORO_URL + name, p + ".part")
        os.replace(p + ".part", p)
    return os.path.join(base, KOKORO_FILES[0]), os.path.join(base, KOKORO_FILES[1])


def _kokoro():
    """Kokoro-82M on ONNX Runtime: 82M parameters on the CPU, no key, no quota, no torch."""
    global _KOKORO
    if _KOKORO is None:
        from kokoro_onnx import Kokoro
        _KOKORO = Kokoro(*_kokoro_paths())
    return _KOKORO


def _samples(blob):
    """The 16-bit samples of Gemini's audio. It can come as a WAV file rather than raw samples: its header
    ("RIFF....WAVEfmt ") was played as sound, a pop at the start of every passage (ep014). Only the data chunk is
    the voice; other chunks (metadata after it) are not."""
    if blob[:4] != b"RIFF" or blob[8:12] != b"WAVE":
        return blob[:len(blob) // 2 * 2]
    i, fmt = 12, None
    while i + 8 <= len(blob):
        cid, size = blob[i:i + 4], int.from_bytes(blob[i + 4:i + 8], "little")
        if cid == b"fmt ":
            fmt = blob[i + 8:i + 8 + 16]
        elif cid == b"data":
            if fmt and (int.from_bytes(fmt[2:4], "little") != 1 or int.from_bytes(fmt[4:8], "little") != 24000
                        or int.from_bytes(fmt[14:16], "little") != 16):
                raise RuntimeError(f"Gemini's narrator sent audio the film cannot use (fmt {fmt.hex()})")
            data = blob[i + 8:i + 8 + size] if size and size != 0xFFFFFFFF else blob[i + 8:]
            return data[:len(data) // 2 * 2]
        i += 8 + size + (size & 1)
    raise RuntimeError("Gemini's narrator sent a WAV file without audio")


def tts(text, direction=None, voice=None, engine="kokoro"):
    """-> mono float32 at 24 kHz. engine "gemini": Gemini's narrator, given the direction (if any) as director's notes;
    "kokoro": the local narrator, no key, no quota (it takes no direction)."""
    import numpy as np
    if engine == "gemini":
        # the direction goes in as director's notes with the words marked off as the transcript, the layout Gemini's
        # narrator is prompted with; any of it read aloud is caught by the listen-back check (voice_check) and cut or
        # said again. Without a direction it reads flat, which the owner heard as robotic (7 Dec 2026).
        said = f"### DIRECTOR'S NOTES\n{direction}\n\n#### TRANSCRIPT\n{text}" if direction else text
        body = {"contents": [{"parts": [{"text": said}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or TTS_VOICE}}}}}
        parts = _call(TTS_MODEL, body, timeout=400)
        pcm = _samples(base64.b64decode(next(p for p in parts if "inlineData" in p)["inlineData"]["data"]))
        return np.frombuffer(pcm, "<i2").astype(np.float32) / 32768
    a, sr = _kokoro().create(text, voice=voice or KOKORO_VOICE, speed=1.0, lang="en-us")
    if sr != 24000:
        raise RuntimeError(f"Kokoro returned {sr} Hz, the film needs 24000 Hz")
    return np.asarray(a, dtype=np.float32)
