"""Settings and secrets, read the same way everywhere: the owner's PC and the VPS (.env + secrets/), or a Kaggle
kernel (studio_env.json in the private cozy-secrets dataset). Secrets are never printed."""
import glob
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Only the best model each job can use on these keys. There is no weaker fallback: when the allowance is spent, the
# pipeline waits for the next one (Google's free allowances reset at midnight Pacific = 14:00 Bangladesh time).
# (Pro models have no free allowance on these keys: limit 0, checked 20 Nov 2026.)
TEXT_MODEL = os.environ.get("STUDIO_TEXT_MODEL", "gemini-3.8-flash")
TTS_MODEL = os.environ.get("STUDIO_TTS_MODEL", "gemini-3.8-flash-tts")
VOICE = "Sulafat"
KAGGLE_USER = "mdnuruddinriaz"


def _dotenv():
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


_CACHE = {}


def env():
    """{GEMINI_KEYS: [...], TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, HF_TOKEN, drive: {...}, youtube: {...}, KAGGLE_*}"""
    if _CACHE:
        return _CACHE
    found = glob.glob("/kaggle/input/**/studio_env.json", recursive=True)
    if found:
        _CACHE.update(json.load(open(found[0])))
        return _CACHE
    e = _dotenv()
    keys = [k for k in e.get("GEMINI_API_KEYS", "").split(",") if k.strip()]
    for k, v in sorted(e.items()):
        if k.startswith("GEMINI_API_KEY") and k != "GEMINI_API_KEYS" and v:
            keys.append(v)
    e["GEMINI_KEYS"] = list(dict.fromkeys(k.strip() for k in keys if k.strip()))
    e.setdefault("TELEGRAM_CHAT_ID", e.get("TELEGRAM_CHAT", ""))
    for name, rel in (("drive", "secrets/drive/owner.json"), ("youtube", "secrets/youtube/why-here.json")):
        p = ROOT / rel
        if p.exists():
            e[name] = json.loads(p.read_text())
    _CACHE.update(e)
    return _CACHE


def secrets_bundle():
    """What a Kaggle kernel needs, as one JSON (uploaded to the private cozy-secrets dataset)."""
    e = env()
    return {k: e[k] for k in ("GEMINI_KEYS", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "HF_TOKEN", "drive", "youtube") if e.get(k)}
