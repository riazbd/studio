"""The producer, on the VPS. It only runs code: it starts Kaggle jobs and reads their results' status from Drive.
No video, clip, picture, sound or state is kept on the server's disk (the owner's rule); the production's state
lives in Drive (Studio/state.json). As many full-quality episodes as the free GPU hours allow (the owner's choice):
one at a time, at most one started a day, after the Gemini allowance resets (14:00 Bangladesh time). A step that
finds an allowance spent (Gemini's day, both Kaggle GPU slots busy, the week's GPU hours) waits for it; waiting never
counts as a failure. The owner hears everything on Telegram.
Usage: python -m pipeline.orchestrate            (runs forever)
       python -m pipeline.orchestrate --once     (one pass)"""
import json
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta, timezone

from . import drive, kernels, tg

BD = timezone(timedelta(hours=6))
START_HOUR = 14                 # Bangladesh time; the free allowance resets at 14:00
GAP_DAYS = 1                    # at most one start a day; otherwise as many as the GPU allows (owner, 30 Nov 2026)
BUSY = (("session count", 900), ("gpu quota", 3600), ("quota exceeded", 3600))   # Kaggle refusing for capacity: wait (s)
POLL = 180
MAX_TRIES = 3
REQUEUE = 90 * 60              # a job queued on Kaggle this long is pushed again (a stuck queue, ep014 7 Dec 2026)
MAX_REQUEUE = 4
MAX_BUSY = 8                   # hour-long waits on overloaded model servers before it counts as a failed try
SHORT_HOURS = (10, 14, 18, 22)  # the four Shorts go out at these Bangladesh times, one at a time
ORDER = ["write", "voice", "images", "vision", "reveal", "engine", "final"]
DEPS = {"write": [], "voice": ["write"], "images": ["write"], "vision": ["images"], "reveal": ["vision"],
        "engine": ["reveal", "voice"], "final": ["engine"]}
NAMES = {"write": "গল্প লেখা", "voice": "কণ্ঠ", "images": "ছবি আঁকা", "vision": "ছবি বাছাই", "reveal": "স্তরে ভাগ (multiplane)",
         "engine": "অ্যানিমেশন", "final": "শব্দ, Remotion আর আপলোড"}
SOFT = {"reveal"}               # a step whose failure never blocks the film: the engine renders those scenes as one plane


def _ready(E, step):
    return all(E["steps"][d]["state"] == "done" or (d in SOFT and E["steps"][d]["state"] == "held") for d in DEPS[step])


def bd_now():
    return datetime.now(BD)


def load_state(root):
    return drive.get_json(root, "state.json", {"n": 0, "current": None, "eps": {}})


def save_state(root, st):
    drive.put_json(root, "state.json", st)


def new_episode(st):
    st["n"] += 1
    ep = f"ep{st['n']:03d}"
    st["eps"][ep] = {"started": time.time(), "bd_date": bd_now().date().isoformat(),
                     "steps": {s: {"state": "pending", "tries": 0, "args": {}} for s in ORDER}}
    st["current"] = ep
    tg.send(f"🎬 নতুন পর্ব শুরু: {ep}. গল্প লেখা চলছে।")
    return ep


def should_start(st):
    if st.get("current") and st["eps"][st["current"]].get("done") is None:
        return False
    dates = [e["bd_date"] for e in st["eps"].values() if e.get("bd_date")]
    if dates and (bd_now().date() - datetime.fromisoformat(max(dates)).date()).days < GAP_DAYS:
        return False
    return bd_now().hour >= START_HOUR or not st["eps"]          # the very first one starts at once


def read_status(fid, step):
    return drive.get_json(fid, f"status_{step}.json")


def schedule_shorts(st, ep, n, after=None):
    """Queue n Shorts as one daily set: the first day whose four times are all still ahead and free.
    A day never carries more than four Shorts, even when the previous episode's set slipped to it."""
    q = st.setdefault("shorts", [])
    after = after or time.time()
    used = set()
    for e in q:
        if e.get("state") != "failed":
            t = datetime.fromtimestamp(e["at"], BD)
            used.add((t.date(), t.hour))
    day = datetime.fromtimestamp(after, BD).date()
    hours = SHORT_HOURS[:n]
    while True:
        slots = [datetime(day.year, day.month, day.day, h, tzinfo=BD) for h in hours]
        if all(s.timestamp() > after and (day, s.hour) not in used for s in slots):
            break
        day += timedelta(days=1)
    made = []
    for i, s in enumerate(slots):
        made.append({"ep": ep, "slot": i + 1, "at": s.timestamp(), "state": "pending", "tries": 0})
        used.add((day, s.hour))
    q.extend(made)
    st["shorts"] = q[-200:]                 # old entries are history; state.json must stay small
    return made


