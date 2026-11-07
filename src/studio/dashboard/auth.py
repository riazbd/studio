"""The owner signs in once on a real page and stays signed in for 30 days.

A session is an expiry time signed with a key made from the password, so changing the password ends every old
session and nothing about sessions is stored. Five wrong tries from one address lock that address for 15 minutes."""
import hashlib
import hmac
import threading
import time

COOKIE = "studio"
DAYS = 30
TRIES = 5
LOCK_SECONDS = 15 * 60

_fails: dict[str, list[float]] = {}
_lock = threading.Lock()


def _key(password: str) -> bytes:
    return hashlib.sha256(f"studio-session:{password}".encode()).digest()


def _sign(password: str, expires: int) -> str:
    return hmac.new(_key(password), str(expires).encode(), hashlib.sha256).hexdigest()


def issue(password: str, now: float | None = None) -> str:
    expires = int((now or time.time()) + DAYS * 86400)
    return f"{expires}.{_sign(password, expires)}"


def valid(token: str, password: str, now: float | None = None) -> bool:
    if not password or not token or "." not in token:
        return False
    expires, _, sig = token.partition(".")
    if not expires.isdigit() or int(expires) < (now or time.time()):
        return False
    return hmac.compare_digest(sig, _sign(password, int(expires)))


def cookie(token: str) -> str:
    return f"{COOKIE}={token}; Path=/studio; Max-Age={DAYS * 86400}; HttpOnly; Secure; SameSite=Strict"


def cleared() -> str:
    return f"{COOKIE}=; Path=/studio; Max-Age=0; HttpOnly; Secure; SameSite=Strict"


def from_header(header: str) -> str:
    for part in (header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == COOKIE:
            return value
    return ""


def locked(ip: str, now: float | None = None) -> bool:
    now = now or time.time()
    with _lock:
        recent = [t for t in _fails.get(ip, []) if now - t < LOCK_SECONDS]
        _fails[ip] = recent
        return len(recent) >= TRIES


def failed(ip: str, now: float | None = None) -> None:
    with _lock:
        _fails.setdefault(ip, []).append(now or time.time())


def check(ip: str, given: str, password: str) -> bool:
    """True only for the right password from an address that is not locked; a wrong one counts against the address."""
    if locked(ip):
        return False
    if password and hmac.compare_digest(given.encode(), password.encode()):
        return True
    failed(ip)
    return False
