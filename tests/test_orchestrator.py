"""Offline checks for the orchestrator's state machine: no Drive, no Kaggle, no Telegram.

Run: python tests/test_orchestrator.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import orchestrate as o


def fresh():
    return {"n": 1, "current": "ep001", "eps": {"ep001": {
        "started": 0, "bd_date": "2026-11-20",
        "steps": {s: {"state": "pending", "tries": 0, "args": {}} for s in o.ORDER}}}}


pushed, sent = [], []
root, work = "root", "work"


def wire(status=None, kstatus="running"):
    o.drive.folder = lambda ep, root: "fid"
    o.read_status = lambda fid, step: (status or {}).get(step)
    o.kernels.status = lambda step: kstatus
    o.kernels.push = lambda step, ep, args, work: pushed.append(step)
    o.tg.send = lambda msg: sent.append(msg)
    pushed.clear()
    sent.clear()


# 1. a pending write is pushed; an old failure's words are cleared
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(retry_at=1, msg="old failure")
wire()
assert o.advance(root, st, work) is True
assert pushed == ["write"] and S["state"] == "pushed" and "pushed_at" in S
assert "retry_at" not in S and "msg" not in S
print("PASS pending write pushed, stale failure cleared")

# 2. a running kernel is left alone
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time())
wire(status={"write": {"state": "running", "time": time.time()}})
assert o.advance(root, st, work) is False
assert pushed == []
print("PASS running kernel left alone")

# 3. a quota wait parks the step; when the time comes it is pushed again
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time())
wire(status={"write": {"state": "quota", "time": time.time(), "ready_at": time.time() + 3600}})
assert o.advance(root, st, work) is True
assert S["state"] == "quota" and pushed == []
S["ready_at"] = time.time() - 1
assert o.advance(root, st, work) is True
assert S["state"] == "pushed" and pushed == ["write"]
print("PASS quota parks, then pushes after the reset")

# 4. a kernel error becomes a retry, then a push
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time())
wire(status={"write": {"state": "error", "time": time.time(), "msg": "boom"}})
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and S["tries"] == 1 and S["retry_at"] > time.time()
S["retry_at"] = time.time() - 1
assert o.advance(root, st, work) is True
assert S["state"] == "pushed" and pushed == ["write"]
print("PASS error -> retry -> push")

# 5. a cancelled Kaggle job is treated as an error even without a status file
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time())
wire(status={}, kstatus="cancel")
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and "cancel" in S["msg"]
print("PASS cancelled kernel -> retry")

# 6. a kernel that outlives 11 hours is treated as dead before Kaggle's 12-hour kill
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time() - 11.1 * 3600)
wire(status={}, kstatus="running")
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and "without a result" in S["msg"]
print("PASS 11-hour watchdog")

# 6b. time spent in Kaggle's queue (ep014 images, 7 Dec 2026: 2 h waiting for a T4) is not counted by the watchdog
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time() - 11.1 * 3600, requeued=o.MAX_REQUEUE)   # pushed again enough
wire(status={}, kstatus="queued")
o.advance(root, st, work)
assert S["state"] == "pushed" and S["started_at"] > time.time() - 60, S
wire(status={}, kstatus="running")
S["started_at"] = time.time() - 3 * 3600         # then it ran 3 h: still within its 11
o.advance(root, st, work)
assert S["state"] == "pushed", S
S["started_at"] = time.time() - 11.1 * 3600
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and "without a result" in S["msg"]
print("PASS the watchdog counts from the start of the run, not from the push")

# 6c. a job stuck in Kaggle's queue is pushed again (ep014 images, 7 Dec 2026: 4 h queued; pushed again, it ran at
#     once); a short queue is left alone, and a step is pushed again only so many times
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time() - 30 * 60)
wire(status={}, kstatus="queued")
o.advance(root, st, work)
assert pushed == [] and S["state"] == "pushed", S
S["pushed_at"] = time.time() - o.REQUEUE - 60
t0 = time.time()
assert o.advance(root, st, work) is True
assert pushed == ["write"] and S["state"] == "pushed" and S["pushed_at"] >= t0 and S["requeued"] == 1, S
S.update(pushed_at=time.time() - o.REQUEUE - 60, requeued=o.MAX_REQUEUE)
pushed.clear()
o.advance(root, st, work)
assert pushed == [] and S["state"] == "pushed", S
print("PASS a job stuck in Kaggle's queue is pushed again, a few times at most")

# 7. a finished final step marks the episode done
st = fresh()
E = st["eps"]["ep001"]
for s in o.ORDER:
    E["steps"][s]["state"] = "done"
wire()
assert o.advance(root, st, work) is True
assert E["done"] is not None
print("PASS final done -> episode done")

# 8. a vision rejection sends images back for another round
st = fresh()
E = st["eps"]["ep001"]
for s in o.ORDER:
    E["steps"][s]["state"] = "done"
E["steps"]["vision"].update(state="pushed", pushed_at=time.time())
wire(status={"vision": {"state": "done", "time": time.time(), "redo": ["scene_003"], "flagged": []}})
assert o.advance(root, st, work) is True
assert E["steps"]["images"]["state"] == "pending" and E["steps"]["images"]["args"]["round"] == 1
assert E["steps"]["vision"]["state"] == "pending" and E["steps"]["vision"]["args"]["round"] == 1
print("PASS vision redo -> images round 2")

# 9. cadence: as many full-quality episodes as the GPU allows (owner, 30 Nov 2026): one at a time, at most one a day
from datetime import datetime


def at(day, hour):
    o.bd_now = lambda: datetime(2026, 12, day, hour, tzinfo=o.BD)


def eps(*dates):
    st = {"n": len(dates), "current": None, "eps": {}}
    for i, (d, held) in enumerate(dates, 1):
        st["eps"][f"ep{i:03d}"] = {"bd_date": d, "done": None if held else 1.0, "steps": {}}
    st["current"] = f"ep{len(dates):03d}"
    return st


at(2, 15)
assert o.should_start(eps(("2026-11-29", False), ("2026-12-02", False))) is False
print("PASS started today waits")
assert o.should_start(eps(("2026-11-29", False), ("2026-12-01", False))) is True
print("PASS the previous one done and started yesterday: the next starts")
at(2, 13)
assert o.should_start(eps(("2026-11-29", False), ("2026-12-01", False))) is False
print("PASS before 14:00 waits")
at(2, 15)
assert o.should_start(eps(("2026-12-02", True), ("2026-11-29", False))) is False     # a held older episode started today
print("PASS gap counts held episodes")
st = eps(("2026-11-29", False), ("2026-11-30", True))                                 # the current one is still running
assert o.should_start(st) is False
print("PASS one episode at a time")

# 10. Kaggle refusing a push for capacity (both GPU slots busy, the week's GPU hours spent) is a wait, not a failure
for words, wait in (("Kernel push error: Maximum batch GPU session count of 2 reached.", 900),
                    ("Kernel push error: You have exceeded your weekly GPU quota", 3600)):
    st = fresh()
    S = st["eps"]["ep001"]["steps"]["write"]
    wire()
    def full(step, ep, args, work, w=words):
        raise RuntimeError("kaggle push failed: " + w)
    o.kernels.push = full
    t0 = time.time()
    assert o.advance(root, st, work) is True
    assert S["state"] == "quota" and S["tries"] == 0 and wait - 5 <= S["ready_at"] - t0 <= wait + 5, S
print("PASS a full GPU or a spent week waits without using a try")

# 9. the reveal step (multiplane layers) runs after vision and before the engine, on a GPU
assert o.ORDER.index("vision") < o.ORDER.index("reveal") < o.ORDER.index("engine")
assert "reveal" in o.DEPS["engine"] and o.DEPS["reveal"] == ["vision"]
assert "reveal" in o.kernels.GPU and o.kernels.SLUGS["reveal"] == "cozy-reveal"
print("PASS reveal runs between vision and the engine, on a GPU")

# 10. a reveal that keeps failing never blocks the film: the engine renders those scenes as one plane
st = fresh()
E = st["eps"]["ep001"]
for k in ("write", "voice", "images", "vision"):
    E["steps"][k]["state"] = "done"
E["steps"]["reveal"]["state"] = "held"
wire()
o.advance(root, st, work)
assert "engine" in pushed, pushed
print("PASS a held reveal does not block the engine")

# 11. an episode begun before the reveal step existed gets one, waiting its turn
st = fresh()
del st["eps"]["ep001"]["steps"]["reveal"]
wire()
o.advance(root, st, work)
assert st["eps"]["ep001"]["steps"]["reveal"]["state"] in ("pending", "pushed")
print("PASS an older episode gets the reveal step")

# 12. an overloaded Gemini parks the step for an hour without using a try; only a day of it counts as a failure
st = fresh()
S = st["eps"]["ep001"]["steps"]["write"]
S.update(state="pushed", pushed_at=time.time())
wire(status={"write": {"state": "busy", "time": time.time(), "ready_at": time.time() + 3600, "msg": "503"}})
assert o.advance(root, st, work) is True
assert S["state"] == "quota" and S["tries"] == 0 and S["busy"] == 1 and S["ready_at"] > time.time() + 3000, S
assert sent and "ভিড়" in sent[-1] and "ব্যর্থ" not in sent[-1], sent
S["ready_at"] = time.time() - 1
assert o.advance(root, st, work) is True
assert S["state"] == "pushed" and pushed == ["write"]
S.update(busy=o.MAX_BUSY, pushed_at=time.time())
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and S["tries"] == 1, S
print("PASS an overloaded Gemini waits without using a try, up to MAX_BUSY times")

# 13. once an episode's film and every one of its Shorts are on YouTube, its Drive folder is deleted (owner, 8 Dec
#     2026: video and Shorts uploaded -> delete everything from Drive); nothing else is touched
def ep_(done, shorts, vid="v"):
    return {"done": done, "steps": {"final": {"state": "done" if vid else "pending",
                                              "out": {"id": vid, "shorts": shorts} if vid else {}}}}


st = {"current": "ep013", "eps": {"ep008": ep_(1.0, 2), "ep009": ep_(1.0, 2), "ep010": ep_(-1, 0, vid=None),
                                  "ep011": dict(ep_(1.0, 0), cleaned=5.0), "ep012": ep_(1.0, 0),
                                  "ep013": ep_(None, 0, vid=None)},
      "shorts": [{"ep": "ep008", "slot": 1, "state": "done"}, {"ep": "ep008", "slot": 2, "state": "done"},
                 {"ep": "ep009", "slot": 1, "state": "done"}, {"ep": "ep009", "slot": 2, "state": "pending"}]}
gone = []
wire()
o.drive.find = lambda name, parent: "fid-" + name
o.drive.delete = lambda fid: gone.append(fid)
assert o.cleanup(root, st) is True
assert sorted(gone) == ["fid-ep008", "fid-ep012"], gone
assert st["eps"]["ep008"].get("cleaned") and st["eps"]["ep012"].get("cleaned")
assert not st["eps"]["ep009"].get("cleaned") and not st["eps"]["ep010"].get("cleaned")
assert len(sent) == 2
gone.clear()
assert o.cleanup(root, st) is False and gone == []
print("PASS an episode whose film and Shorts are all uploaded has its Drive folder deleted, once")

# a delete Drive refuses is tried again on a later tick; a folder already gone is only marked
st["shorts"][3]["state"] = "done"


def refuse(fid):
    raise RuntimeError("Drive DELETE 500")


o.drive.delete = refuse
assert o.cleanup(root, st) is False and not st["eps"]["ep009"].get("cleaned")
o.drive.delete = lambda fid: gone.append(fid)
o.drive.find = lambda name, parent: None
assert o.cleanup(root, st) is True and st["eps"]["ep009"].get("cleaned") and gone == []
print("PASS a refused delete is tried again later; a folder already gone is only marked")

# 14. a copy of a job that Kaggle still had queued finishes after the step was counted as failed (ep015, 8 Dec 2026:
#     the first copy of the images job stopped on a Drive error, the second painted every scene and said done, but
#     the step had gone to retry and then to a weekly-quota wait, and the finished pictures were never looked at)
st = fresh()
E = st["eps"]["ep001"]
for s in ("write", "voice"):
    E["steps"][s]["state"] = "done"
S = E["steps"]["images"]
T = time.time() - 6 * 3600
S.update(state="pushed", pushed_at=T)
wire(status={"images": {"state": "error", "msg": "Drive upload 410", "time": T + 3600}})
assert o.advance(root, st, work) is True
assert S["state"] == "retry" and S["tries"] == 1
S["retry_at"] = 0


def weekly(step, ep, args, work):
    raise RuntimeError("Kernel push error: Maximum weekly GPU quota of 30.00 hours reached.")


o.kernels.push = weekly
assert o.advance(root, st, work) is True
assert S["state"] == "quota" and S["pushed_at"] == T
wire(status={"images": {"state": "done", "round": 0, "time": T + 5 * 3600}})
assert o.advance(root, st, work) is True
assert S["state"] == "done" and S["out"] == {"round": 0}, S
assert pushed == ["vision"], pushed
assert "failed_run" not in S                # a repaint round later on starts with no failure behind it
print("PASS a late 'done' from a copy still on Kaggle is taken, even after the step was counted as failed")

# ... but never an old round's 'done' for a step that has not failed since its last push (a repaint round waiting
#     for quota must still be painted)
st = fresh()
E = st["eps"]["ep001"]
for s in ("write", "voice"):
    E["steps"][s]["state"] = "done"
S = E["steps"]["images"]
S.update(state="quota", pushed_at=T, ready_at=time.time() + 3600, args={"round": 1, "scenes": ["scene_004"]})
wire(status={"images": {"state": "done", "round": 0, "time": T + 3600}})
assert o.advance(root, st, work) is False
assert S["state"] == "quota" and pushed == []
print("PASS an earlier round's 'done' is not taken for a step waiting to be pushed")

print("\nALL ORCHESTRATOR TESTS PASSED")
