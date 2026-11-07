"""What the owner sees: what the machine is doing now and why, each film on its way through the line, what waits
for approval, which subjects come next, and how much free credit is left. Everything shown is read from files the
line already writes; the page never changes anything by itself."""
import html
import math
from datetime import datetime, timedelta, timezone

from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.core.state import ProductionStore
from studio.pipeline import steps as formats
from studio.production import render

BD = timezone(timedelta(hours=6), "BST")
_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_MONTHS = ("জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর")
TICK_MINUTES = 10
MAKING = ("draft", "working")
NEXT_SHOWN = 8

STEP_NAMES = {"evidence": "তথ্য সংগ্রহ", "script": "স্ক্রিপ্ট", "voice": "ভয়েস", "shots": "দৃশ্যের পরিকল্পনা",
              "assets": "ম্যাপ, ছবি, ফুটেজ", "render": "রেন্ডার", "thumb": "থাম্বনেইল", "package": "টাইটেল ও বর্ণনা",
              "check": "শেষ পরীক্ষা", "upload": "প্রাইভেট আপলোড"}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def bn(n) -> str:
    return str(n).translate(_DIGITS)


def when(iso: str, now: datetime) -> str:
    """Bangladesh time, with the date only when it is not today."""
    t = datetime.fromisoformat(iso).astimezone(BD)
    clock = bn(t.strftime("%H:%M"))
    if t.date() == now.astimezone(BD).date():
        return clock
    return f"{bn(t.day)} {_MONTHS[t.month - 1]} {clock}"


# ---- the state sentence -------------------------------------------------------------------------------------------

def state(plan: str | None, making: list) -> tuple[str, str, str]:
    """(tone, headline, explanation) for what the planner last decided."""
    if making:
        p = making[0]
        if p.note.startswith("waiting"):
            return "wait", "ভিডিও তৈরি থেমে আছে, অপেক্ষা করছে", "ফ্রি সীমা ফিরলে নিজে থেকে আবার চলবে। কারণ নিচে ভিডিওর ঘরে লেখা আছে।"
        if p.note:
            return "bad", "একটা ধাপ ঠিকমতো হয়নি, আবার চেষ্টা করছে", "কী হয়েছে আর কখন আবার চেষ্টা হবে, নিচে ভিডিওর ঘরে লেখা আছে।"
        return "live", "একটা ভিডিও তৈরি হচ্ছে", "কোন ধাপে আছে নিচে দেখুন। প্রতিটা ধাপ শেষ হলে এই পাতা নিজে থেকে বদলায়।"
    if plan is None:
        return "wait", "এখনো একবারও চেক হয়নি", "সার্ভার প্রতি ১০ মিনিটে দেখে নতুন ভিডিও শুরু করা যায় কিনা।"
    if plan.startswith("waiting"):
        if "quota" in plan.lower():
            return "wait", "অপেক্ষা: আজকের ফ্রি কোটা শেষ", "কোটা বাংলাদেশ সময় দুপুর ২টার দিকে ফেরে। তখন নিজে থেকে নতুন ভিডিও শুরু হবে, আপনার কিছু করতে হবে না।"
        return "wait", "অপেক্ষা করছে", "যা দরকার তা পাওয়া গেলেই নিজে থেকে শুরু হবে।"
    if plan == "enough waiting":
        return "wait", "আপনার অনুমোদনের জন্য ৪টা ভিডিও জমে আছে", "এগুলো দেখে প্রকাশ বা বাদ না দেওয়া পর্যন্ত নতুন ভিডিও শুরু হবে না।"
    if plan.startswith("no niche"):
        return "bad", "এই মাসে কোনো নিশ পরীক্ষায় পাস করেনি", "যে নিশ ডেটায় প্রমাণ দেয় না, তাতে ভিডিও বানানো হয় না। পরের মাসে আবার পরীক্ষা হবে।"
    if plan == "nothing to make":
        return "wait", "এখন বানানোর মতো নতুন বিষয় নেই", "বিষয়ের তালিকা সপ্তাহে একবার নতুন করে খোঁজা হয়।"
    if plan.startswith("started") or plan == "busy":
        return "live", "নতুন ভিডিও শুরু হয়েছে", "কোন ধাপে আছে নিচে দেখুন।"
    return "wait", plan, ""


