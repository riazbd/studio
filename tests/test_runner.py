"""Offline checks for the step runner: statuses, quota waits and the time budget.

Run: python tests/test_runner.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import gem, runner


class FakeEp:
    def __init__(self, name):
        self.name = name
        self.statuses = []

    def status(self, step, state, **kw):
        self.statuses.append((state, kw))


made = []


def fake_ep(name):
    ep = FakeEp(name)
    made.append(ep)
    return ep


RealEp = runner.Ep
runner.Ep = fake_ep

# a step that finishes
runner.run("write", "ep001", fn=lambda ep, args: {"title": "x"})
assert made[-1].statuses[0][0] == "running"
assert made[-1].statuses[-1][0] == "done"
print("PASS done")

# a quota wait carries the time the allowance returns
def quota(ep, args):
    raise gem.QuotaWait(time.time() + 3600, "m")


runner.run("write", "ep001", fn=quota)
assert made[-1].statuses[-1][0] == "quota"
assert made[-1].statuses[-1][1]["ready_at"] > time.time()
print("PASS quota")

# a spent budget is an error, not a silent 12-hour kernel
def slow(ep, args):
    raise gem.StepTimeout("budget")


runner.run("write", "ep001", fn=slow)
assert made[-1].statuses[-1][0] == "error"
assert "budget" in made[-1].statuses[-1][1]["msg"]
print("PASS timeout")

# a budget spent waiting on an overloaded Gemini (503s, timeouts: ep014, 7 Dec 2026) is a wait, not a failure
def crowded(ep, args):
    for _ in range(5):
        gem.note_overload()
    raise gem.StepTimeout("budget")


runner.run("write", "ep001", fn=crowded)
st, kw = made[-1].statuses[-1]
assert st == "busy", made[-1].statuses
assert kw["ready_at"] >= time.time() + runner.BUSY_WAIT - 60 and "budget" in kw["msg"]
print("PASS an overloaded Gemini makes a busy wait")

# all models down with 503s (the RuntimeError text() raises last) is the same wait
def down(ep, args):
    for _ in range(5):
        gem.note_overload()
    raise RuntimeError("groq is unavailable (HTTP 503 after 4 tries)")


runner.run("write", "ep001", fn=down)
assert made[-1].statuses[-1][0] == "busy", made[-1].statuses
print("PASS every model overloaded makes a busy wait")

# the count starts afresh in every run: a real bug after an old overload is still an error
def bug(ep, args):
    raise KeyError("title")


runner.run("write", "ep001", fn=bug)
assert made[-1].statuses[-1][0] == "error"
print("PASS a real error is still an error")

# every step gets a deadline before it starts
def check(ep, args):
    assert gem._deadline is not None
    return {}


runner.run("engine", "ep001", fn=check)
assert gem._deadline is not None
print("PASS deadline set")

# a result's own "time" must not override the status file's timestamp (Shorts carry an upload time)
captured = {}
real_put = runner.drive.put_json
runner.drive.put_json = lambda fid, name, obj: captured.update(obj)
try:
    ep = RealEp.__new__(RealEp)
    ep.fid = "fid"
    ep.status("shorts", "done", time=1.0, url="u")
finally:
    runner.drive.put_json = real_put
assert captured["time"] > 1000 and captured["url"] == "u"
print("PASS status time wins over a result's time")

print("\nALL RUNNER TESTS PASSED")
