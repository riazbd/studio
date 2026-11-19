"""The producer, on the VPS. It only runs code: it starts Kaggle jobs and reads their results' status from Drive.
No video, clip, picture, sound or state is kept on the server's disk (the owner's rule); the production's state
lives in Drive (Studio/state.json). One new episode a day, started after the Gemini allowance resets (14:00
Bangladesh time); a step that finds the allowance spent waits for the next one. The owner hears everything on Telegram.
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
POLL = 180
MAX_TRIES = 3
ORDER = ["write", "voice", "images", "vision", "engine", "final"]
DEPS = {"write": [], "voice": ["write"], "images": ["write"], "vision": ["images"], "engine": ["vision", "voice"], "final": ["engine"]}
NAMES = {"write": "গল্প লেখা", "voice": "কণ্ঠ", "images": "ছবি আঁকা", "vision": "ছবি বাছাই", "engine": "অ্যানিমেশন", "final": "শব্দ, Remotion আর আপলোড"}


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
    today = bd_now().date().isoformat()
    if any(e.get("bd_date") == today for e in st["eps"].values()):
        return False
    return bd_now().hour >= START_HOUR or not st["eps"]          # the very first one starts at once


def read_status(fid, step):
    return drive.get_json(fid, f"status_{step}.json")


def advance(root, st, work):
    ep = st["current"]
    E = st["eps"][ep]
    fid = drive.folder(ep, root)
    changed = False
    for step in ORDER:
        S = E["steps"][step]
        now = time.time()
        if S["state"] == "quota" and now >= S.get("ready_at", 0):
            S["state"] = "pending"; changed = True
        if S["state"] == "retry" and now >= S.get("retry_at", 0):
            S["state"] = "pending"; changed = True
        if S["state"] == "pending" and all(E["steps"][d]["state"] == "done" for d in DEPS[step]):
            try:
                kernels.push(step, ep, S.get("args", {}), work)
                S.update(state="pushed", pushed_at=now)
                S.pop("retry_at", None); S.pop("msg", None)     # an old failure's words must not linger
                changed = True
                print(ep, step, "pushed", S.get("args"), flush=True)
            except Exception as e:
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
            if k in ("error", "cancel") or (k == "complete" and now - S["pushed_at"] > 600) or now - S["pushed_at"] > 11 * 3600:
                s = {"state": "error", "msg": f"Kaggle job ended ({k}) without a result"}
            else:
                continue
        changed = True
        if s["state"] == "done":
            S["state"] = "done"; S["out"] = {k: v for k, v in s.items() if k not in ("state", "time", "tb")}
            note(ep, step, S["out"], E)
            if step == "vision" and S["out"].get("redo"):
                rnd = int(E["steps"]["images"].get("args", {}).get("round", 0)) + 1
                E["steps"]["images"].update(state="pending", args={"round": rnd, "scenes": S["out"]["redo"]})
                E["steps"]["vision"].update(state="pending", args={"round": rnd})
        elif s["state"] == "quota":
            S.update(state="quota", ready_at=s.get("ready_at", time.time() + 3600))
            when = datetime.fromtimestamp(S["ready_at"], BD).strftime("%d %b %H:%M")
            tg.send(f"⏳ {ep}: Gemini-র আজকের কোটা শেষ। {NAMES[step]} থেমে আছে, নতুন কোটা আসবে {when} (বাংলাদেশ সময়)। তখন নিজে থেকেই আবার চলবে।")
        else:
            S["tries"] += 1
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
                f"YouTube (unlisted): {out.get('url')}\nDrive: {out.get('drive')}"
                + (f"\nনকল-ধরা পরীক্ষায় সন্দেহ: {', '.join(f)}" if f else ""))


def status_page(st):
    """A small public status page (no links: the films are unlisted)."""
    try:
        rows = []
        for ep, E in sorted(st["eps"].items(), reverse=True)[:14]:
            steps = " · ".join(f"{s}:{E['steps'][s]['state']}" for s in ORDER)
            rows.append(f"<tr><td>{ep}</td><td>{E.get('title') or ''}</td><td>{steps}</td></tr>")
        html = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Studio status</title>"
                "<style>body{font:15px system-ui;margin:24px;background:#faf8f4;color:#222}td{padding:6px 10px;border-bottom:1px solid #ddd}</style>"
                f"<h1>Studio</h1><p>Updated {bd_now():%d %b %H:%M} (Bangladesh)</p><table>{''.join(rows)}</table>")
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