def _now_panel(ch, last: dict, making: list, now: datetime) -> str:
    plan = (last.get("plans") or {}).get(ch.slug) if last else None
    tone, head, why = state(plan, making)
    if last.get("at"):
        nxt = (datetime.fromisoformat(last["at"]) + timedelta(minutes=TICK_MINUTES)).isoformat()
        seen = f'শেষবার দেখা হয়েছে {when(last["at"], now)}-এ, পরের বার {when(nxt, now)}-এ।'
    else:
        seen = "এখনো একবারও চেক হয়নি।"
    raw = f'<p class="raw">{esc(plan)}</p>' if plan and tone != "live" else ""
    return f"""<div class="now {tone}"><span class="lamp" aria-hidden="true"></span>
<div><h2>{esc(head)}</h2><p>{esc(why)}</p><p class="seen">{seen}</p>{raw}</div></div>"""


# ---- one film on its way through the line -------------------------------------------------------------------------

def _clock(seconds) -> str:
    m, s = divmod(int(round(seconds or 0)), 60)
    return f"{bn(m)} মিনিট {bn(s)} সেকেন্ড"


def detail(name: str, r: dict) -> str:
    """What a finished step found, in a few words."""
    g = r.get
    if name == "evidence" and "facts" in r:
        return f"{bn(g('facts'))}টা তথ্য, {bn(g('sources', 0))}টা উৎস"
    if name == "script" and "attempts" in r:
        cut = f", {bn(g('cut'))}টা বাক্য বাদ" if g("cut") else ""
        return f"{bn(g('attempts'))} বারের চেষ্টায় পাস{cut}"
    if name == "voice" and "seconds" in r:
        return f"{_clock(g('seconds'))}, {bn(g('words', 0))} শব্দ"
    if name == "shots" and "shots" in r:
        return f"{bn(g('shots'))}টা দৃশ্য"
    if name == "assets" and "maps" in r:
        gone = f", {bn(g('replaced'))}টা বাদ" if g("replaced") else ""
        return f"ম্যাপ {bn(g('maps'))}, ছবি {bn(g('photos', 0))}, ফুটেজ {bn(g('footage', 0))}{gone}"
    if name == "render" and "chunks" in r:
        return f"{bn(g('chunks'))} অংশ, সব জোড়া হয়েছে"
    if name == "check" and "lufs" in r:
        return f"শব্দ {bn(g('lufs'))} LUFS, দৈর্ঘ্য {_clock(g('seconds'))}"
    if name == "upload" and g("video_id"):
        return "YouTube-এ প্রাইভেট আছে"
    return ""


def progress(name: str, wd) -> tuple[int, int] | None:
    """(done, total) inside the running step, for the two steps that take hours."""
    plan = jsonio.read(wd / "shots.json", None)
    if not plan:
        return None
    if name == "render":
        total = len(render.chunks(render.frames(plan["seconds"])))
        done = sum(1 for f in (wd / "render").glob("*.mp4") if not f.name.endswith(".part.mp4")) if (wd / "render").is_dir() else 0
        return min(done, total), total
    if name == "assets":
        need = [s for s in plan["shots"] if s["kind"] in ("map", "photo", "footage")]
        done = [s for s in need if s.get("gone") or s.get("plate") or s.get("image") or s.get("clip")]
        return len(done), len(need)
    return None


def _progress_text(name: str, done: int, total: int) -> str:
    if name == "render":
        return f"{bn(total)} অংশের {bn(done)}টা রেন্ডার হয়েছে (প্রতি অংশ এক মিনিটের ভিডিও)"
    return f"{bn(total)}টা দৃশ্যের {bn(done)}টার ছবি খোঁজা হয়েছে"


def _order(p) -> list[str]:
    return (formats.REGISTRY.get(p.format) or formats.REGISTRY["explainer"]).order


def _title(p) -> str:
    return p.steps.get("package", {}).get("title") or p.steps.get("script", {}).get("title") or p.title or p.id


