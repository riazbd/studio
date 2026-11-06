"""Telegram notifications to the owner. Never raises: a failed notice must not stop production."""
import requests

from studio.core import jsonio, runtime


def chat_id() -> str:
    """The configured chat, or the first chat that sent the bot /start (found once, then remembered)."""
    c = runtime.cfg()
    if c.telegram_chat:
        return c.telegram_chat
    saved = c.data_dir / "telegram_chat.json"
    known = jsonio.read(saved, {})
    if known.get("chat"):
        return known["chat"]
    if not c.telegram_token:
        return ""
    try:
        r = requests.get(f"https://api.telegram.org/bot{c.telegram_token}/getUpdates", timeout=20)
        for u in r.json().get("result", []):
            chat = (u.get("message") or {}).get("chat", {}).get("id")
            if chat:
                jsonio.write(saved, {"chat": str(chat)})
                return str(chat)
    except (requests.RequestException, ValueError):
        pass
    return ""


def send(text: str) -> None:
    c = runtime.cfg()
    chat = chat_id()
    if not (c.telegram_token and chat):
        print("[telegram off]", text)
        return
    try:
        requests.post(f"https://api.telegram.org/bot{c.telegram_token}/sendMessage", timeout=20,
                      json={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True})
    except requests.RequestException as e:
        print("telegram failed:", e, "|", text)
