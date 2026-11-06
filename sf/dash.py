"""The owner's dashboard: watch what is ready and publish it with one click. Behind nginx at /studio/, password only."""
import base64
import hmac
import html
import json
import re
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from sf import runtime, youtube
from sf.state import VideoStore

PORT = 8742
ROOT = "/studio/"
_ID = r"\d{8}-\d{6}-(?:short|long)-[0-9a-f]{4}"
UPLOAD_PAGE = "https://studio.youtube.com/channel/UCV6vyhwchH-miOI5T5X3MJA/videos/upload?d=ud"
FILES = {"final.mp4": "video/mp4", "thumb.jpg": "image/jpeg"}
CHUNK = 1024 * 1024
_YT_ID = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/video/|^)([A-Za-z0-9_-]{11})(?:[/?&#]|$)")
_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

_lock = threading.Lock()
_job = {"id": None, "progress": 0.0}  # one upload at a time


def _store() -> VideoStore:
    return VideoStore(runtime.cfg().data_dir / "videos")


def video_id_from(link: str) -> str | None:
    m = _YT_ID.search(link.strip())
    return m.group(1) if m else None


def _waiting_for_film(store, v) -> bool:
    """A trailer never goes out before its film."""
    film = v.steps.get("story", {}).get("teaser_of")
    if not film:
        return False
    try:
        return store.get(film).status != "published"
    except (OSError, TypeError):
        return False


def _run_publish(store, v) -> None:
    try:
        youtube.publish(store, v, progress=lambda f: _job.update(progress=f))
    finally:
        with _lock:
            _job.update(id=None, progress=0.0)


def start_publish(store, v) -> str | None:
    """Starts the upload in the background; returns why it can't start, or None."""
    if not runtime.cfg().audited:
        return "ইউটিউবের অনুমোদন এখনো আসেনি। এখন আপলোড করলে ভিডিওটা ব্যক্তিগত অবস্থায় আটকে যাবে।"
    if _waiting_for_film(store, v):
        return "আগে এই ট্রেলারের ফিল্মটা প্রকাশ করুন।"
    with _lock:
        if _job["id"]:
            return "আরেকটা ভিডিও আপলোড হচ্ছে। সেটা শেষ হলে আবার চেষ্টা করুন।"
        _job.update(id=v.id, progress=0.0)
    threading.Thread(target=_run_publish, args=(store, v), daemon=True).start()
    return None


def mark_uploaded(store, v, link: str) -> str | None:
    if _waiting_for_film(store, v):
        return "আগে এই ট্রেলারের ফিল্মটা প্রকাশ করুন।"
    yt_id = video_id_from(link)
    if not yt_id:
        return "এই লিংকে ভিডিও খুঁজে পাইনি। YouTube ভিডিওর পুরো লিংকটা বসান।"
    v.status, v.note, v.fails = "published", "", 0
    store.mark(v, "upload", video_id=yt_id, privacy="public", by="hand",
               at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return None


CSS = """
:root{--dusk:#1a2340;--field:#253055;--snow:#edf0f7;--mist:#a9b3cf;--lantern:#f4b740;--ember:#f08a70}
*{box-sizing:border-box}
body{margin:0;background:var(--dusk);color:var(--snow);font:400 17px/1.65 "Hind Siliguri",system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:32px 24px 72px}
h1{font:600 19px/1.3 Cinzel,serif;letter-spacing:.04em;margin:0}
h2{font:600 clamp(24px,4vw,36px)/1.25 "Noto Serif Bengali",serif;margin:0 0 12px}
h3{font:600 19px/1.4 "Hind Siliguri",sans-serif;margin:48px 0 8px;color:var(--mist)}
p{margin:0 0 12px;max-width:68ch}
a{color:var(--lantern)}
header{margin-bottom:28px}
.lead{color:var(--mist);margin:6px 0 0}
.video{margin-bottom:64px}
.film{display:grid;grid-template-columns:minmax(0,3fr) minmax(280px,2fr);gap:32px;align-items:start}
.short{display:grid;grid-template-columns:minmax(160px,260px) minmax(0,1fr);gap:28px;align-items:start}
.player{position:relative;background:#000;border-radius:6px;overflow:hidden}
.player video{display:block;width:100%}
.film .player video{aspect-ratio:16/9}
.short .player video{aspect-ratio:9/16}
.light{position:absolute;left:0;bottom:0;height:5px;background:var(--lantern);box-shadow:0 0 22px 5px rgba(244,183,64,.65);transition:width .6s linear}
.go,.step-link{display:inline-block;border:0;border-radius:6px;font:600 19px/1.3 "Hind Siliguri",sans-serif;cursor:pointer;text-decoration:none}
.go{width:100%;padding:16px 20px;background:var(--lantern);color:var(--dusk)}
.go:hover{background:#ffcb5e}
.step-link{padding:9px 14px;background:var(--field);color:var(--snow);font-size:16px;margin:0 8px 8px 0}
.step-link:hover{background:#313e6c}
.quiet{background:none;border:0;padding:8px 0;margin-top:12px;color:var(--mist);font:inherit;text-decoration:underline;cursor:pointer}
.quiet:hover{color:var(--ember)}
:focus-visible{outline:3px solid var(--lantern);outline-offset:2px}
ol{list-style:none;counter-reset:s;padding:0;margin:0}
ol>li{counter-increment:s;position:relative;padding:0 0 18px 36px}
ol>li::before{content:counter(s,bengali);position:absolute;left:0;top:0;width:25px;height:25px;border-radius:50%;background:var(--field);text-align:center;font-size:15px;line-height:25px}
.copy{display:flex;gap:8px;margin:0 0 8px}
.copy textarea,.copy input,.link input{flex:1;min-width:0;background:var(--field);color:var(--snow);border:1px solid transparent;border-radius:6px;padding:8px 10px;font:15px/1.45 "Hind Siliguri",sans-serif}
.copy textarea{height:68px;resize:vertical}
.copy button,.link button{flex:none;border:0;border-radius:6px;padding:8px 12px;background:var(--field);color:var(--snow);font:inherit;font-size:15px;cursor:pointer}
.copy button:hover{background:#313e6c}
.link{display:flex;gap:8px}
.link button{background:var(--lantern);color:var(--dusk);font-weight:600}
.hint{color:var(--mist);font-size:15px}
.error{color:var(--ember)}
ul.done{list-style:none;padding:0;margin:0}
@media(max-width:760px){main{padding:24px 16px 56px}.film,.short{grid-template-columns:minmax(0,1fr);gap:18px}.short .player{max-width:260px}.video{margin-bottom:48px}}
@media(prefers-reduced-motion:reduce){.light{transition:none}}
"""

JS = """
document.addEventListener('click',function(e){var b=e.target.closest('[data-copy]');if(!b)return;
var f=b.parentNode.querySelector('textarea,input');f.select();
function ok(){var t=b.textContent;b.textContent='কপি হয়েছে';setTimeout(function(){b.textContent=t},1500)}
if(navigator.clipboard){navigator.clipboard.writeText(f.value).then(ok)}else{document.execCommand('copy');ok()}});
document.addEventListener('submit',function(e){var q=e.target.dataset.confirm;if(q&&!confirm(q))e.preventDefault()});
(function poll(){var was=document.body.dataset.busy;if(!was)return;
fetch('status.json').then(function(r){return r.json()}).then(function(s){
if(!s.busy){location.reload();return}
var p=Math.round(s.progress*100),l=document.querySelector('.light'),t=document.getElementById('percent');
if(l)l.style.width=p+'%';if(t)t.textContent=String(p).replace(/\\d/g,function(d){return '০১২৩৪৫৬৭৮৯'[d]});
setTimeout(poll,3000)}).catch(function(){setTimeout(poll,10000)})})();
"""


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _title(v) -> str:
    return v.steps.get("meta", {}).get("title") or v.steps.get("story", {}).get("title") or v.id


def _copy(label: str, value: str, multi: bool = False) -> str:
    field = (f'<textarea readonly aria-label="{label}">{_esc(value)}</textarea>' if multi
             else f'<input readonly aria-label="{label}" value="{_esc(value)}">')
    return f'<div class="copy">{field}<button type="button" data-copy>{label} কপি</button></div>'


def _hand_route(store, v, blocked: bool) -> str:
    m = v.steps["meta"]
    src = f"v/{v.id}"
    thumb = (f'<a class="step-link" href="{src}/thumb.jpg?download=1">থাম্বনেইল নামান</a>'
             if v.kind == "long" and (store.workdir(v) / "thumb.jpg").exists() else "")
    return f"""<ol>
<li><a class="step-link" href="{src}/final.mp4?download=1">ভিডিও নামান</a>{thumb}</li>
<li><a class="step-link" href="{UPLOAD_PAGE}" target="_blank" rel="noopener">YouTube Studio খুলুন</a>
<p class="hint">ভিডিওটা ওখানে ছেড়ে দিন{'। থাম্বনেইলও দিন' if thumb else ''}।</p></li>
<li>{_copy('টাইটেল', m['title'])}{_copy('বর্ণনা', m.get('description', ''), True)}{_copy('ট্যাগ', ', '.join(m.get('tags', [])))}
<p class="hint">ছোটদের জন্য বানানো নয় আর Altered content: Yes বেছে নিন।</p></li>
<li>{'<p class="hint">আগে এই ট্রেলারের ফিল্মটা প্রকাশ করুন।</p>' if blocked else f'''<form class="link" method="post" action="mark/{v.id}">
<input name="link" required placeholder="প্রকাশিত ভিডিওর লিংক" aria-label="প্রকাশিত ভিডিওর লিংক">
<button>হয়ে গেছে</button></form>'''}</li>
</ol>"""


def _item(store, v, audited: bool) -> str:
    busy = _job["id"] == v.id
    blocked = _waiting_for_film(store, v)
    has_thumb = (store.workdir(v) / "thumb.jpg").exists()
    poster = f' poster="v/{v.id}/thumb.jpg"' if has_thumb else ""
    light = f'<div class="light" style="width:{round(_job["progress"] * 100)}%"></div>' if busy else ""
    error = f'<p class="error">{_esc(v.note)}</p>' if v.note else ""
    if busy:
        action = f'<p>আপলোড হচ্ছে: <span id="percent">{str(round(_job["progress"] * 100)).translate(_BN)}</span>%</p>'
    elif audited and blocked:
        action = '<p class="hint">আগে এই ট্রেলারের ফিল্মটা প্রকাশ করুন।</p>'
    elif audited:
        action = (f'<form method="post" action="publish/{v.id}" data-confirm="এই ভিডিও এখনই সবার জন্য প্রকাশ হবে।">'
                  '<button class="go">YouTube-এ প্রকাশ করুন</button></form>')
    else:
        action = _hand_route(store, v, blocked)
    drop = ("" if busy else f'<form method="post" action="drop/{v.id}" data-confirm="এই ভিডিও বাদ দেবেন? '
            'আর প্রকাশ করা যাবে না।"><button class="quiet">এই ভিডিও বাদ দিন</button></form>')
    return f"""<article class="video {'film' if v.kind == 'long' else 'short'}">
<div class="player"><video controls preload="none"{poster} src="v/{v.id}/final.mp4"></video>{light}</div>
<div><h2>{_esc(_title(v))}</h2>{error}{action}{drop}</div>
</article>"""


def page(store) -> str:
    audited = runtime.cfg().audited
    vids = store.all()
    ready = sorted((v for v in vids if v.status == "ready"), key=lambda v: (v.kind != "long", v.created))
    making = [v for v in vids if v.status in ("new", "working")]
    done = [v for v in vids if v.status == "published"][-5:][::-1]
    lead = (f"{str(len(ready)).translate(_BN)}টা ভিডিও প্রকাশের অপেক্ষায়।" if ready
            else "এখন প্রকাশের মতো কিছু নেই। পরের ভিডিও তৈরি হলে এখানে আসবে।")
    if not audited:
        lead += " ইউটিউবের অনুমোদন এলে এখানে এক ক্লিকেই প্রকাশ হবে। ততদিন নিচের ধাপে আপলোড করুন।"
    items = "".join(_item(store, v, audited) for v in ready)
    now = (f'<h3>তৈরি হচ্ছে</h3><ul class="done">' + "".join(f"<li>{_esc(_title(v))}</li>" for v in making) + "</ul>"
           if making else "")
    out = ('<h3>প্রকাশিত</h3><ul class="done">' + "".join(
        f'<li><a href="https://youtu.be/{_esc(v.steps.get("upload", {}).get("video_id", ""))}" target="_blank" '
        f'rel="noopener">{_esc(_title(v))}</a></li>' for v in done) + "</ul>" if done else "")
    fonts = ("https://fonts.googleapis.com/css2?family=Cinzel:wght@600&family=Hind+Siliguri:wght@400;600"
             "&family=Noto+Serif+Bengali:wght@600&display=swap")
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Fading Light Tales স্টুডিও</title><link rel="stylesheet" href="{fonts}"><style>{CSS}</style></head>
<body data-busy="{'1' if _job['id'] else ''}"><main>
<header><h1>Fading Light Tales</h1><p class="lead">{lead}</p></header>
{items}{now}{out}</main><script>{JS}</script></body></html>"""


def _message(text: str) -> str:
    return (f'<!doctype html><html lang="bn"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>Fading Light Tales স্টুডিও</title><style>{CSS}</style>'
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
        self._send(401, "পাসওয়ার্ড লাগবে".encode(), WWW_Authenticate='Basic realm="Fading Light Tales", charset="UTF-8"')
        return False

    def do_GET(self):
        if not self._guard():
            return
        url = urlsplit(self.path)
        if url.path in ("/studio", ROOT):
            if url.path == "/studio":
                return self._send(303, Location=ROOT)
            return self._send(200, page(_store()).encode())
        if url.path == f"{ROOT}status.json":
            return self._send(200, json.dumps({"busy": _job["id"], "progress": _job["progress"]}).encode(),
                              "application/json")
        m = re.fullmatch(rf"{ROOT}v/({_ID})/(final\.mp4|thumb\.jpg)", url.path)
        if not m:
            return self._send(404, _message("এই পাতা নেই।").encode())
        return self._file(m.group(1), m.group(2), "download" in parse_qs(url.query))

    def _file(self, vid: str, name: str, download: bool) -> None:
        store = _store()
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
        if download:
            stem = re.sub(r"[^A-Za-z0-9 ._-]", "", _title(store.get(vid)))[:80].strip() or "video"
            self.send_header("Content-Disposition", f'attachment; filename="{stem}{path.suffix}"')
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
        m = re.fullmatch(rf"{ROOT}(publish|mark|drop)/({_ID})", urlsplit(self.path).path)
        if not m:
            return self._send(404, _message("এই পাতা নেই।").encode())
        store = _store()
        try:
            v = store.get(m.group(2))
        except (OSError, TypeError):
            return self._send(404, _message("এই ভিডিও নেই।").encode())
        if v.status != "ready" or _job["id"] == v.id:
            return self._send(409, _message("এই ভিডিও এখন প্রকাশের অবস্থায় নেই।").encode())
        action = m.group(1)
        if action == "publish":
            why = start_publish(store, v)
            if why:
                return self._send(409, _message(why).encode())
        elif action == "mark":
            link = parse_qs(raw).get("link", [""])[0]
            why = mark_uploaded(store, v, link)
            if why:
                return self._send(400 if not video_id_from(link) else 409, _message(why).encode())
        else:
            v.status, v.note = "failed", "owner dropped it from the dashboard"
            store.save(v)
        return self._send(303, Location=ROOT)


def serve() -> None:
    if not runtime.cfg().dash_password:
        raise SystemExit("set SF_DASH_PASSWORD first")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
