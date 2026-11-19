"""Telegram notices to the owner (Bengali). Never raises: a failed notice must not stop production."""
import json
import urllib.request

from .config import env


def send(text):
    e = env()
    tok, chat = e.get("TELEGRAM_BOT_TOKEN"), e.get("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        print("[telegram off]", text, flush=True)
        return
    try:
        body = json.dumps({"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True}).encode()
        urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=body,
                                                      headers={"Content-Type": "application/json"}), timeout=30)
    except Exception as ex:
        print("telegram failed:", type(ex).__name__, "|", text[:200], flush=True)
