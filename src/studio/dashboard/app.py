"""The owner's page for every channel: watch what is waiting and approve or reject it. Behind nginx at /studio/, password only."""
import base64
import hmac
import html
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from studio.core import channel as channels
from studio.core import runtime
from studio.core.state import ProductionStore
from studio.publishing import approval

PORT = 8742
ROOT = "/studio/"
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
FILES = {"final.mp4": "video/mp4", "thumb.jpg": "image/jpeg"}
CHUNK = 1024 * 1024
_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

CSS = """
:root{--dusk:#1a2340;--field:#253055;--snow:#edf0f7;--mist:#a9b3cf;--lantern:#f4b740;--ember:#f08a70}
*{box-sizing:border-box}
body{margin:0;background:var(--dusk);color:var(--snow);font:400 17px/1.65 "Hind Siliguri",system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:32px 24px 72px}
h1{font:600 19px/1.3 "Hind Siliguri",sans-serif;margin:0}
h2{font:600 clamp(24px,4vw,34px)/1.25 "Hind Siliguri",sans-serif;margin:0 0 12px}
h3{font:600 19px/1.4 "Hind Siliguri",sans-serif;margin:48px 0 8px;color:var(--mist)}
p{margin:0 0 12px;max-width:68ch}
a{color:var(--lantern)}
header{margin-bottom:28px}
.lead{color:var(--mist);margin:6px 0 0}
.video{display:grid;grid-template-columns:minmax(0,3fr) minmax(280px,2fr);gap:32px;align-items:start;margin-bottom:64px}
video{display:block;width:100%;aspect-ratio:16/9;background:#000;border-radius:6px}
button{font:inherit;cursor:pointer}
.go{width:100%;padding:16px 20px;border:0;border-radius:6px;background:var(--lantern);color:var(--dusk);font-weight:600;font-size:19px}
.go:hover{background:#ffcb5e}
.no{display:flex;gap:8px;margin-top:16px}
.no input{flex:1;min-width:0;background:var(--field);color:var(--snow);border:1px solid transparent;border-radius:6px;padding:8px 10px;font:15px/1.45 "Hind Siliguri",sans-serif}
.no button{flex:none;border:0;border-radius:6px;padding:8px 12px;background:var(--field);color:var(--snow);font-size:15px}
.no button:hover{background:#313e6c}
:focus-visible{outline:3px solid var(--lantern);outline-offset:2px}
.hint{color:var(--mist);font-size:15px}
.error{color:var(--ember)}
ul{list-style:none;padding:0;margin:0}
@media(max-width:760px){main{padding:24px 16px 56px}.video{grid-template-columns:minmax(0,1fr);gap:18px;margin-bottom:48px}}
"""

JS = "document.addEventListener('submit',function(e){var q=e.target.dataset.confirm;if(q&&!confirm(q))e.preventDefault()});"


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _key(store, v) -> str:
    return f"{store.channel.slug}/{v.id}"


def _title(v) -> str:
    return v.title or v.steps.get("package", {}).get("title") or v.id


def _item(store, v) -> str:
    key = _key(store, v)
    has_film = (store.workdir(v) / "final.mp4").exists()
    poster = f' poster="v/{key}/thumb.jpg"' if (store.workdir(v) / "thumb.jpg").exists() else ""
    player = f'<video controls preload="none"{poster} src="v/{key}/final.mp4"></video>' if has_film else '<p class="hint">এই ভিডিওর ফাইল এই সার্ভারে নেই।</p>'
    error = f'<p class="error">{_esc(v.note)}</p>' if v.note else ""
    why = f'<p class="hint">কেন এই বিষয়: {_esc(v.topic.get("why", ""))}</p>' if v.topic.get("why") else ""
    return f"""<article class="video"><div>{player}</div>
<div><h2>{_esc(_title(v))}</h2>{why}{error}
<form method="post" action="approve/{key}" data-confirm="এই ভিডিও এখনই সবার জন্য প্রকাশ হবে।"><button class="go">প্রকাশ করুন</button></form>
<form class="no" method="post" action="reject/{key}" data-confirm="এই ভিডিও বাদ দেবেন? YouTube থেকে মুছে যাবে।">
<input name="reason" required placeholder="কেন বাদ?" aria-label="কেন বাদ"><button>বাদ দিন</button></form>
</div></article>"""


