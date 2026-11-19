"""Tiny .env loader shared by the spike scripts."""
from pathlib import Path

def load():
    env = {}
    for line in (Path(__file__).resolve().parent.parent / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    env["GEMINI_KEYS"] = [k for k in env.get("GEMINI_API_KEYS", "").split(",") if k]
    return env