def _film(store, p, now: datetime) -> str:
    order = _order(p)
    current = next((s for s in order if s not in p.steps), None)
    cells = []
    for n, name in enumerate(order, 1):
        if name in p.steps:
            cls, info = "done", detail(name, p.steps[name])
        elif name == current:
            cls, info = "now", "চলছে"
        else:
            cls, info = "todo", ""
        cells.append(f'<li class="step {cls}"><span class="n">{bn(n)}</span><b>{STEP_NAMES.get(name, name)}</b>'
                     f'<small>{esc(info)}</small></li>')
    done = len([s for s in order if s in p.steps])
    bar = ""
    got = progress(current, store.workdir(p)) if current else None
    if got and got[1]:
        pct = round(100 * got[0] / got[1])
        bar = (f'<div class="meter" role="progressbar" aria-valuenow="{pct}" aria-valuemin="0" aria-valuemax="100">'
               f'<span style="width:{pct}%"></span></div><p class="hint">{_progress_text(current, *got)}</p>')
    note = ""
    if p.note:
        again = f" আবার চেষ্টা হবে {when(p.retry_after, now)}-এ।" if p.retry_after else ""
        note = f'<p class="problem">{esc(p.note)}{esc(again)}</p>'
    script_title = p.steps.get("script", {}).get("title")
    subject = f'<p class="hint">বিষয়: {esc(p.topic.get("name", p.id))}</p>' if script_title else ""
    why = f'<p class="why">কেন এই বিষয়: {esc(p.topic["why"])}</p>' if p.topic.get("why") else ""
    started = f'শুরু {when(p.created, now)}-এ। ' if p.created else ""
    return f"""<article class="film"><header><h3>{esc(_title(p))}</h3>{subject}{why}
<p class="hint">{started}{bn(len(order))} ধাপের {bn(done)}টা শেষ।</p></header>
<ol class="strip">{''.join(cells)}</ol>{bar}{note}</article>"""


# ---- waiting for the owner ----------------------------------------------------------------------------------------

def _key(store, p) -> str:
    return f"{store.channel.slug}/{p.id}"


def _ready(store, p) -> str:
    key = _key(store, p)
    wd = store.workdir(p)
    poster = f' poster="v/{key}/thumb.jpg"' if (wd / "thumb.jpg").exists() else ""
    player = (f'<video controls preload="metadata"{poster} src="v/{key}/final.mp4"></video>' if (wd / "final.mp4").exists()
              else '<p class="hint">এই ভিডিওর ফাইল এই সার্ভারে নেই।</p>')
    error = f'<p class="problem">{esc(p.note)}</p>' if p.note else ""
    why = f'<p class="why">কেন এই বিষয়: {esc(p.topic.get("why", ""))}</p>' if p.topic.get("why") else ""
    secs = p.steps.get("check", {}).get("seconds")
    length = f'<p class="hint">দৈর্ঘ্য {_clock(secs)}</p>' if secs else ""
    return f"""<article class="ready"><div class="screen">{player}</div>
<div class="decide"><h3>{esc(_title(p))}</h3>{why}{length}{error}
<form method="post" action="approve/{key}" data-confirm="এই ভিডিও এখনই সবার জন্য প্রকাশ হবে।"><button class="go">প্রকাশ করুন</button></form>
<form class="no" method="post" action="reject/{key}" data-confirm="এই ভিডিও বাদ দেবেন? YouTube থেকে মুছে যাবে।">
<input name="reason" required placeholder="কেন বাদ? সিস্টেম এটা থেকে শিখবে" aria-label="কেন বাদ"><button>বাদ দিন</button></form>
</div></article>"""


# ---- what comes next ----------------------------------------------------------------------------------------------

def _next(ch, films, now: datetime) -> str:
    found = jsonio.read(runtime.cfg().data_dir / "channels" / ch.slug / "topics.json", None)
    if not found:
        return ('<section class="panel"><h3>পরের বিষয়</h3><p class="hint">বিষয়ের তালিকা এখনো তৈরি হয়নি। '
                'কোটা ফিরলে প্রথমবার খোঁজা হবে: এই নিশের চ্যানেলগুলোতে কোন ভিডিও স্বাভাবিকের চেয়ে অনেক বেশি চলেছে, তা থেকে।</p></section>')
    made = {(p.topic.get("name") or "").casefold() for p in films}
    rows = [t for t in found.get("topics", []) + found.get("explore", []) if t.get("name", "").casefold() not in made]
    top = max([t.get("score", 0) for t in rows] or [1]) or 1
    items = []
    for t in rows[:NEXT_SHOWN]:
        width = max(4, round(100 * t.get("score", 0) / top))
        angle = f'<p class="angle">{esc(t["angle"])}</p>' if t.get("angle") else ""
        items.append(f'<li><div class="topic"><b>{esc(t["name"])}</b><span class="score" title="স্কোর">{bn(round(t.get("score", 0), 1))}</span></div>'
                     f'<div class="meter thin"><span style="width:{width}%"></span></div>{angle}<p class="why">{esc(t.get("why", ""))}</p></li>')
    niche = f'{esc(found["niche"])} নিশ, ' if found.get("niche") else ""
    body = f'<ol class="topics">{"".join(items)}</ol>' if items else '<p class="hint">তালিকার সব বিষয় বানানো হয়ে গেছে। পরের খোঁজে নতুন আসবে।</p>'
    return (f'<section class="panel"><h3>পরের বিষয়</h3><p class="hint">{niche}ডেটা থেকে বাছাই, '
            f'খোঁজা হয়েছে {when(found["at"], now)}-এ। ওপরেরটা আগে বানানো হবে।</p>{body}</section>')