def shorts_tick(root, st, work):
    """Upload one Short at a time: start its kernel when its time comes, hear the result, retry a failure."""
    q = st.get("shorts") or []
    now = time.time()
    running = next((e for e in q if e["state"] == "pushed"), None)
    if running:
        fid = drive.folder(running["ep"], root)
        s = drive.get_json(fid, "status_shorts.json")
        try:
            same_slot = int(s.get("slot", 0)) == running["slot"] if s else False
        except (TypeError, ValueError):
            same_slot = False
        fresh = bool(s) and s.get("time", 0) >= running["pushed_at"] - 60 and s.get("state") != "running" and same_slot
        if fresh:
            if s["state"] == "done":
                running.update(state="done", url=s.get("url"))
                tg.send(f"📱 {running['ep']}: Short {running['slot']}/4 আপলোড হলো (public): {s.get('url')}")
            else:
                short_failed(running, str(s.get("msg"))[:300])
            return True
        k = kernels.status("shorts")
        if k in ("error", "cancel") or (k == "complete" and now - running["pushed_at"] > 900) \
                or now - running["pushed_at"] > 3600:
            short_failed(running, f"Kaggle job ended ({k}) without a result")
            return True
        return False
    due = sorted((e for e in q if e["state"] == "pending" and e.get("at", 0) <= now), key=lambda e: e["at"])
    if not due:
        return False
    e = due[0]
    try:
        kernels.push("shorts", e["ep"], {"slot": e["slot"]}, work)
        e.update(state="pushed", pushed_at=now)
        print(e["ep"], "short", e["slot"], "pushed", flush=True)
    except Exception as ex:
        short_failed(e, f"push failed: {str(ex)[:250]}")
    return True


def cleanup(root, st):
    """Once an episode's film and every one of its Shorts are on YouTube, its Drive folder (pictures, voice, clips,
    the film itself) is deleted for good (owner, 8 Dec 2026). The series log, assets and state stay. A delete Drive
    refuses is tried again on a later tick."""
    changed = False
    for ep, E in (st.get("eps") or {}).items():
        out = E.get("steps", {}).get("final", {}).get("out") or {}
        if E.get("cleaned") or not E.get("done") or E["done"] < 0 or not out.get("id"):
            continue
        mine = [s for s in st.get("shorts") or [] if s.get("ep") == ep]
        if len(mine) < int(out.get("shorts") or 0) or any(s.get("state") != "done" for s in mine):
            continue
        try:
            fid = drive.find(ep, root)
            if fid:
                drive.delete(fid)
                tg.send(f"🧹 {ep}: ভিডিও আর সব Shorts YouTube-এ উঠেছে, তাই Drive থেকে এই পর্বের সব ফাইল মুছে ফেলা হলো।")
        except Exception as e:
            print(ep, "cleanup failed:", str(e)[:200], flush=True)
            continue
        E["cleaned"] = time.time()
        changed = True
    return changed


def short_failed(e, msg):
    e["tries"] = e.get("tries", 0) + 1
    e["msg"] = msg
    e["state"] = "failed" if e["tries"] >= 3 else "pending"
    e["at"] = time.time() + 1800
    if e["state"] == "failed":
        tg.send(f"❌ {e['ep']}: Short {e['slot']}/4 তিনবার ব্যর্থ, বাদ দেওয়া হলো।\n{msg[:300]}")
    else:
        tg.send(f"⚠️ {e['ep']}: Short {e['slot']}/4 ব্যর্থ ({msg[:200]}). ৩০ মিনিট পরে আবার চেষ্টা হবে।")


