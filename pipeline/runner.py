"""What a Kaggle kernel runs: one step of one episode. Inputs come from the episode's Drive folder, results go back
there as they are made (so any step can stop and pick up again), and the step leaves status_<step>.json for the
orchestrator: done / quota (with the time the allowance returns) / error."""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

from . import drive, gem, tg

WORK = "/tmp/studio"

# A step that cannot finish inside its budget leaves cleanly: the orchestrator starts it again later. The GPU steps get
# most of Kaggle's 12 hours; the CPU steps are short unless Gemini is stuck, and then waiting longer only wastes a day.
# Vision gets 4 h: when Gemini is spent, NVIDIA's vision model thinks 1-4 minutes over each scene.
BUDGET = {"write": 45 * 60, "voice": 3 * 3600, "images": 8 * 3600, "vision": 4 * 3600, "reveal": 11 * 3600,
          "engine": 10 * 3600, "final": 4 * 3600, "shorts": 45 * 60}


class Ep:
    def __init__(self, ep):
        self.name = ep
        self.root = drive.root()
        self.fid = drive.folder(ep, self.root)
        self.series = drive.folder("series", self.root)
        self.dir = os.path.join(WORK, ep)
        os.makedirs(self.dir, exist_ok=True)

    def pull(self, *prefixes):
        return drive.pull(self.fid, self.dir, list(prefixes) or None)

    def push(self, *rels):
        drive.push(self.fid, self.dir, list(rels))

    def path(self, rel):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    def save_json(self, rel, obj):
        json.dump(obj, open(self.path(rel), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        self.push(rel)

    def load_json(self, rel, default=None):
        p = os.path.join(self.dir, rel)
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default

    def status(self, step, state, **kw):
        # the status' own clock must always win: a step's result may carry a "time" of its own
        drive.put_json(self.fid, f"status_{step}.json", {"state": state, **kw, "time": time.time()})


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ write
_watch = {}


def _stats(hist):
    """How the audience watched the past episodes (YouTube Analytics), once per run; {} when there is nothing yet."""
    if "v" not in _watch:
        from . import youtube
        ids = [h["video"] for h in hist if h.get("video")]
        try:
            _watch["v"] = youtube.stats(ids) if ids else {}
        except Exception as e:
            log("audience numbers unavailable:", str(e)[:150]); _watch["v"] = {}
    return _watch["v"]


def _seen(h, watched):
    w = watched.get(h.get("video") or "")
    if not w or w["views"] < 20:          # too few views say nothing yet
        return ""
    return f" [{w['views']} views, watched {w['avg_pct']:.0f}% on average, {w['subs']} subscribers gained]"


def step_write(ep, args):
    from . import story
    ep.pull("concept.json", "draft.txt", "notes.txt", "story.txt", "plan.json", "meta.json")
    hist = drive.get_json(ep.series, "log.json", [])
    c = ep.load_json("concept.json")
    if not c:
        watched = _stats(hist)
        c = story.concept([f"{h['topic'] + ' | ' if h.get('topic') else ''}{h['title']}: {h['logline']}{_seen(h, watched)}"
                           for h in hist][-60:])
        ep.save_json("concept.json", c)
    log("concept:", c.get("title"), "|", c.get("logline"))
    if not os.path.exists(ep.path("story.txt")):
        draft, notes, final = story.write(c)
        for rel, txt in (("draft.txt", draft), ("notes.txt", notes), ("story.txt", final)):
            open(ep.path(rel), "w", encoding="utf-8").write(txt)
        ep.push("draft.txt", "notes.txt", "story.txt")
    final = open(ep.path("story.txt"), encoding="utf-8").read()
    plan = ep.load_json("plan.json")
    if not plan:
        plan = story.plan(c, final)
        ep.save_json("plan.json", plan)
    meta = ep.load_json("meta.json")
    if not meta:
        meta = story.package(plan["title"], final, len(plan["scenes"]), sources=c.get("sources", []))
        ep.save_json("meta.json", meta)
    if "chapters" not in meta:
        meta["chapters"] = story.chapters(plan)
        ep.save_json("meta.json", meta)
    if not any(h.get("ep") == ep.name for h in hist):
        hist.append({"ep": ep.name, "title": plan["title"], "logline": c.get("logline", ""),
                     "topic": (c.get("topic") or {}).get("name", "")})
        drive.put_json(ep.series, "log.json", hist)
    words = len(final.split())
    return {"title": plan["title"], "logline": c.get("logline", ""), "words": words, "scenes": len(plan["scenes"])}


# ------------------------------------------------------------------ voice
def step_voice(ep, args):
    from . import voice
    ep.pull("plan.json", "voice.json", "voice__")
    plan = ep.load_json("plan.json")
    vj = voice.narrate(plan, ep.dir, save=lambda rels: ep.push(*rels), log=log)
    return {"minutes": round(sum(v["seconds"] for v in vj.values()) / 60, 1)}


# ------------------------------------------------------------------ vision (judge + read)
def step_vision(ep, args):
    from . import vision
    ep.pull("plan.json", "judged.json", "cands__", "refs__")
    plan = ep.load_json("plan.json")
    judged = ep.load_json("judged.json", {})
    rnd = int(args.get("round", 0))
    refs = {os.path.basename(p)[:-4]: p for p in glob.glob(os.path.join(ep.dir, "refs", "*.png"))}
    redo, todo = [], []
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if judged.get(name, {}).get("final"):
            continue
        cands = sorted(glob.glob(os.path.join(ep.dir, "cands", f"{name}_s*.png")))
        if not cands:
            redo.append(name); continue
        tried = judged.get(name, {}).get("tried", [])
        pool = [c for c in cands if os.path.basename(c) not in tried] or cands
        todo.append((name, s, pool, tried))
    for i in range(0, len(todo), vision.BATCH):
        part = todo[i:i + vision.BATCH]
        got, stop = vision.judge_batch([(n, s, pool) for n, s, pool, _ in part], plan.get("cast", []), refs)
        for name, s, pool, tried in part:
            r = got.get(name)
            if r is None:
                continue
            ch = r.get("chosen", -1)
            rec = {"tried": tried + [os.path.basename(c) for c in pool], "verdict": r.get("candidates"), "round": rnd}
            if ch < 0 and rnd < 2 and not r.get("unread"):      # an unreadable verdict is not a reason to repaint
                redo.append(name)
                rec["final"] = False
            else:
                pick = ch if ch >= 0 else r.get("least_bad", 0)
                shutil.copy(pool[pick], ep.path(f"images/{name}.png"))
                json.dump(r.get("desc") or {}, open(ep.path(f"desc/{name}.json"), "w"), indent=1)
                ep.push(f"images/{name}.png", f"desc/{name}.json")
                rec.update(final=True, file=os.path.basename(pool[pick]), clean=ch >= 0)
            judged[name] = rec
            log(name, "chosen" if rec.get("final") else "all rejected", rec.get("file", ""))
        ep.save_json("judged.json", judged)
        if stop:
            raise stop
    # a rejected scene is repainted from new words: the same words bring back the same name tag (ep013, 3 rounds)
    rewritten = False
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if name in redo and judged.get(name, {}).get("verdict"):
            faults = sorted({f for c in judged[name]["verdict"] or [] for f in (c.get("faults") or [])})
            s["image"] = vision.rewrite(s["image"], faults)
            log(name, "new description:", s["image"][:160])
            rewritten = True
    if rewritten:
        ep.save_json("plan.json", plan)
    flagged = [n for n, v in judged.items() if v.get("final") and not v.get("clean")]
    return {"redo": redo, "flagged": flagged}


# ------------------------------------------------------------------ final (check, sound, Remotion, upload)
def step_final(ep, args):
    from . import final
    return final.run(ep, args, log)


# ------------------------------------------------------------------ shorts (one vertical clip per run, unlisted)
def step_shorts(ep, args):
    from . import shorts
    return shorts.upload(ep, args, log)


STEPS = {"write": step_write, "voice": step_voice, "vision": step_vision, "final": step_final, "shorts": step_shorts}


BUSY_WAIT = 3600       # an overloaded model server is asked again an hour later
BUSY_MIN = 3           # 5xx answers / network timeouts in one run that make a stop the servers' fault, not ours


def crowded(e):
    """Did the step stop because the models' servers were overloaded (ep014, 7 Dec 2026: Gemini answered 503 or timed
    out for 45 minutes)? A spent budget, or every model refusing with 5xx/network errors, after several such answers.
    Any other error (a bug, a refusal) is a real failure."""
    if gem.overloaded() < BUSY_MIN:
        return False
    if isinstance(e, gem.StepTimeout):
        return True
    words = str(e).lower()
    return isinstance(e, RuntimeError) and any(w in words for w in ("unavailable", "unreachable", "network error"))


def run(step, ep_name, args=None, fn=None):
    args = args or {}
    ep = Ep(ep_name)
    gem.set_deadline(BUDGET.get(step, 3600))
    ep.status(step, "running")
    try:
        out = (fn or STEPS[step])(ep, args) or {}
        ep.status(step, "done", **out)
        log("DONE", step, json.dumps(out)[:500])
    except gem.QuotaWait as q:
        ep.status(step, "quota", ready_at=q.ready_at, msg=str(q))
        log("QUOTA", q)
    except gem.StepTimeout as t:
        if crowded(t):
            ep.status(step, "busy", ready_at=time.time() + BUSY_WAIT, msg=str(t)[:500])
            log("BUSY (the models' servers are overloaded)", t)
        else:
            ep.status(step, "error", msg=str(t))
            log("TIMEOUT", t)
    except Exception as e:
        tb = traceback.format_exc()
        print(tb, flush=True)
        if crowded(e):
            ep.status(step, "busy", ready_at=time.time() + BUSY_WAIT, msg=f"{type(e).__name__}: {e}"[:500])
        else:
            ep.status(step, "error", msg=f"{type(e).__name__}: {e}"[:1500], tb=tb[-3000:])
    finally:
        for f in glob.glob("/kaggle/working/*"):              # nothing stays on Kaggle either
            if not f.endswith((".log",)):
                try:
                    os.remove(f) if os.path.isfile(f) else shutil.rmtree(f)
                except Exception:
                    pass