def _niche(now: datetime) -> str:
    test = jsonio.read(runtime.cfg().data_dir / "discovery" / f"clone_test-{now:%Y-%m}.json", None)
    if not test:
        return "এই মাসের নিশ পরীক্ষা এখনো হয়নি। কোটা ফিরলে প্রথমে এটাই হবে।"
    if test.get("chosen"):
        return f"এই মাসের নিশ: {esc(test['chosen'])}। পরীক্ষায় অন্য নিশের চেয়ে ভালো ফল দিয়েছে।"
    return "এই মাসে কোনো নিশ পরীক্ষায় পাস করেনি।"


# ---- what is done -------------------------------------------------------------------------------------------------

def _library(store, films, now: datetime) -> str:
    rows = []
    for p in sorted(films, key=lambda p: p.created, reverse=True):
        if p.status == "published":
            vid = p.steps.get("upload", {}).get("video_id", "")
            at = p.steps.get("publish", {}).get("at")
            rows.append(f'<li><span class="tag pub">প্রকাশিত</span><a href="https://youtu.be/{esc(vid)}" target="_blank" rel="noopener">{esc(_title(p))}</a>'
                        f'<small>{when(at, now) if at else ""}</small></li>')
        elif p.status == "held":
            rows.append(f'<li><span class="tag held">আটকে আছে</span><span>{esc(_title(p))}</span><small class="held-why">{esc(p.note)}</small></li>')
        elif p.status == "dropped":
            rows.append(f'<li><span class="tag drop">বাদ</span><span>{esc(_title(p))}</span><small>{esc(p.note)}</small></li>')
    if not rows:
        return '<section class="panel"><h3>সব ভিডিও</h3><p class="hint">এখনো কোনো ভিডিও প্রকাশ, বাদ বা আটকে যায়নি।</p></section>'
    return f'<section class="panel"><h3>সব ভিডিও</h3><ul class="library">{"".join(rows)}</ul></section>'


def _credit() -> str:
    led = runtime.ledger()
    cfg = runtime.cfg()
    modal = led.modal_left()
    cf = led.cf_left()
    return f"""<section class="panel"><h3>ফ্রি সীমা</h3><dl class="credit">
<div><dt>Modal ক্রেডিট</dt><dd>${bn(f"{modal:.2f}")}</dd><small>এই মাসে বাকি, থামার সীমার আগে</small></div>
<div><dt>Cloudflare AI</dt><dd>{bn(round(100 * cf / cfg.cf_daily_neurons) if cfg.cf_daily_neurons else 0)}%</dd><small>আজকের বাকি, সকাল ৬টায় নতুন</small></div>
<div><dt>Gemini ও YouTube</dt><dd>দুপুর ২টা</dd><small>প্রতিদিন এই সময় নতুন কোটা আসে</small></div>
</dl></section>"""


# ---- the page -----------------------------------------------------------------------------------------------------