def advance(root, st, work):
    ep = st["current"]
    E = st["eps"][ep]
    fid = drive.folder(ep, root)
    changed = False
    for step in ORDER:
        if step not in E["steps"]:          # an episode begun before this step existed
            E["steps"][step] = {"state": "pending", "tries": 0, "args": {}}; changed = True
        S = E["steps"][step]
        now = time.time()
        if S["state"] in ("retry", "quota", "held") and S.get("failed_run") == S.get("pushed_at"):
            s = read_status(fid, step)       # another copy of the failed job, still on Kaggle, may finish it (ep015)
            if s and s.get("state") == "done" and s.get("time", 0) >= S["pushed_at"] - 60:
                S["state"] = "pushed"; changed = True
        if S["state"] == "quota" and now >= S.get("ready_at", 0):
            S["state"] = "pending"; changed = True
        if S["state"] == "retry" and now >= S.get("retry_at", 0):
            S["state"] = "pending"; changed = True
        if S["state"] == "pending" and _ready(E, step):
            try:
                kernels.push(step, ep, S.get("args", {}), work)
                S.update(state="pushed", pushed_at=now)
                S.pop("retry_at", None); S.pop("msg", None); S.pop("started_at", None)     # an old failure's words must not linger
                S.pop("failed_run", None)
                changed = True
                print(ep, step, "pushed", S.get("args"), flush=True)
            except Exception as e:
                wait = next((w for words, w in BUSY if words in str(e).lower()), None)
                if wait:                            # Kaggle is full or the week is spent: a wait, never a failure
                    S.update(state="quota", ready_at=now + wait, msg=str(e)[:300]); changed = True
                    continue
                S["tries"] += 1
                S.update(state="retry", retry_at=now + 900, msg=str(e)[:300]); changed = True
                if S["tries"] >= MAX_TRIES:
                    S["state"] = "held"
                    tg.send(f"❌ {ep}: {NAMES[step]} শুরু করা যাচ্ছে না: {str(e)[:300]}")
            continue
        if S["state"] != "pushed":
            continue
        s = read_status(fid, step)
        fresh = s and s.get("time", 0) >= S["pushed_at"] - 60 and s.get("state") != "running"
        if not fresh:
            k = kernels.status(step)
            if k == "queued":               # waiting for a Kaggle machine: the 11-hour watchdog starts when it runs
                S["started_at"] = now; changed = True
                if now - S["pushed_at"] > REQUEUE and S.get("requeued", 0) < MAX_REQUEUE:
                    try:                    # a queued job can stick on Kaggle's side; pushed again, it starts afresh
                        kernels.push(step, ep, S.get("args", {}), work)
                        S.update(pushed_at=now, requeued=S.get("requeued", 0) + 1)
                        S.pop("started_at", None)
                        print(ep, step, "stuck in Kaggle's queue; pushed again", flush=True)
                    except Exception as e:
                        print(ep, step, "push again failed:", str(e)[:200], flush=True)
                continue
            ran = now - max(S["pushed_at"], S.get("started_at", 0))
            if k in ("error", "cancel") or (k == "complete" and now - S["pushed_at"] > 600) or ran > 11 * 3600:
                s = {"state": "error", "msg": f"Kaggle job ended ({k}) without a result"}
            else:
                continue
        changed = True
        if s["state"] == "done":
            S["state"] = "done"; S["out"] = {k: v for k, v in s.items() if k not in ("state", "time", "tb")}
            S.pop("failed_run", None)
            note(ep, step, S["out"], E)
            if step == "final" and int(S["out"].get("shorts") or 0):
                made = schedule_shorts(st, ep, int(S["out"]["shorts"]))
                when = ", ".join(datetime.fromtimestamp(e["at"], BD).strftime("%d %b %H:%M") for e in made)
                tg.send(f"📱 {ep}: {len(made)}টা Short তৈরি। এক এক করে public আপলোড হবে: {when} (বাংলাদেশ সময়)।")
            if step == "vision" and S["out"].get("redo"):
                rnd = int(E["steps"]["images"].get("args", {}).get("round", 0)) + 1
                E["steps"]["images"].update(state="pending", args={"round": rnd, "scenes": S["out"]["redo"]})
                E["steps"]["vision"].update(state="pending", args={"round": rnd})
        elif s["state"] == "busy" and S.get("busy", 0) < MAX_BUSY:
            # the models' servers were overloaded: a wait, never a failure (until it has lasted most of a day)
            S["busy"] = S.get("busy", 0) + 1
            S.update(state="quota", ready_at=s.get("ready_at", time.time() + 3600))
            when = datetime.fromtimestamp(S["ready_at"], BD).strftime("%H:%M")
            tg.send(f"⏳ {ep}: Gemini-র সার্ভারে এখন ভিড়, উত্তর দিচ্ছে না। {NAMES[step]} থামিয়ে রাখা হলো, "
                    f"{when}-এ (বাংলাদেশ সময়) নিজে থেকেই আবার চেষ্টা হবে। কাজ যতটুকু হয়েছে জমা আছে।")
        elif s["state"] == "quota":
            S.update(state="quota", ready_at=s.get("ready_at", time.time() + 3600))
            when = datetime.fromtimestamp(S["ready_at"], BD).strftime("%d %b %H:%M")
            tg.send(f"⏳ {ep}: Gemini-র আজকের কোটা শেষ। {NAMES[step]} থেমে আছে, নতুন কোটা আসবে {when} (বাংলাদেশ সময়)। তখন নিজে থেকেই আবার চলবে।")
        else:
            S["tries"] += 1
            S["failed_run"] = S["pushed_at"]        # a later 'done' from this push still counts
            if S["tries"] >= MAX_TRIES:
                S["state"] = "held"
                tg.send(f"❌ {ep}: {NAMES[step]} {S['tries']} বার ব্যর্থ। থামিয়ে রাখা হলো।\n{str(s.get('msg'))[:600]}")
            else:
                S.update(state="retry", retry_at=time.time() + 600, msg=str(s.get("msg"))[:500])
                tg.send(f"⚠️ {ep}: {NAMES[step]} ব্যর্থ ({str(s.get('msg'))[:200]}). ১০ মিনিট পরে আবার চেষ্টা হবে।")
    if E["steps"]["final"]["state"] == "done" and E.get("done") is None:
        E["done"] = time.time(); changed = True
    if any(S["state"] == "held" for S in E["steps"].values()) and E.get("done") is None:
        # a held episode does not block the next day's episode
        if bd_now().date().isoformat() != E["bd_date"] and bd_now().hour >= START_HOUR:
            E["done"] = -1; changed = True
            tg.send(f"⏭️ {ep} আটকে আছে; আজকের নতুন পর্ব শুরু হচ্ছে।")
    return changed


