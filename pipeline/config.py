"""Settings and secrets, read the same way everywhere: the owner's PC and the VPS (.env + secrets/), or a Kaggle
kernel (studio_env.json in the private cozy-secrets dataset). Secrets are never printed."""
import glob
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Text is written by Groq's free gpt-oss-120b, the narration is spoken by Kokoro-82M on the kernel's CPU (no key, no
# quota), and only the scene judge uses Gemini. Two Gemini keys cover the 64 picture calls of a day.
# (Pro models have no free allowance on these keys: limit 0, checked 20 Nov 2026.)
VISION_MODEL = os.environ.get("STUDIO_VISION_MODEL", "gemini-3.8-flash")
# the painter (pictures, character portraits, flame redraws). FLUX.2 klein 9B is under a NON-COMMERCIAL licence;
# 4B is Apache-2.0 (owner chose to move to 4B after a side-by-side check, 30 Nov 2026)
IMAGE_MODEL = os.environ.get("STUDIO_IMAGE_MODEL", "black-forest-labs/FLUX.2-klein-9B")
KOKORO_VOICE = os.environ.get("STUDIO_KOKORO_VOICE", "af_heart")
GROQ_MODEL = os.environ.get("STUDIO_GROQ_MODEL", "openai/gpt-oss-120b")
TTS_MODEL = os.environ.get("STUDIO_TTS_MODEL", "gemini-3.8-flash-tts")
TTS_VOICE = "Algenib"                                   # the owner's pick from six samples, 7 Dec 2026
MISTRAL_MODEL = os.environ.get("STUDIO_MISTRAL_MODEL", "mistral-medium-latest")
NVIDIA_TEXT_MODEL = os.environ.get("STUDIO_NVIDIA_TEXT_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")
NVIDIA_VISION_MODEL = os.environ.get("STUDIO_NVIDIA_VISION_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
KAGGLE_USER = "mdnuruddinriaz"

# The channel's face on every upload
CHANNEL_NAME = "The Hollow Hour"
CHANNEL_LINE = "The Hollow Hour: dark, quiet stories for the late hours. A new story every day."
PLAYLIST_TITLE = "The Hollow Hour: Full Stories"
PLAYLIST_ABOUT = ("Every full story from The Hollow Hour, newest first: dark psychological mysteries, slow-burn twists "
                  "and quiet stories to fall asleep to, narrated and illustrated.")
PRIVACY = os.environ.get("STUDIO_PRIVACY", "public")          # owner, 8 Dec 2026: everything is published from now on
CHANNEL_TAGS = ["the hollow hour", "dark stories", "psychological story", "mystery story", "narrated story",
                "stories to fall asleep to", "bedtime stories for adults", "audio story", "animated story",
                "twist ending", "storytelling"]
HASHTAGS = ["#darkstories", "#mysterystory", "#narratedstory"]
SHORT_HASHTAGS = ["#shorts", "#darkstories", "#storytime"]
COMMENT = "When did you first feel something was wrong? Tell me below (no spoilers for those still listening)."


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
    return {k: e[k] for k in ("GEMINI_KEYS", "GROQ_API_KEY", "NVIDIA_API_KEY", "MISTRAL_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "HF_TOKEN", "drive", "youtube") if e.get(k)}