def _channel(ch, last: dict, now: datetime, many: bool, credit: str = "") -> str:
    store = ProductionStore(ch)
    films = store.all()
    making = [p for p in films if p.status in MAKING]
    ready = [p for p in films if p.status == "ready"]
    waiting = (f'<section><h3 class="lane">আপনার অনুমোদনের অপেক্ষায় ({bn(len(ready))})</h3>{"".join(_ready(store, p) for p in ready)}</section>'
               if ready else "")
    building = (f'<section><h3 class="lane">তৈরি হচ্ছে</h3>{"".join(_film(store, p, now) for p in making)}</section>' if making else "")
    name = f'<h1 class="chan">{esc(ch.name)}</h1>' if many else ""
    return f"""<section class="channel" id="{esc(ch.slug)}">{name}{_now_panel(ch, last, making, now)}
<div class="cols"><div class="main">{waiting}{building}{_next(ch, films, now)}</div>
<aside>{credit}{_library(store, films, now)}<section class="panel"><h3>নিশ</h3><p class="hint">{_niche(now)}</p></section></aside></div></section>"""


FONTS = ("https://fonts.googleapis.com/css2?family=Anek+Bangla:wdth,wght@75..125,400..700"
         "&family=Barlow+Condensed:wght@500;600;700&display=swap")

