"""The owner's studio for every channel: what the machine is doing, what waits for approval, and the buttons to
approve or reject. Behind nginx at /studio/; the owner signs in on a login page (see auth)."""
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from studio.core import channel as channels
from studio.core import runtime
from studio.core.state import ProductionStore
from studio.dashboard import auth, view
from studio.publishing import approval

PORT = 8742
ROOT = "/studio/"
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
FILES = {"final.mp4": "video/mp4", "thumb.jpg": "image/jpeg", "thumb_2.jpg": "image/jpeg", "thumb_3.jpg": "image/jpeg"}
CHUNK = 1024 * 1024

def _message(text: str) -> str:
    return view.message(text)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _authorized(self) -> bool:
        return auth.valid(auth.from_header(self.headers.get("Cookie", "")), runtime.cfg().dash_password)

    def _ip(self) -> str:
        return self.headers.get("X-Real-IP") or self.client_address[0]  # nginx sets it; the app listens on localhost only

    def _send(self, code: int, body: bytes = b"", ctype: str = "text/html; charset=utf-8", **head) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("X-Frame-Options", "DENY")
        for k, val in head.items():
            self.send_header(k.replace("_", "-"), val)
        self.end_headers()
        self.wfile.write(body)

    def _guard(self) -> bool:
        if self._authorized():
            return True
        if self.command == "GET" and urlsplit(self.path).path in ("/studio", ROOT):
            self._send(303, Location=ROOT + "login")
        else:
            self._send(401, _message("আগে ঢুকুন।").encode())
        return False

    def _login(self, raw: str) -> None:
        if auth.locked(self._ip()):
            return self._send(429, view.login("অনেকবার ভুল হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন।").encode())
        given = parse_qs(raw).get("password", [""])[0]
        password = runtime.cfg().dash_password
        if not auth.check(self._ip(), given, password):
            return self._send(401, view.login("পাসওয়ার্ড ভুল।").encode())
        self._send(303, Location=ROOT, Set_Cookie=auth.cookie(auth.issue(password)))

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == ROOT + "login":
            return self._send(200, view.login().encode())
        if not self._guard():
            return
        if url.path == "/studio":
            return self._send(303, Location=ROOT)
        if url.path == ROOT:
            return self._send(200, view.page(query={k: v[0] for k, v in parse_qs(url.query).items()}).encode())
        m = re.fullmatch(rf"{ROOT}v/({_SLUG})/({_SLUG})/(final\.mp4|thumb(?:_[23])?\.jpg)", url.path)
        store = self._store(m.group(1)) if m else None
        if not store:
            return self._send(404, _message("এই পাতা নেই।").encode())
        return self._file(store, m.group(2), m.group(3))

    @staticmethod
    def _store(slug: str):
        try:
            return ProductionStore(channels.get(slug))
        except channels.ChannelError:
            return None

    def _file(self, store, vid: str, name: str) -> None:
        path = store.dir / vid / name
        if not path.is_file():
            return self._send(404, _message("এই ফাইল নেই।").encode())
        size = path.stat().st_size
        start, end, code = 0, size - 1, 200
        rng = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if rng and (rng.group(1) or rng.group(2)):
            if rng.group(1):
                start = int(rng.group(1))
                end = min(int(rng.group(2)), end) if rng.group(2) else end
            else:
                start = max(0, size - int(rng.group(2)))
            if start > end:
                return self._send(416, Content_Range=f"bytes */{size}")
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", FILES[name])
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "private, no-store")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        left = end - start + 1
        try:
            with path.open("rb") as f:
                f.seek(start)
                while left > 0:
                    data = f.read(min(CHUNK, left))
                    if not data:
                        break
                    self.wfile.write(data)
                    left -= len(data)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True  # the player jumped elsewhere

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(min(length, 8192)).decode("utf-8", "replace")
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            return self._send(403, _message("অন্য সাইট থেকে এই কাজ করা যায় না।").encode())
        path = urlsplit(self.path).path
        if path == ROOT + "login":
            return self._login(raw)
        if path == ROOT + "logout":
            return self._send(303, Location=ROOT + "login", Set_Cookie=auth.cleared())
        if not self._guard():
            return
        m = re.fullmatch(rf"{ROOT}(approve|reject|retry)/({_SLUG})/({_SLUG})", urlsplit(self.path).path)
        store = self._store(m.group(2)) if m else None
        if not store:
            return self._send(404, _message("এই পাতা নেই।").encode())
        try:
            v = store.get(m.group(3))
        except KeyError:
            return self._send(404, _message("এই ভিডিও নেই।").encode())
        try:
            if m.group(1) == "retry":
                store.retry(v)
            elif m.group(1) == "approve":
                approval.approve(store, v)
            else:
                approval.reject(store, v, parse_qs(raw).get("reason", [""])[0])
        except ValueError:
            return self._send(409, _message("এই ভিডিও এখন অনুমোদনের অবস্থায় নেই।").encode())
        except Exception as e:  # noqa: BLE001 - the page is where the owner finds out; the video stays waiting
            return self._send(502, _message(f"হলো না, ভিডিওটা অপেক্ষায়ই আছে: {e}").encode())
        return self._send(303, Location=ROOT)


def serve() -> None:
    if not runtime.cfg().dash_password:
        raise SystemExit("set STUDIO_DASH_PASSWORD first")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
