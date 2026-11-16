"""The owner's studio: a menu of five pages over the files the line already writes. Nothing here calls an API or
changes anything; the buttons post to the app, which does.

  dashboard   the channel's numbers, the film being made, what waits for approval, the next subjects
  content     every film with its status
  production  each film in the making, step by step
  topics      the subjects the data picked, with their measurements
  agency      how each published film did, what it likely means, the Partner Program, what viewers ask (agency.cycle)
  system      free credit, quotas, and what the machine last decided"""
import html
import re
from datetime import datetime, timedelta, timezone

from studio.core import channel as channels
from studio.core import jsonio, runtime
from studio.core.state import ProductionStore
from studio.pipeline import steps as formats
from studio.production import render

BD = timezone(timedelta(hours=6), "BST")
_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_MONTHS = ("জানু", "ফেব্রু", "মার্চ", "এপ্রি", "মে", "জুন", "জুলাই", "আগ", "সেপ্টে", "অক্টো", "নভে", "ডিসে")
TICK_MINUTES = 10
MAKING = ("draft", "working")
PAGES = ("dashboard", "agency", "content", "production", "topics", "system")

STEP_NAMES = {"evidence": "তথ্য সংগ্রহ", "script": "স্ক্রিপ্ট", "voice": "ভয়েস", "shots": "দৃশ্য পরিকল্পনা",
              "assets": "ম্যাপ, ছবি, ফুটেজ", "render": "রেন্ডার", "thumb": "থাম্বনেইল", "package": "টাইটেল ও বর্ণনা",
              "check": "শেষ পরীক্ষা", "upload": "প্রাইভেট আপলোড", "short": "Short তৈরি ও আপলোড", "hd": "YouTube-এ HD তৈরি"}
STATUS = {"draft": ("তৈরি হচ্ছে", "blue"), "working": ("তৈরি হচ্ছে", "blue"), "ready": ("অনুমোদন বাকি", "amber"),
          "published": ("প্রকাশিত", "green"), "held": ("আটকে আছে", "red"), "dropped": ("বাদ", "grey")}

# ---- small helpers ------------------------------------------------------------------------------------------------


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def bn(n) -> str:
    return str(n).translate(_DIGITS)