def note(ep, step, out, E):
    if step == "write":
        E["title"] = out.get("title")
        tg.send(f"✍️ {ep}: গল্প তৈরি — “{out.get('title')}”\n{out.get('logline', '')}\n{out.get('words')} শব্দ, {out.get('scenes')} দৃশ্য।")
    elif step == "voice":
        tg.send(f"🎙️ {ep}: কণ্ঠ তৈরি ({out.get('minutes')} মিনিট)।")
    elif step == "images":
        tg.send(f"🎨 {ep}: ছবি আঁকা শেষ (রাউন্ড {out.get('round', 0) + 1})।")
    elif step == "vision":
        r = out.get("redo") or []
        tg.send(f"🔍 {ep}: ছবি বাছাই শেষ।" + (f" {len(r)}টা দৃশ্যের সব ছবি বাতিল; নতুন করে আঁকা হচ্ছে।" if r else "")
                + (f" {len(out.get('flagged') or [])}টা দৃশ্যে নিখুঁত ছবি পাওয়া যায়নি, সবচেয়ে ভালোটা নেওয়া হলো।" if out.get("flagged") else ""))
    elif step == "engine":
        tg.send(f"🌧️ {ep}: সব দৃশ্যের অ্যানিমেশন শেষ।")
    elif step == "final":
        f = out.get("fake_flagged") or []
        tg.send(f"✅ {ep} তৈরি: “{E.get('title')}” ({out.get('minutes')} মিনিট, {out.get('assembled_with')})\n"
                f"YouTube (public): {out.get('url')}\nDrive: {out.get('drive')}"
                + (f"\nনকল-ধরা পরীক্ষায় সন্দেহ: {', '.join(f)}" if f else ""))


def status_page(st):
    """A small public status page (titles and progress only, no links)."""
    try:
        rows = []
        for ep, E in sorted(st["eps"].items(), reverse=True)[:14]:
            steps = " · ".join(f"{s}:{E['steps'][s]['state']}" for s in ORDER)
            rows.append(f"<tr><td>{ep}</td><td>{E.get('title') or ''}</td><td>{steps}</td></tr>")
        q = st.get("shorts") or []
        done = sum(1 for e in q if e.get("state") == "done")
        nxt = min((e["at"] for e in q if e.get("state") == "pending"), default=None)
        shorts_line = f"<p>Shorts: {done} uploaded" + (f"; next {datetime.fromtimestamp(nxt, BD):%d %b %H:%M}" if nxt else "") + "</p>"
        html = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Studio status</title>"
                "<style>body{font:15px system-ui;margin:24px;background:#faf8f4;color:#222}td{padding:6px 10px;border-bottom:1px solid #ddd}</style>"
                f"<h1>Studio</h1><p>Updated {bd_now():%d %b %H:%M} (Bangladesh)</p><table>{''.join(rows)}</table>{shorts_line}")
        open("/var/www/story-factory/status.html", "w", encoding="utf-8").write(html)
    except Exception:
        pass


def once(work):
    root = drive.root()
    st = load_state(root)
    changed = False
    if should_start(st):
        new_episode(st); changed = True
    if st.get("current") and st["eps"][st["current"]].get("done") is None:
        changed |= advance(root, st, work)
    changed |= shorts_tick(root, st, work)
    changed |= cleanup(root, st)
    if changed:
        save_state(root, st)
    status_page(st)


def main():
    work = tempfile.mkdtemp(prefix="studio_k_")          # kernel code only, removed after each push
    tg.send("🟢 স্টুডিও চালু হলো (সার্ভার)।") if "--once" not in sys.argv else None
    while True:
        try:
            once(work)
        except Exception:
            traceback.print_exc()
        if "--once" in sys.argv:
            return
        time.sleep(POLL)


if __name__ == "__main__":
    main()