CSS = """
:root{--sea:#0e1a2b;--deck:#142338;--rail:#1f3452;--line:#2b4466;--chalk:#e9eef5;--fog:#9fb0c6;--amber:#f2a31c;--amber-hi:#ffc04d;--signal:#e5584c;--tide:#46b38f}
*{box-sizing:border-box}
html{background:var(--sea)}
body{margin:0;background:var(--sea);color:var(--chalk);font:400 16.5px/1.6 "Anek Bangla",system-ui,sans-serif;font-variation-settings:"wdth" 100}
a{color:var(--amber)}
.bar{position:sticky;top:0;z-index:5;background:rgba(14,26,43,.94);backdrop-filter:blur(6px);border-bottom:1px solid var(--rail)}
.bar .in{max-width:1240px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:20px}
.mark{font:700 26px/1 "Barlow Condensed",sans-serif;letter-spacing:.02em;color:var(--chalk);text-decoration:none;display:flex;align-items:center;gap:10px}
.mark i{width:12px;height:12px;border-radius:50%;background:var(--amber);box-shadow:0 0 0 4px rgba(242,163,28,.18)}
.bar nav{display:flex;gap:6px;flex-wrap:wrap}
.bar nav a{color:var(--fog);text-decoration:none;padding:4px 10px;border-radius:4px}
.bar nav a:hover{color:var(--chalk);background:var(--deck)}
.bar form{margin-left:auto}
.ghost{background:none;border:1px solid var(--line);color:var(--fog);border-radius:4px;padding:6px 12px;font:inherit;font-size:14.5px;cursor:pointer}
.ghost:hover{color:var(--chalk);border-color:var(--fog)}
main{max-width:1240px;margin:0 auto;padding:28px 24px 80px}
.channel+.channel{margin-top:72px;padding-top:40px;border-top:1px solid var(--rail)}
.chan{font:600 30px/1.2 "Barlow Condensed",sans-serif;margin:0 0 16px;letter-spacing:.01em}
.now{display:flex;gap:20px;align-items:flex-start;padding:26px 28px;background:var(--deck);border-left:6px solid var(--amber);border-radius:2px 8px 8px 2px}
.now h2{font:600 clamp(24px,3.4vw,34px)/1.25 "Anek Bangla",sans-serif;font-variation-settings:"wdth" 88;margin:0 0 6px}
.now p{margin:0;max-width:70ch;color:var(--chalk)}
.now .seen{color:var(--fog);font-size:15px;margin-top:10px}
.now .raw{color:var(--fog);font:500 14px/1.4 "Barlow Condensed",sans-serif;letter-spacing:.02em;margin-top:4px;opacity:.8}
.lamp{flex:none;width:14px;height:14px;margin-top:12px;border-radius:50%;background:var(--amber)}
.now.live{border-left-color:var(--tide)}.now.live .lamp{background:var(--tide);animation:pulse 2s ease-in-out infinite}
.now.bad{border-left-color:var(--signal)}.now.bad .lamp{background:var(--signal)}
@keyframes pulse{50%{box-shadow:0 0 0 8px rgba(70,179,143,0)}0%{box-shadow:0 0 0 0 rgba(70,179,143,.55)}}
.cols{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:32px;margin-top:32px;align-items:start}
.lane{font:600 15px/1.3 "Anek Bangla",sans-serif;color:var(--fog);margin:0 0 12px}
.main>section+section,.main>section+.panel,aside>.panel+.panel{margin-top:32px}
.panel{background:var(--deck);border-radius:8px;padding:22px 24px}
.panel h3{font:600 20px/1.3 "Anek Bangla",sans-serif;margin:0 0 6px}
.hint{color:var(--fog);font-size:15px;margin:4px 0 0}
.why{color:var(--fog);font-size:15px;margin:6px 0 0;max-width:72ch}
.problem{color:#ffb4ab;background:rgba(229,88,76,.12);border-left:3px solid var(--signal);padding:8px 12px;margin:14px 0 0;font-size:15px;overflow-wrap:anywhere}
.film{background:var(--deck);border-radius:8px;padding:22px 24px}
.film h3,.ready h3{font:600 26px/1.2 "Barlow Condensed",sans-serif;letter-spacing:.01em;margin:0}
.strip{list-style:none;margin:20px 0 0;padding:10px 0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:3px;background:#0a1422;border-radius:4px;position:relative}
.strip::before,.strip::after{content:"";position:absolute;left:8px;right:8px;height:5px;background:repeating-linear-gradient(90deg,var(--rail) 0 9px,transparent 9px 20px);border-radius:1px}
.strip::before{top:2px}.strip::after{bottom:2px}
.step{background:var(--rail);padding:12px 12px 14px;min-height:96px;display:flex;flex-direction:column;gap:2px;margin:0 2px}
.step .n{font:600 14px/1 "Barlow Condensed",sans-serif;color:var(--fog)}
.step b{font-weight:600;font-size:15.5px;line-height:1.3}
.step small{color:var(--fog);font-size:13.5px;line-height:1.35}
.step.done{background:#1d3a40}.step.done .n{color:var(--tide)}.step.done .n::after{content:" ✓"}
.step.now{background:var(--amber);color:var(--sea)}.step.now .n,.step.now small{color:#3a2a06}
.step.todo{opacity:.55}
.meter{height:10px;background:var(--rail);border-radius:5px;overflow:hidden;margin-top:18px}
.meter span{display:block;height:100%;background:var(--amber);border-radius:5px}
.meter.thin{height:4px;margin-top:8px}.meter.thin span{background:var(--fog)}
.topics{list-style:none;margin:16px 0 0;padding:0;counter-reset:t}
.topics li{counter-increment:t;padding:14px 0;border-top:1px solid var(--rail)}
.topic{display:flex;gap:12px;align-items:baseline}
.topic::before{content:counter(t,bengali);font:600 15px/1 "Barlow Condensed",sans-serif;color:var(--fog);min-width:1.2em}
.topic b{font:600 21px/1.25 "Barlow Condensed",sans-serif;letter-spacing:.01em;flex:1}
.score{font:600 18px/1 "Barlow Condensed",sans-serif;color:var(--amber)}
.angle{margin:6px 0 0;font-size:15.5px}
.topics li:first-child .meter.thin span{background:var(--amber)}
.ready{display:grid;grid-template-columns:minmax(0,3fr) minmax(260px,2fr);gap:28px;background:var(--deck);border-radius:8px;padding:20px;align-items:start}
.ready+.ready{margin-top:20px}
video{display:block;width:100%;aspect-ratio:16/9;background:#000;border-radius:4px}
button{font:inherit;cursor:pointer}
.go{width:100%;margin-top:18px;padding:15px 20px;border:0;border-radius:6px;background:var(--amber);color:var(--sea);font-weight:700;font-size:19px}
.go:hover{background:var(--amber-hi)}
.no{display:flex;gap:8px;margin-top:12px}
.no input,.login input{flex:1;min-width:0;background:var(--sea);color:var(--chalk);border:1px solid var(--line);border-radius:6px;padding:9px 12px;font:inherit;font-size:15px}
.no button{flex:none;border:1px solid var(--line);border-radius:6px;padding:9px 14px;background:none;color:var(--chalk);font-size:15px}
.no button:hover{border-color:var(--signal);color:#ffb4ab}
.library{list-style:none;margin:12px 0 0;padding:0}
.library li{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;padding:10px 0;border-top:1px solid var(--rail)}
.library small{grid-column:2;color:var(--fog);font-size:13.5px;overflow-wrap:anywhere}.library .held-why{color:#ffb4ab}
.tag{font-size:12.5px;padding:2px 8px;border-radius:3px;background:var(--rail);color:var(--fog);align-self:start;margin-top:2px}
.tag.pub{background:rgba(70,179,143,.18);color:#8fe0c2}.tag.held{background:rgba(229,88,76,.16);color:#ffb4ab}
.credit{margin:12px 0 0;display:grid;gap:14px}
.credit div{display:grid;grid-template-columns:1fr auto;gap:0 12px;align-items:baseline}
.credit dt{font-weight:600}.credit dd{margin:0;font:600 22px/1 "Barlow Condensed",sans-serif;color:var(--amber)}
.credit small{grid-column:1/-1;color:var(--fog);font-size:13.5px}
:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
.login{min-height:100vh;display:grid;place-items:center;padding:24px}
.login form{width:100%;max-width:380px;background:var(--deck);border-radius:10px;padding:36px 32px;border-top:6px solid var(--amber)}
.login .mark{font-size:34px;margin-bottom:6px}
.login p{color:var(--fog);margin:0 0 24px}
.login label{display:block;font-weight:600;margin-bottom:6px}
.login input{width:100%;padding:12px 14px;font-size:17px}
.login .go{margin-top:20px}
.login .problem{margin:0 0 18px}
@media(max-width:980px){.cols{grid-template-columns:minmax(0,1fr)}.ready{grid-template-columns:minmax(0,1fr)}}
@media(max-width:640px){main{padding:20px 16px 64px}.bar .in{padding:10px 16px;gap:12px}.now{padding:20px 18px;gap:14px}
.strip{grid-template-columns:repeat(2,minmax(0,1fr))}.film,.panel{padding:18px 16px}.bar nav{display:none}}
@media(prefers-reduced-motion:reduce){.now.live .lamp{animation:none}}
"""