def num(n) -> str:
    """Grouped the way Bangladesh writes numbers: 9,87,654."""
    s = str(int(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + groups + [tail])
    return bn(s)


def when(iso: str, now: datetime) -> str:
    t = datetime.fromisoformat(iso).astimezone(BD)
    clock = bn(t.strftime("%H:%M"))
    return clock if t.date() == now.astimezone(BD).date() else f"{bn(t.day)} {_MONTHS[t.month - 1]}, {clock}"


def _clock(seconds) -> str:
    m, s = divmod(int(round(seconds or 0)), 60)
    return f"{bn(m)}:{bn(f'{s:02d}')}"


def chip(text: str, tone: str) -> str:
    return f'<span class="chip {tone}">{esc(text)}</span>'


def _title(p) -> str:
    return p.steps.get("package", {}).get("title") or p.steps.get("script", {}).get("title") or p.title or p.id


def _order(p) -> list[str]:
    return (formats.REGISTRY.get(p.format) or formats.REGISTRY["explainer"]).order


# ---- what the machine is doing --------------------------------------------------------------------------------------


def _fault(p, now) -> str:
    """One short line, the rule text folded away: walls of it made a studio that was fixing itself look broken (11 Nov 2026)."""
    raw = p.note.removeprefix("trying again (last time: ")
    step = STEP_NAMES.get(raw.split(":", 1)[0].split(" ", 1)[0], "একটা ধাপ")
    if p.note.startswith("trying again"):
        line = f"{step}: আগের চেষ্টা নিয়ম পূরণ করেনি, আবার চেষ্টা চলছে"
    elif p.note.startswith("waiting"):
        line = "ফ্রি সীমার জন্য অপেক্ষা"
    else:
        line = f"{step}: নিয়ম পূরণ হয়নি, নিজে আবার বানাবে" + (f" · আবার চেষ্টা {when(p.retry_after, now)}" if p.retry_after else "")
    return f'<details class="alert"><summary>{esc(line)}</summary><p class="small">{esc(p.note)}</p></details>'


def state(plan: str | None, making: list) -> tuple[str, str]:
    """(tone, a few words) for the top bar."""
    if making:
        p = making[0]
        if p.note.startswith("waiting"):
            return "amber", "থেমে আছে: ফ্রি সীমা"
        if p.note and not p.note.startswith("trying again"):
            return "amber", "একটা ধাপ নিজে আবার বানাচ্ছে"
        step = next((s for s in _order(p) if s not in p.steps), None)
        return "green", f"চলছে: {STEP_NAMES.get(step, step)}" if step else "চলছে"
    if plan is None:
        return "grey", "এখনো চেক হয়নি"
    if plan.startswith("waiting"):
        return "amber", "অপেক্ষা: আজকের কোটা শেষ" if "quota" in plan.lower() else "অপেক্ষা"
    if plan == "enough waiting":
        return "amber", "অনুমোদনের অপেক্ষায় ৪টা"
    if plan.startswith("no niche"):
        return "red", "কোনো নিশ পাস করেনি"
    if plan == "nothing to make":
        return "grey", "নতুন বিষয় নেই"
    if plan.startswith("started") or plan == "busy":
        return "green", "নতুন ভিডিও শুরু"
    return "grey", plan[:40]


def _resume(plan: str | None, now: datetime) -> str:
    """When a quota wait ends: Google's day turns at midnight Pacific, 14:00 in Bangladesh."""
    if not plan or not plan.startswith("waiting") or "quota" not in plan.lower():
        return ""
    t = now.astimezone(BD).replace(hour=14, minute=0, second=0, microsecond=0)
    if t <= now:
        t += timedelta(days=1)
    return f"আবার শুরু {when(t.isoformat(), now)}"


# ---- one film ------------------------------------------------------------------------------------------------------


def detail(name: str, r: dict) -> str:
    g = r.get
    if name == "evidence" and "facts" in r:
        return f"{bn(g('facts'))}টা তথ্য, {bn(g('sources', 0))}টা উৎস"
    if name == "script" and "attempts" in r:
        return (f"{bn(g('attempts'))} বারে লেখা" + (f", {bn(g('cut'))} বাক্য বাদ" if g("cut") else "")
                + (f", {bn(len(g('doubted')))} বাক্যে সন্দেহ" if g("doubted") else ""))
    if name == "voice" and "seconds" in r:
        return f"{_clock(g('seconds'))} মিনিট, {num(g('words', 0))} শব্দ"
    if name == "shots" and "shots" in r:
        return f"{bn(g('shots'))}টা দৃশ্য"
    if name == "assets" and "maps" in r:
        return f"ম্যাপ {bn(g('maps'))}, ছবি {bn(g('photos', 0))}, আঁকা {bn(g('drawings', 0))}, ফুটেজ {bn(g('footage', 0))}" + (f", {bn(g('replaced'))} বাদ" if g("replaced") else "")
    if name == "render" and "chunks" in r:
        return f"{bn(g('chunks'))} অংশ"
    if name == "check" and "lufs" in r:
        return f"{bn(g('lufs'))} LUFS, {_clock(g('seconds'))}"
    if name == "upload" and g("video_id"):
        return "YouTube-এ প্রাইভেট"
    return ""


def progress(name: str, wd) -> tuple[int, int] | None:
    """(done, total) inside the two steps that take hours."""
    plan = jsonio.read(wd / "shots.json", None)
    if not plan:
        return None
    if name == "render":
        total = len(render.chunks(render.frames(plan["seconds"])))
        done = sum(1 for f in (wd / "render").glob("*.mp4") if not f.name.endswith(".part.mp4")) if (wd / "render").is_dir() else 0
        return min(done, total), total
    if name == "assets":
        need = [s for s in plan["shots"] if s["kind"] in ("map", "photo", "drawing", "footage")]
        return len([s for s in need if s.get("gone") or s.get("plate") or s.get("image") or s.get("clip")]), len(need)
    return None


def _bar(name: str, got) -> str:
    if not got or not got[1]:
        return ""
    pct = round(100 * got[0] / got[1])
    unit = "অংশ" if name == "render" else "দৃশ্য"
    return (f'<div class="bar-row"><div class="meter" role="progressbar" aria-valuenow="{pct}" aria-valuemin="0" aria-valuemax="100">'
            f'<span style="width:{pct}%"></span></div><span class="num">{bn(got[0])}/{bn(got[1])} {unit}</span></div>')


def _film(store, p, now: datetime, full: bool) -> str:
    order = _order(p)
    current = next((s for s in order if s not in p.steps), None)
    done = sum(s in p.steps for s in order)
    cells = []
    for n, name in enumerate(order, 1):
        cls = "done" if name in p.steps else "now" if name == current else "todo"
        info = detail(name, p.steps[name]) if name in p.steps else ("চলছে" if cls == "now" else "")
        cells.append(f'<li class="step {cls}"><span class="n">{bn(n)}</span><b>{STEP_NAMES.get(name, name)}</b><small>{esc(info)}</small></li>')
    got = progress(current, store.workdir(p)) if current else None
    note = _fault(p, now) if p.note else ""
    meta = f'ধাপ {bn(done)}/{bn(len(order))}' + (f' · শুরু {when(p.created, now)}' if p.created else "")
    why = f'<p class="sub">{esc(p.topic.get("why", ""))}</p>' if full and p.topic.get("why") else ""
    strip = f'<ol class="strip">{"".join(cells)}</ol>' if full else ""
    now_step = (f'<p class="current">এখন: <b>{STEP_NAMES.get(current, current)}</b></p>' if current and not full else "")
    return f"""<div class="film"><div class="film-head"><div><h3>{esc(_title(p))}</h3>{why}</div><span class="muted num">{meta}</span></div>
{now_step}{strip}{_bar(current, got)}{note}</div>"""


def _thumb(store, p) -> str:
    key = f"{store.channel.slug}/{p.id}"
    if (store.workdir(p) / "thumb.jpg").exists():
        return f'<img class="thumb" src="v/{key}/thumb.jpg" alt="" loading="lazy">'
    return '<span class="thumb empty" aria-hidden="true"></span>'


def _alternates(store, p) -> str:
    """The other thumbnails and titles, to put into YouTube's Test & Compare by hand (it has no API)."""
    key = f"{store.channel.slug}/{p.id}"
    alts = [n for n in ("thumb_2.jpg", "thumb_3.jpg") if (store.workdir(p) / n).exists()]
    titles = p.steps.get("package", {}).get("titles", [])[1:]
    out = ""
    if alts:
        imgs = "".join(f'<a href="v/{key}/{n}" download><img class="thumb" src="v/{key}/{n}" alt="বিকল্প থাম্বনেইল" loading="lazy"></a>' for n in alts)
        out += f'<p class="muted small">Test &amp; Compare-এর জন্য আরো দুটো থাম্বনেইল (ক্লিক করে নামান):</p><div class="alts">{imgs}</div>'
    if titles:
        out += '<p class="muted small">আরো দুটো টাইটেল:</p><ul class="small">' + "".join(f"<li>{esc(t)}</li>" for t in titles) + "</ul>"
    return out


def _approval(store, p) -> str:
    key = f"{store.channel.slug}/{p.id}"
    wd = store.workdir(p)
    poster = f' poster="v/{key}/thumb.jpg"' if (wd / "thumb.jpg").exists() else ""
    kept = str((p.steps.get("keep") or {}).get("drive") or "")
    if (wd / "final.mp4").exists():
        player = f'<video controls preload="metadata"{poster} src="v/{key}/final.mp4"></video>'
    elif re.fullmatch(r"[A-Za-z0-9_-]{5,}", kept):  # the film went to the owner's Drive; it plays from there
        player = f'<iframe class="drive" src="https://drive.google.com/file/d/{kept}/preview" allow="autoplay; fullscreen" allowfullscreen></iframe>'
    elif re.fullmatch(r"[A-Za-z0-9_-]{5,}", str((p.steps.get("upload") or {}).get("video_id") or "")):  # YouTube is its only home
        vid = p.steps["upload"]["video_id"]
        player = f'<div class="novideo"><a href="https://youtu.be/{vid}" target="_blank" rel="noopener">YouTube-এ দেখুন</a></div>'
    else:
        player = '<div class="novideo">ভিডিও ফাইল এই সার্ভারে নেই</div>'
    error = f'<p class="alert">{esc(p.note)}</p>' if p.note else ""
    secs = p.steps.get("check", {}).get("seconds") or p.steps.get("voice", {}).get("seconds")
    length = f'<span class="muted num">{_clock(secs)}</span>' if secs else ""
    why = f'<p class="sub">{esc(p.topic["why"])}</p>' if p.topic.get("why") else ""
    if store.channel.auto_publish:  # housekeeping.PUBLISH_HOUR is 15 UTC, 9 pm in Bangladesh
        why += '<p class="muted small">আপনাকে কিছু করতে হবে না: প্রতিদিন বাংলাদেশ সময় রাত ৯টায় একটা করে নিজে থেকেই প্রকাশ হয়।</p>'
    return f"""<div class="approve"><div class="screen">{player}</div><div class="decide">
<p class="muted small">{esc(store.channel.name)} {length}</p><h3>{esc(_title(p))}</h3>{why}{error}{_alternates(store, p)}
<form method="post" action="approve/{key}" data-confirm="এই ভিডিও এখনই সবার জন্য প্রকাশ হবে।"><button class="btn primary wide">প্রকাশ করুন</button></form>
<form class="reject" method="post" action="reject/{key}" data-confirm="এই ভিডিও বাদ দেবেন? YouTube থেকে মুছে যাবে।">
<input name="reason" required placeholder="বাদ দেওয়ার কারণ" aria-label="বাদ দেওয়ার কারণ"><button class="btn">বাদ দিন</button></form></div></div>"""


# ---- the pages ------------------------------------------------------------------------------------------------------


def _card(title: str, body: str, extra: str = "", cls: str = "") -> str:
    return f'<section class="card {cls}"><header><h2>{title}</h2>{extra}</header>{body}</section>'


def _empty(text: str) -> str:
    return f'<p class="empty">{esc(text)}</p>'


def _kpis(ch, films, now: datetime) -> str:
    st = jsonio.read(ch.data / "stats.json", {})

    def tile(label, value, foot=""):
        return f'<div class="kpi"><span class="label">{label}</span><span class="value num">{value}</span><span class="foot">{foot}</span></div>'
    have = "subscribers" in st
    foot = f"YouTube, {when(st['at'], now)}" if have else "YouTube থেকে আসেনি"
    count = lambda s: sum(p.status == s for p in films)  # noqa: E731
    return ('<div class="kpis">'
            + tile("সাবস্ক্রাইবার", num(st["subscribers"]) if have else "—", foot)
            + tile("মোট ভিউ", num(st["views"]) if have else "—", foot)
            + tile("প্রকাশিত ভিডিও", num(count("published")), f"YouTube-এ মোট {num(st['videos'])}" if have else "")
            + tile("অনুমোদন বাকি", num(count("ready")), "আপনার সিদ্ধান্তের অপেক্ষায়" if count("ready") else "")
            + "</div>")


def _topic_rows(ch, films, limit=None) -> tuple[list, dict | None]:
    found = jsonio.read(ch.data / "topics.json", None)
    if not found:
        return [], None
    made = {(p.topic.get("name") or "").casefold() for p in films}
    rows = [t for t in found.get("topics", []) + found.get("explore", []) if t.get("name", "").casefold() not in made]
    return rows[:limit] if limit else rows, found


def _measure(t: dict) -> str:
    g = t.get
    ratio = f"{bn(g('best_ratio'))}×" if g("best_ratio") else "—"
    demand = num(g("demand")) if g("demand") is not None else "—"
    crowd = f"{bn(round(100 * g('crowd')))}%" if g("crowd") is not None else "—"
    age = f"{bn(g('days_since'))} দিন" if g("days_since") is not None else "—"
    return (f"<td class='r num'>{bn(g('broke_out', '—'))}</td><td class='r num'>{ratio}</td>"
            f"<td class='r num'>{demand}</td><td class='r num'>{crowd}</td><td class='r num'>{age}</td>")


def _next_table(rows, full: bool) -> str:
    top = max([t.get("score", 0) for t in rows] or [1]) or 1
    extra = ("<th class='r'>চ্যানেলে হিট</th><th class='r'>সেরা গুণ</th><th class='r'>উইকি ভিউ/মাস</th>"
             "<th class='r'>ভিড়</th><th class='r'>শেষ হিট</th>") if full else ""
    head = f"<tr><th>#</th><th>বিষয়</th><th class='r'>স্কোর</th>{extra}</tr>"
    body = []
    for i, t in enumerate(rows, 1):
        bar = f'<div class="meter thin"><span style="width:{max(4, round(100 * t.get("score", 0) / top))}%"></span></div>'
        angle = f'<span class="sub">{esc(t["angle"])}</span>' if t.get("angle") else ""
        why = f'<span class="sub why">{esc(t.get("why", ""))}</span>' if full and t.get("why") else ""
        cells = (f"<td class='num muted'>{bn(i)}</td><td><b>{esc(t['name'])}</b>{angle}{why}</td>"
                 f"<td class='r num score'>{bn(round(t.get('score', 0), 1))}{bar}</td>")
        body.append(f"<tr>{cells}{_measure(t) if full else ''}</tr>")
    return f'<div class="table-wrap"><table class="table">{head}{"".join(body)}</table></div>'


def _dashboard(ch, store, films, plan, now) -> str:
    making = [p for p in films if p.status in MAKING]
    if making:
        prod = "".join(_film(store, p, now, full=False) for p in making)
    else:
        tone, text = state(plan, making)
        prod = f'<div class="idle">{chip(text, tone)}<span class="muted">{esc(_resume(plan, now))}</span></div>'
    rows, found = _topic_rows(ch, films, 5)
    nxt = _next_table(rows, False) if rows else _empty("তালিকা এখনো তৈরি হয়নি" if not found else "সব বিষয় বানানো হয়ে গেছে")
    held = [p for p in films if p.status == "held"]
    held_html = (_card("আটকে আছে", "".join(_held(store, p) for p in held), cls="warn") if held else "")
    return ('<div class="grid2">' + _card("প্রোডাকশন", prod, '<a class="more" href="?p=production">বিস্তারিত</a>')
            + _card("পরের বিষয়", nxt, '<a class="more" href="?p=topics">সব দেখুন</a>') + "</div>" + held_html)


def _held(store, p) -> str:
    key = f"{store.channel.slug}/{p.id}"
    return (f'<div class="row held"><div><b>{esc(_title(p))}</b><p class="alert">{esc(p.note)}</p></div>'
            f'<form method="post" action="retry/{key}"><button class="btn">আবার চেষ্টা</button></form></div>')


def _approvals(chans) -> str:
    items = []
    for ch in chans:
        store = ProductionStore(ch)
        items += [_approval(store, p) for p in store.all() if p.status == "ready"]
    if not items:
        return ""
    return _card(f"অনুমোদনের অপেক্ষায় <span class='count'>{bn(len(items))}</span>", "".join(items), cls="queue")


def _content(store, films, now) -> str:
    if not films:
        return _card("সব ভিডিও", _empty("এখনো কোনো ভিডিও নেই"))
    rows = []
    for p in sorted(films, key=lambda p: p.created, reverse=True):
        label, tone = STATUS[p.status]
        vid = p.steps.get("upload", {}).get("video_id")
        link = f'<a href="https://youtu.be/{esc(vid)}" target="_blank" rel="noopener">YouTube</a>' if vid and p.status == "published" else ""
        secs = p.steps.get("check", {}).get("seconds") or p.steps.get("voice", {}).get("seconds")
        bad = " bad" if p.status == "held" else ""
        note = f'<span class="sub{bad}">{esc(p.note)}</span>' if p.note and p.status in ("held", "dropped") else ""
        rows.append(f"<tr><td class='tcell'>{_thumb(store, p)}</td><td><b>{esc(_title(p))}</b>{note}</td>"
                    f"<td>{chip(label, tone)}</td><td class='r num'>{_clock(secs) if secs else '—'}</td>"
                    f"<td class='r num muted'>{when(p.created, now) if p.created else '—'}</td><td class='r'>{link}</td></tr>")
    table = ("<div class='table-wrap'><table class='table'><tr><th></th><th>ভিডিও</th><th>অবস্থা</th><th class='r'>দৈর্ঘ্য</th>"
             f"<th class='r'>শুরু</th><th></th></tr>{''.join(rows)}</table></div>")
    return _card(f"সব ভিডিও <span class='count'>{bn(len(films))}</span>", table)


def _production(store, films, plan, now) -> str:
    making = [p for p in films if p.status in MAKING]
    if not making:
        tone, text = state(plan, making)
        return _card("এখন তৈরি হচ্ছে", f'<div class="idle">{chip(text, tone)}<span class="muted">{esc(_resume(plan, now))}</span></div>')
    return "".join(_card("এখন তৈরি হচ্ছে", _film(store, p, now, full=True)) for p in making)


def _topics(ch, films, now) -> str:
    rows, found = _topic_rows(ch, films)
    if not found:
        return _card("টপিক", _empty("তালিকা এখনো তৈরি হয়নি। কোটা ফিরলে প্রথম খোঁজা হবে।"))
    test = jsonio.read(runtime.cfg().data_dir / "discovery" / f"clone_test-{now:%Y-%m}.json", None)
    niche = found.get("niche") or (test or {}).get("chosen") or "—"
    meta = (f'<div class="facts"><div><span class="label">নিশ</span><b>{esc(niche)}</b></div>'
            f'<div><span class="label">খোঁজা হয়েছে</span><b class="num">{when(found["at"], now)}</b></div>'
            f'<div><span class="label">চ্যানেল দেখা</span><b class="num">{bn(found.get("channels", "—"))}</b></div>'
            f'<div><span class="label">বাকি বিষয়</span><b class="num">{bn(len(rows))}</b></div></div>')
    body = _next_table(rows, True) if rows else _empty("সব বিষয় বানানো হয়ে গেছে")
    return meta + _card("পরের বিষয়", body, '<span class="muted small">ওপরেরটা আগে বানানো হবে</span>')


HEALTH = {"early": ("শুরুর পর্যায়: সিদ্ধান্তের মতো তথ্য এখনো জমেনি", "blue"), "growing": ("ভালো চলছে: বড় কোনো সমস্যা ধরা পড়েনি", "green"),
          "needs attention": ("নজর দরকার: নিচে কারণ আর করণীয়", "amber")}
FINDING = {"too_early": "ভিউ এখনো খুব কম, তাই কিছু নিশ্চিত বলা যাচ্ছে না; বাকি সবকিছু শুধু ইঙ্গিত",
           "few_impressions": "YouTube ভিডিওটা কম মানুষকে দেখিয়েছে: বিষয়ের চাহিদা কম, বা চ্যানেলের দর্শকের আগ্রহের সঙ্গে মেলেনি",
           "packaging": "মানুষ দেখেছে কিন্তু ক্লিক করেনি: টাইটেল আর থাম্বনেইল যথেষ্ট টানেনি",
           "weak_opening": "শুরুর ৩০ সেকেন্ডে অনেকে চলে গেছে: শুরুটা ধরে রাখতে পারেনি",
           "low_retention": "মাঝপথে অনেকে চলে গেছে: কোনো অংশ ধীর, ঘন বা নতুন প্রশ্নহীন",
           "weak_conversion": "দেখেছে কিন্তু সাবস্ক্রাইব করেনি: চ্যানেল আবার কী দেবে তা বোঝানো যায়নি",
           "found_by": "দর্শক কোথা থেকে এসেছে"}
SURE = {"low": "ইঙ্গিত মাত্র", "medium": "মোটামুটি নিশ্চিত", "high": "নিশ্চিত"}
CHANGE = {"subject": "বিষয় বাছাই", "packaging": "টাইটেল ও থাম্বনেইল", "opening": "ভিডিওর শুরু", "story": "গল্পের মাঝের অংশ ও গতি",
          "positioning": "চ্যানেলের প্রতিশ্রুতি"}
TIER = {"fan funding": "প্রথম ধাপ (ফ্যান ফান্ডিং)", "full": "পূর্ণ সদস্যপদ (বিজ্ঞাপনের আয়)"}


def _agency(ch, now) -> str:
    r = jsonio.read(ch.data / "agency" / "report.json", None)
    if not r:
        return _card("এজেন্সি", _empty("এজেন্সির হিসাব এখনো চলেনি (python -m studio agency)"))
    text, tone = HEALTH.get(r.get("health"), ("—", "grey"))
    head = _card("চ্যানেলের অবস্থা", f'<div class="idle">{chip(text, tone)}<span class="muted">হিসাব {when(r["at"], now)}</span></div>')
    rows = []
    for v in r.get("videos") or []:
        ctr = f"{bn(round(100 * v['ctr'], 1))}%" if isinstance(v.get("ctr"), (int, float)) else "আসেনি"
        kept = f"{bn(round(100 * v['kept_at_30s']))}%" if isinstance(v.get("kept_at_30s"), (int, float)) else "—"
        notes = "".join(f'<li>{esc(FINDING.get(f["code"], f["code"]))} <span class="sub">({esc(f["evidence"])}; {SURE.get(f["confidence"], "")}'
                        + (f'; বদলাতে হবে: {CHANGE[f["change"]]}' if f.get("change") in CHANGE else "") + ")</span></li>"
                        for f in v.get("findings") or [])
        rows.append(f"<tr><td><b>{esc(v.get('title', v.get('id', '')))}</b><ul class='sub'>{notes}</ul></td><td class='r num'>{num(v.get('views', 0))}</td>"
                    f"<td class='r num'>{bn(round(v.get('avg_percent') or 0))}%</td><td class='r num'>{kept}</td><td class='r num'>{ctr}</td>"
                    f"<td class='r num'>{num(v.get('subs_gained', 0))}</td></tr>")
    table = ("<div class='table-wrap'><table class='table'><tr><th>ভিডিও ও তার মানে</th><th class='r'>ভিউ</th><th class='r'>গড়ে দেখা</th>"
             "<th class='r'>৩০ সেকেন্ডে আছে</th><th class='r'>ক্লিক হার</th><th class='r'>নতুন সাবস্ক্রাইবার</th></tr>" + "".join(rows) + "</table></div>") if rows else _empty("এখনো কোনো প্রকাশিত ভিডিও নেই")
    films = _card("প্রকাশিত ভিডিও", table)
    m = r.get("monetization") or {}
    way = lambda t: "পূরণ হয়েছে" if t["met"] else f"{bn(t['percent'])}% পথ"  # noqa: E731
    tiers = "".join(f'<p><b>{TIER.get(t["name"], t["name"])}</b>: {way(t)}'
                    f'<div class="meter thin"><span style="width:{max(2, min(100, round(t["percent"])))}%"></span></div></p>' for t in m.get("tiers") or [])
    money = _card("ইউটিউব পার্টনার প্রোগ্রাম", (f'<p class="muted">সাবস্ক্রাইবার {num(m.get("subscribers", 0))}, গত ১২ মাসে দেখা {bn(m.get("watch_hours_12m", 0))} ঘণ্টা, '
                                              f'গত ৯০ দিনে আপলোড {bn(m.get("uploads_90d", 0))}টি। শুধু অগ্রগতি দেখানো হয়, কবে পূরণ হবে তা কেউ নিশ্চিত বলতে পারে না।</p>' + tiers) if m else _empty("হিসাব আসেনি"))
    c = r.get("community") or {}
    asks = "".join(f'<li>{esc(q["text"][:200])}</li>' for q in (c.get("questions") or [])[:5])
    talk = _card("দর্শকের কথা", (f'<p class="muted">মোট মন্তব্য {num(c.get("comments") or 0)}; উত্তরের খসড়া শুধু আপনার অনুমোদনের জন্য, নিজে থেকে কিছু পোস্ট হয় না।</p>'
                                + (f"<ul>{asks}</ul>" if asks else _empty("এখনো কোনো প্রশ্ন নেই"))) if c else _empty("হিসাব আসেনি"))
    missing = "".join(f"<li>{esc(x)}</li>" for x in r.get("unavailable") or [])
    gaps = _card("যা এখনো জানা যায়নি", f"<p class='muted'>ইমপ্রেশন আর ক্লিক হার YouTube কয়েক দিন দেরিতে পাঠায়; যা পাওয়া যায় না তা আন্দাজ করা হয় না।</p><ul class='sub'>{missing}</ul>") if missing else ""
    failed = _card("চলেনি", esc(", ".join(r["failed"])), cls="warn") if r.get("failed") else ""
    return head + films + _plan(r) + '<div class="grid2">' + money + talk + "</div>" + _field(r) + '<div class="grid2">' + _tests(r) + _deals(r) + "</div>" + gaps + failed


def _plan(r: dict) -> str:
    st = r.get("strategy") or {}
    if not st:
        return ""
    pillars = "".join(f'<li><b>{esc(p["name"])}</b> <span class="sub">{esc(p.get("promise", ""))}</span></li>' for p in st.get("pillars") or [])
    series = "".join(f'<li><b>{esc(x["name"])}</b> <span class="sub">{esc(x.get("idea", ""))}</span></li>' for x in st.get("series") or [])
    rows = "".join(f"<tr><td class='num'>{esc(c['at'][:10])}</td><td><b>{esc(c['subject'])}</b><span class='sub why'>{esc(c.get('why', ''))}</span></td>"
                   f"<td>{esc(c.get('pillar', ''))}</td></tr>" for c in st.get("calendar") or [])
    cal = (f"<div class='table-wrap'><table class='table'><tr><th>তারিখ</th><th>বিষয় ও কেন</th><th>স্তম্ভ</th></tr>{rows}</table></div>"
           if rows else _empty("ক্যালেন্ডারে বিষয় নেই"))
    return ('<div class="grid2">' + _card("চ্যানেলের স্তম্ভ ও সিরিজ", (f"<ul>{pillars}</ul>" if pillars else _empty("এখনো ঠিক হয়নি"))
                                         + (f"<p class='muted'>সিরিজ</p><ul>{series}</ul>" if series else ""))
            + _card("পরের বিষয়ের ক্যালেন্ডার", "<p class='muted'>প্রোডাকশন চালু হলে এই ক্রমে বানানো হবে; এটা পরিকল্পনা, নিজে থেকে কিছু শুরু হয় না।</p>" + cal) + "</div>")


def _field(r: dict) -> str:
    m = r.get("market") or {}
    if not m:
        return ""
    if m.get("unavailable") and not m.get("channels"):
        return _card("বাজার ও প্রতিযোগী", _empty(" ".join(m["unavailable"])))
    f = (m.get("formats") or {})
    b, o = f.get("breakouts") or {}, f.get("others") or {}
    pct = lambda x: f"{bn(round(100 * (x or 0)))}%"  # noqa: E731
    shape = (f"<p>যে ভিডিওগুলো নিজের চ্যানেলের সাধারণ ভিউয়ের তিনগুণ পেয়েছে, তাদের {pct(b.get('starts_how_why'))} টাইটেল শুরু হয় How/Why দিয়ে "
             f"(বাকিদের {pct(o.get('starts_how_why'))}); সংখ্যা আছে {pct(b.get('number'))} টাইটেলে (বাকিদের {pct(o.get('number'))})।</p>")
    words = ", ".join(esc(x[0]) for x in (m.get("phrases") or [])[:8])
    asks = "".join(f"<li>{esc(q)}</li>" for q in (m.get("questions") or [])[:8])
    ch = m.get("changes") or {}
    moved = f"<p class='muted'>আগের হিসাবের পর নতুন চ্যানেল {bn(ch.get('new_channels', 0))}টি, বেশি আপলোড করছে {bn(len(ch.get('busier') or []))}টি।</p>" if ch else ""
    return _card("বাজার ও প্রতিযোগী", f"<p class='muted'>এই ক্ষেত্রের {num(m.get('channels', 0))}টি চ্যানেলের প্রকাশ্য ভিডিও থেকে; "
                 f"নিজের গড়ের তিনগুণ পাওয়া ভিডিও {num(m.get('breakouts', 0))}টি। অন্যের গোপন হিসাব দেখা যায় না, দেখানোও হয় না।</p>" + shape
                 + (f"<p>বারবার ফিরে আসা বিষয়: {words}</p>" if words else "") + (f"<p class='muted'>মানুষ YouTube-এ যা খোঁজে:</p><ul>{asks}</ul>" if asks else "") + moved)


def _tests(r: dict) -> str:
    rows = "".join(f'<li><b>{esc(e["kind"])}</b>: {esc(" / ".join(e.get("variants") or []))} <span class="sub">({esc(e.get("status", ""))}'
                   + (f'; ফল: {esc(e["result"]["verdict"])}' if e.get("result") else "") + ")</span></li>" for e in r.get("experiments") or [])
    return _card("পরীক্ষা (টাইটেল ও থাম্বনেইল)", (f"<p class='muted'>প্রতিটা পরীক্ষা আপনার অনুমোদনের অপেক্ষায় থাকে; YouTube Studio-র Test &amp; Compare-এ চালানো হয়। "
                                                f"যথেষ্ট ইমপ্রেশন না হলে কোনো বিজয়ী ঘোষণা হয় না।</p><ul>{rows}</ul>") if rows else _empty("এখনো কোনো পরীক্ষার প্রস্তাব নেই"))


def _deals(r: dict) -> str:
    d = r.get("business") or {}
    if not d:
        return ""
    cats = "".join(f'<li>{esc(c["kind"])} <span class="sub">(মিল {bn(c.get("fit", 0))}/৫)</span></li>' for c in d.get("categories") or [])
    state = "স্পনসরের কাছে যাওয়ার মতো" if d.get("ready") else "স্পনসরের কাছে যাওয়ার সময় এখনো নয়"
    return _card("স্পনসর ও ব্যবসা", f"<p><b>{state}</b> <span class='sub'>({esc(d.get('why', ''))})</span></p>"
                 + (f"<p class='muted'>যে ধরনের স্পনসর মানাতে পারে (যোগাযোগের আগে যাচাই দরকার):</p><ul>{cats}</ul>" if cats else "")
                 + "<p class='muted'>কোনো বার্তা নিজে থেকে পাঠানো হয় না; খসড়া আপনার অনুমোদনের জন্য।</p>")


def _system(chans, last, now) -> str:
    led = runtime.ledger()
    cfg = runtime.cfg()
    cf_pct = round(100 * led.cf_left() / cfg.cf_daily_neurons) if cfg.cf_daily_neurons else 0
    modal = bn(f"{led.modal_left():.2f}")
    quotas = ("<div class='table-wrap'><table class='table'><tr><th>সেবা</th><th class='r'>বাকি</th><th class='r'>নতুন হয়</th></tr>"
              f"<tr><td><b>Modal</b><span class='sub'>GPU ক্রেডিট, এই মাসে</span></td><td class='r num'>${modal}</td><td class='r muted'>মাসের ১ তারিখ</td></tr>"
              f"<tr><td><b>Cloudflare AI</b><span class='sub'>দৈনিক সীমা</span></td><td class='r num'>{bn(cf_pct)}%</td><td class='r muted num'>প্রতিদিন ০৬:০০</td></tr>"
              "<tr><td><b>Gemini</b><span class='sub'>দুই key, শেষ হলে Gemma ও অন্য ফ্রি মডেল</span></td><td class='r muted'>দৈনিক</td><td class='r muted num'>প্রতিদিন ১৪:০০</td></tr>"
              "<tr><td><b>YouTube API</b><span class='sub'>শুধু আপলোড; খোঁজা আর গোনা কোটা ছাড়া</span></td><td class='r muted'>দৈনিক</td><td class='r muted num'>প্রতিদিন ১৪:০০</td></tr>"
              "<tr><td><b>Kaggle GPU</b><span class='sub'>সপ্তাহে ৩০ ঘণ্টা</span></td><td class='r muted'>—</td><td class='r muted'>শনিবার ০৬:০০</td></tr></table></div>")
    plans = (last.get("plans") or {}) if last else {}
    decided = "".join(f"<tr><td><b>{esc(c.name)}</b></td><td class='mono small'>{esc(plans.get(c.slug, '—'))}</td></tr>" for c in chans)
    at = f'শেষ চেক {when(last["at"], now)}, প্রতি {bn(TICK_MINUTES)} মিনিটে' if last.get("at") else "এখনো চেক হয়নি"
    tick = f"<div class='table-wrap'><table class='table'><tr><th>চ্যানেল</th><th>শেষ সিদ্ধান্ত</th></tr>{decided}</table></div>"
    return '<div class="grid2">' + _card("ফ্রি সীমা", quotas) + _card("সিস্টেম", tick, f'<span class="muted small num">{at}</span>') + "</div>"


# ---- frame ----------------------------------------------------------------------------------------------------------

ICONS = {
    "dashboard": '<path d="M3 13h8V3H3zm0 8h8v-6H3zm10 0h8V11h-8zm0-18v6h8V3z"/>',
    "content": '<path d="M4 6h16v12H4z" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 9.5v5l4.5-2.5z"/>',
    "production": '<path d="M4 4h2l2 4h3L9 4h2l2 4h3l-2-4h2l2 4h2V6a2 2 0 0 0-2-2H4zM2 10v8a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-8z"/>',
    "topics": '<path d="M3 17l6-6 4 4 8-8M15 7h6v6" fill="none" stroke="currentColor" stroke-width="2"/>',
    "system": '<path d="M4 4h16v6H4zm0 10h16v6H4z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="8" cy="7" r="1.3"/><circle cx="8" cy="17" r="1.3"/>',
    "agency": '<path d="M4 20V10m6 10V4m6 16v-7m6 7H2" fill="none" stroke="currentColor" stroke-width="2"/>',
}
NAMES = {"dashboard": "ড্যাশবোর্ড", "agency": "এজেন্সি", "content": "কনটেন্ট", "production": "প্রোডাকশন", "topics": "টপিক", "system": "সিস্টেম"}

FONTS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Noto+Sans+Bengali:wght@400;500;600;700&display=swap"

CSS = """
:root{--bg:#f5f6f8;--surface:#fff;--line:#e3e6eb;--line2:#eef0f3;--ink:#0f1728;--ink2:#344054;--mute:#667085;--brand:#f2a31c;--navy:#0b1f3a;--navy2:#16325c;
--blue:#2563eb;--blue-bg:#e8effd;--green:#15803d;--green-bg:#e6f4ea;--amber:#b45309;--amber-bg:#fdf1dc;--red:#b42318;--red-bg:#fdecea;--grey:#475467;--grey-bg:#eef0f3}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink);font:400 14.5px/1.5 Inter,"Noto Sans Bengali",system-ui,sans-serif}
a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
.num{font-variant-numeric:tabular-nums}
.app{display:grid;grid-template-columns:240px minmax(0,1fr);min-height:100vh;background:linear-gradient(90deg,var(--navy) 240px,var(--bg) 240px)}
.side{background:var(--navy);color:#cfd8e6;display:flex;flex-direction:column;position:sticky;top:0;height:100vh}
.logo{display:flex;align-items:center;gap:10px;padding:20px 20px 18px;font:700 17px/1 Inter,sans-serif;color:#fff;letter-spacing:.01em}
.logo i{width:22px;height:22px;border-radius:6px;background:var(--brand);display:grid;place-items:center}
.logo i::after{content:"";border-left:8px solid var(--navy);border-top:5px solid transparent;border-bottom:5px solid transparent;margin-left:2px}
.chan{margin:0 12px 14px;padding:10px 12px;border-radius:8px;background:var(--navy2);display:flex;align-items:center;gap:10px}
.chan .av{width:32px;height:32px;border-radius:50%;background:var(--brand);color:var(--navy);font-weight:700;display:grid;place-items:center;flex:none}
.chan img.av{object-fit:cover}
.chan b{color:#fff;font-weight:600;display:block;font-size:14px;line-height:1.2}.chan small{color:#9fb0c8;font-size:12px}
.chan-pick{margin:-8px 12px 14px;display:flex;flex-direction:column;gap:2px}
.chan-pick a{color:#9fb0c8;font-size:13px;padding:4px 12px;border-radius:6px}.chan-pick a:hover{background:var(--navy2);text-decoration:none;color:#fff}
.side nav{display:flex;flex-direction:column;gap:2px;padding:0 12px}
.side nav a{display:flex;align-items:center;gap:12px;color:#cfd8e6;padding:9px 12px;border-radius:8px;font-weight:500}
.side nav a:hover{background:var(--navy2);text-decoration:none;color:#fff}
.side nav a[aria-current]{background:#fff;color:var(--navy)}
.side nav svg{width:19px;height:19px;fill:currentColor;flex:none}
.side .out{margin-top:auto;padding:14px 12px 18px}
.side .out button{width:100%;text-align:left;background:none;border:0;color:#9fb0c8;padding:9px 12px;border-radius:8px;font:inherit;cursor:pointer}
.side .out button:hover{background:var(--navy2);color:#fff}
.top{display:flex;align-items:center;gap:16px;padding:18px 32px;background:var(--surface);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:4}
.top h1{font:600 20px/1.2 Inter,"Noto Sans Bengali",sans-serif;margin:0}
.top .state{margin-left:auto;display:flex;align-items:center;gap:12px}
.top .seen{color:var(--mute);font-size:13px}
.page{padding:28px 32px 64px;max-width:1360px}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:600;padding:3px 10px;border-radius:999px;white-space:nowrap}
.chip::before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.chip.blue{color:var(--blue);background:var(--blue-bg)}.chip.green{color:var(--green);background:var(--green-bg)}
.chip.amber{color:var(--amber);background:var(--amber-bg)}.chip.red{color:var(--red);background:var(--red-bg)}.chip.grey{color:var(--grey);background:var(--grey-bg)}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:20px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:16px 18px;display:flex;flex-direction:column;gap:4px}
.kpi .label{color:var(--mute);font-size:13px;font-weight:500}
.kpi .value{font:600 28px/1.15 Inter,"Noto Sans Bengali",sans-serif;color:var(--ink)}
.kpi .foot{color:var(--mute);font-size:12px;min-height:18px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;margin-bottom:20px;overflow:hidden}
.card>header{display:flex;align-items:center;gap:12px;padding:14px 20px;border-bottom:1px solid var(--line2)}
.card h2{font:600 15.5px/1.3 Inter,"Noto Sans Bengali",sans-serif;margin:0}
.card .more{margin-left:auto;font-size:13px;font-weight:500}
.card>header .muted{margin-left:auto}
.card.warn{border-color:#f4c7c3}
.count{display:inline-block;min-width:22px;text-align:center;font-size:12px;background:var(--grey-bg);color:var(--grey);border-radius:999px;padding:1px 7px;margin-left:6px;vertical-align:1px}
.grid2{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:20px;align-items:start}
.muted{color:var(--mute)}.small{font-size:12.5px}.mono{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px}
.sub{display:block;color:var(--mute);font-size:12.5px;margin-top:2px;max-width:70ch}.sub.bad{color:var(--red)}.sub.why{color:#7a8597}
.empty{color:var(--mute);padding:18px 20px;margin:0}
.idle{display:flex;align-items:center;gap:12px;padding:18px 20px;flex-wrap:wrap}
.film{padding:18px 20px}.film+.film{border-top:1px solid var(--line2)}
.film-head{display:flex;gap:16px;align-items:flex-start;justify-content:space-between}
.film h3{font:600 16px/1.35 Inter,"Noto Sans Bengali",sans-serif;margin:0}
.film .sub{margin-top:4px}
.current{margin:10px 0 0;color:var(--ink2)}
.strip{list-style:none;margin:16px 0 0;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.step{border:1px solid var(--line);border-radius:8px;padding:10px 12px;min-height:82px;display:flex;flex-direction:column;gap:2px;background:#fafbfc}
.step .n{font-size:11.5px;font-weight:600;color:var(--mute)}
.step b{font-weight:600;font-size:13.5px}.step small{color:var(--mute);font-size:12px;line-height:1.35}
.step.done{background:var(--green-bg);border-color:#bfe3c9}.step.done .n{color:var(--green)}.step.done .n::after{content:" ✓"}
.step.now{background:var(--blue-bg);border-color:#9db8f2;box-shadow:inset 3px 0 0 var(--blue)}.step.now .n,.step.now small{color:var(--blue)}
.step.todo b{color:var(--mute);font-weight:500}
.bar-row{display:flex;align-items:center;gap:12px;margin-top:14px}
.meter{flex:1;height:8px;background:var(--grey-bg);border-radius:4px;overflow:hidden}
.meter span{display:block;height:100%;background:var(--blue);border-radius:4px}
.bar-row .num{font-size:12.5px;color:var(--ink2);white-space:nowrap}
.meter.thin{height:3px;margin-top:5px;min-width:60px}.meter.thin span{background:var(--brand)}
.alert{margin:12px 0 0;padding:9px 12px;border-radius:8px;background:var(--red-bg);color:var(--red);font-size:13px;overflow-wrap:anywhere}
.alert b{font-weight:600;margin-left:6px}
details.alert summary{cursor:pointer;font-weight:600}
details.alert p{margin:8px 0 0}
.row{padding:12px 20px}.row+.row{border-top:1px solid var(--line2)}
.row.held{display:flex;gap:16px;align-items:flex-start;justify-content:space-between}.row.held form{flex:none;margin-top:2px}
.table-wrap{overflow-x:auto}
.table{width:100%;border-collapse:collapse}
.table th{font-size:12px;font-weight:600;color:var(--mute);text-align:left;padding:10px 20px;background:#fafbfc;border-bottom:1px solid var(--line2);white-space:nowrap}
.table td{padding:11px 20px;border-bottom:1px solid var(--line2);vertical-align:top}
.table tr:last-child td{border-bottom:0}
.table b{font-weight:600}
.table .r{text-align:right}.score{font-weight:600;color:var(--ink)}
.tcell{width:96px;padding-right:0}
.thumb{display:block;width:96px;aspect-ratio:16/9;border-radius:6px;object-fit:cover;background:var(--grey-bg)}
.alts{display:flex;gap:8px;margin:6px 0 12px}.alts .thumb{width:150px}
.facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-bottom:20px}
.facts>div{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px 18px}
.facts .label{display:block;color:var(--mute);font-size:12.5px}.facts b{font-size:16px;font-weight:600}
.queue .approve{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(280px,1fr);gap:24px;padding:20px}
.queue .approve+.approve{border-top:1px solid var(--line2)}
video,iframe.drive{display:block;width:100%;aspect-ratio:16/9;background:#000;border-radius:8px;border:0}
.novideo{aspect-ratio:16/9;border-radius:8px;background:var(--grey-bg);display:grid;place-items:center;color:var(--mute)}
.decide h3{font:600 18px/1.35 Inter,"Noto Sans Bengali",sans-serif;margin:4px 0 0}
.decide .muted.small{margin:0}
.btn{font:inherit;font-weight:600;font-size:14px;border-radius:8px;padding:9px 16px;border:1px solid var(--line);background:var(--surface);color:var(--ink);cursor:pointer}
.btn:hover{background:#f3f4f6}
.btn.primary{background:var(--navy);border-color:var(--navy);color:#fff}.btn.primary:hover{background:var(--navy2)}
.btn.wide{width:100%;padding:12px 16px;margin-top:18px;font-size:15px}
.reject{display:flex;gap:8px;margin-top:10px}
.reject input,.login input{flex:1;min-width:0;font:inherit;font-size:14px;border:1px solid var(--line);border-radius:8px;padding:9px 12px;background:var(--surface);color:var(--ink)}
.reject input:focus,.login input:focus{outline:2px solid var(--blue);outline-offset:-1px;border-color:var(--blue)}
:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.login-wrap{min-height:100vh;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
.login-art{background:var(--navy);color:#fff;padding:48px;display:flex;flex-direction:column;justify-content:space-between}
.login-art .logo{padding:0;font-size:20px}
.login-art p{color:#9fb0c8;max-width:36ch;font-size:15px;margin:0}
.login-art h2{font:600 30px/1.25 Inter,"Noto Sans Bengali",sans-serif;margin:0 0 12px;max-width:18ch}
.login{display:grid;place-items:center;padding:32px;background:var(--surface)}
.login form{width:100%;max-width:360px}
.login h1{font:600 24px/1.3 Inter,"Noto Sans Bengali",sans-serif;margin:0 0 6px}
.login p{color:var(--mute);margin:0 0 24px}
.login label{display:block;font-weight:600;font-size:13.5px;margin-bottom:6px}
.login input{width:100%;padding:11px 14px;font-size:15px}
.login .alert{margin:0 0 16px}
@media(max-width:1100px){.grid2{grid-template-columns:minmax(0,1fr)}.queue .approve{grid-template-columns:minmax(0,1fr)}}
@media(max-width:860px){.app{grid-template-columns:minmax(0,1fr);background:var(--bg)}
.side{position:static;height:auto;flex-direction:row;align-items:center;flex-wrap:wrap;padding:8px 8px 0}
.logo{padding:8px 10px}.chan,.chan-pick{display:none}.side .out{margin:0 0 0 auto;padding:0}.side .out button{padding:8px 10px}
.side nav{order:3;width:100%;flex-direction:row;overflow-x:auto;padding:6px 0 8px;gap:4px}
.side nav a{white-space:nowrap;padding:7px 10px}.side nav svg{display:none}
.top{position:static;padding:14px 16px;flex-wrap:wrap}.top .state{margin-left:0;width:100%;flex-wrap:wrap}
.page{padding:16px 16px 48px}.kpis,.facts{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.strip{grid-template-columns:repeat(2,minmax(0,1fr))}.table th,.table td{padding:9px 12px}
.login-wrap{grid-template-columns:minmax(0,1fr)}.login-art{padding:24px 16px;gap:16px}.login-art h2{font-size:22px}}
"""

# Fresh numbers every minute, but never while the owner is watching a film or typing a reason.
JS = """document.addEventListener('submit',function(e){var q=e.target.dataset.confirm;if(q&&!confirm(q))e.preventDefault()});
setInterval(function(){if(document.hidden)return;var a=document.activeElement;if(a&&(a.tagName==='INPUT'||a.tagName==='VIDEO'))return;
for(var v of document.querySelectorAll('video')){if(v.currentTime>0)return}location.reload()},60000);"""


def _shell(title: str, body: str, script: str = "") -> str:
    tail = f"<script>{script}</script>" if script else ""
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>{esc(title)}</title><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="{FONTS}">
<style>{CSS}</style></head><body>{body}{tail}</body></html>"""


def _side(chans, ch, page: str) -> str:
    st = jsonio.read(ch.data / "stats.json", {}) if ch else {}
    if st.get("thumb", "").startswith("https://"):
        av = f'<img class="av" src="{esc(st["thumb"])}" alt="">'
    else:
        av = f'<span class="av">{esc(ch.name[:1]) if ch else "S"}</span>'
    me = f'<div class="chan">{av}<div><b>{esc(ch.name)}</b><small>চ্যানেল</small></div></div>' if ch else ""
    others = "".join(f'<a href="?p={page}&amp;c={esc(c.slug)}">{esc(c.name)}</a>' for c in chans if ch and c.slug != ch.slug)
    pick = f'<div class="chan-pick">{others}</div>' if others else ""
    cq = f"&amp;c={esc(ch.slug)}" if ch and len(chans) > 1 else ""
    links = []
    for p in PAGES:
        current = 'aria-current="page" ' if p == page else ""
        links.append(f'<a {current}href="?p={p}{cq}"><svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[p]}</svg>{NAMES[p]}</a>')
    return (f'<aside class="side"><div class="logo"><i></i>Studio</div>{me}{pick}<nav>{"".join(links)}</nav>'
            '<form class="out" method="post" action="logout"><button>বের হন</button></form></aside>')


def page(now: datetime | None = None, query: dict | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    query = query or {}
    name = query.get("p") if query.get("p") in PAGES else "dashboard"
    chans = channels.all_channels()
    ch = next((c for c in chans if c.slug == query.get("c")), chans[0] if chans else None)
    last = jsonio.read(runtime.cfg().data_dir / "tick.json", {}).get("last") or {}
    top = ""
    if ch is None:
        body = _card("চ্যানেল", _empty("এখনো কোনো চ্যানেল নেই"))
    else:
        store = ProductionStore(ch)
        films = store.all()
        plan = (last.get("plans") or {}).get(ch.slug)
        tone, text = state(plan, [p for p in films if p.status in MAKING])
        bits = [b for b in (_resume(plan, now), f'শেষ চেক {when(last["at"], now)}' if last.get("at") else "") if b]
        top = f'<div class="state">{chip(text, tone)}<span class="seen num">{esc(" · ".join(bits))}</span></div>'
        build = {"dashboard": lambda: _kpis(ch, films, now) + _approvals(chans) + _dashboard(ch, store, films, plan, now),
                 "content": lambda: _approvals([ch]) + _content(store, films, now),
                 "production": lambda: _production(store, films, plan, now),
                 "topics": lambda: _topics(ch, films, now),
                 "agency": lambda: _agency(ch, now),
                 "system": lambda: _system(chans, last, now)}
        body = build[name]()
    main = f'<main><header class="top"><h1>{NAMES[name]}</h1>{top}</header><div class="page">{body}</div></main>'
    return _shell(f"{NAMES[name]} | Studio", f'<div class="app">{_side(chans, ch, name)}{main}</div>', JS)


def login(error: str = "") -> str:
    problem = f'<p class="alert" role="alert">{esc(error)}</p>' if error else ""
    return _shell("ঢুকুন | Studio", f"""<div class="login-wrap"><div class="login-art"><div class="logo"><i></i>Studio</div>
<div><h2>ভিডিও তৈরি থেকে প্রকাশ, এক জায়গায়</h2><p>প্রোডাকশন, অনুমোদন, টপিক আর চ্যানেলের হিসাব।</p></div><span></span></div>
<main class="login"><form method="post" action="login"><h1>ঢুকুন</h1><p>স্টুডিওর পাসওয়ার্ড দিন</p>{problem}
<label for="pw">পাসওয়ার্ড</label><input id="pw" name="password" type="password" autocomplete="current-password" required autofocus>
<button class="btn primary wide">ঢুকুন</button></form></main></div>""")


def message(text: str) -> str:
    return _shell("Studio", f'<div class="login-wrap"><div class="login-art"><div class="logo"><i></i>Studio</div></div>'
                            f'<main class="login"><div><p class="alert">{esc(text)}</p><p><a href="/studio/">স্টুডিওতে ফিরুন</a></p></div></main></div>')