def _section(ch) -> str:
    store = ProductionStore(ch)
    vids = store.all()
    ready = [v for v in vids if v.status == "ready"]
    making = [v for v in vids if v.status in ("draft", "working")]
    held = [v for v in vids if v.status == "held"]
    done = [v for v in vids if v.status == "published"][-5:][::-1]
    lead = (f"{str(len(ready)).translate(_BN)}টা ভিডিও আপনার অনুমোদনের অপেক্ষায়।" if ready
            else "এখন অনুমোদনের মতো কিছু নেই। পরের ভিডিও তৈরি হলে এখানে আসবে।")
    items = "".join(_item(store, v) for v in ready)
    stop = ('<h3>আটকে আছে</h3><ul>' + "".join(f'<li>{_esc(_title(v))}: <span class="error">{_esc(v.note)}</span></li>' for v in held) + "</ul>"
            if held else "")
    now = ('<h3>তৈরি হচ্ছে</h3><ul>' + "".join(f"<li>{_esc(_title(v))}</li>" for v in making) + "</ul>" if making else "")
    out = ('<h3>প্রকাশিত</h3><ul>' + "".join(
        f'<li><a href="https://youtu.be/{_esc(v.steps.get("upload", {}).get("video_id", ""))}" target="_blank" '
        f'rel="noopener">{_esc(_title(v))}</a></li>' for v in done) + "</ul>" if done else "")
    return f'<section><header><h1>{_esc(ch.name)}</h1><p class="lead">{lead}</p></header>{items}{stop}{now}{out}</section>'


def page() -> str:
    body = "".join(_section(c) for c in channels.all_channels()) or '<p class="lead">এখনো কোনো চ্যানেল নেই।</p>'
    fonts = "https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;600&display=swap"
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Studio</title><link rel="stylesheet" href="{fonts}"><style>{CSS}</style></head>
<body><main>{body}</main><script>{JS}</script></body></html>"""


def _message(text: str) -> str:
    return (f'<!doctype html><html lang="bn"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>Studio</title><style>{CSS}</style>'
            f'</head><body><main><p>{_esc(text)}</p><p><a href="{ROOT}">ড্যাশবোর্ডে ফিরুন</a></p></main></body></html>')


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _authorized(self) -> bool:
        want = runtime.cfg().dash_password
        got = self.headers.get("Authorization", "")
        if not want or not got.startswith("Basic "):
            return False
        try:
            user, _, pw = base64.b64decode(got[6:]).decode().partition(":")
        except ValueError:
            return False
        return hmac.compare_digest(user.encode(), b"owner") and hmac.compare_digest(pw.encode(), want.encode())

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
        self._send(401, "পাসওয়ার্ড লাগবে".encode(), WWW_Authenticate='Basic realm="Studio", charset="UTF-8"')
        return False

    def do_GET(self):
        if not self._guard():
            return
        url = urlsplit(self.path)
        if url.path == "/studio":
            return self._send(303, Location=ROOT)
        if url.path == ROOT:
            return self._send(200, page().encode())
        m = re.fullmatch(rf"{ROOT}v/({_SLUG})/({_SLUG})/(final\.mp4|thumb\.jpg)", url.path)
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
        if not self._guard():
            return
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            return self._send(403, _message("অন্য সাইট থেকে এই কাজ করা যায় না।").encode())
        m = re.fullmatch(rf"{ROOT}(approve|reject)/({_SLUG})/({_SLUG})", urlsplit(self.path).path)
        store = self._store(m.group(2)) if m else None
        if not store:
            return self._send(404, _message("এই পাতা নেই।").encode())
        try:
            v = store.get(m.group(3))
        except KeyError:
            return self._send(404, _message("এই ভিডিও নেই।").encode())
        try:
            if m.group(1) == "approve":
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