# Fresh numbers every minute, but never while the owner is watching a film or typing a reason.
JS = """document.addEventListener('submit',function(e){var q=e.target.dataset.confirm;if(q&&!confirm(q))e.preventDefault()});
setInterval(function(){if(document.hidden)return;var a=document.activeElement;if(a&&(a.tagName==='INPUT'||a.tagName==='VIDEO'))return;
for(var v of document.querySelectorAll('video')){if(v.currentTime>0)return}location.reload()},60000);"""


def _shell(title: str, body: str, script: str = "") -> str:
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>{esc(title)}</title><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{FONTS}">
<style>{CSS}</style></head><body>{body}{f'<script>{script}</script>' if script else ''}</body></html>"""


def page(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    last = jsonio.read(runtime.cfg().data_dir / "tick.json", {}).get("last") or {}
    chans = channels.all_channels()
    many = len(chans) > 1
    nav = "".join(f'<a href="#{esc(c.slug)}">{esc(c.name)}</a>' for c in chans) if many else ""
    title = chans[0].name if len(chans) == 1 else "Studio"
    body = "".join(_channel(c, last, now, many, _credit() if i == 0 else "") for i, c in enumerate(chans)) or '<div class="now"><div><h2>এখনো কোনো চ্যানেল নেই</h2></div></div>'
    bar = f"""<header class="bar"><div class="in"><a class="mark" href="/studio/"><i></i>{esc(title)} স্টুডিও</a><nav>{nav}</nav>
<form method="post" action="logout"><button class="ghost">বের হন</button></form></div></header>"""
    return _shell(f"{title} স্টুডিও", f'{bar}<main>{body}</main>', JS)


def login(error: str = "") -> str:
    chans = channels.all_channels()
    title = chans[0].name if len(chans) == 1 else "Studio"
    problem = f'<p class="problem" role="alert">{esc(error)}</p>' if error else ""
    return _shell("ঢুকুন", f"""<main class="login"><form method="post" action="login">
<div class="mark"><i></i>{esc(title)} স্টুডিও</div><p>ভিডিও দেখা, প্রকাশ আর সিস্টেমের খবর, এক জায়গায়।</p>{problem}
<label for="pw">পাসওয়ার্ড</label><input id="pw" name="password" type="password" autocomplete="current-password" required autofocus>
<button class="go">ঢুকুন</button></form></main>""")


def message(text: str) -> str:
    return _shell("Studio", f'<main><div class="now bad"><span class="lamp"></span><div><h2>{esc(text)}</h2>'
                            f'<p><a href="/studio/">স্টুডিওতে ফিরুন</a></p></div></div></main>')
