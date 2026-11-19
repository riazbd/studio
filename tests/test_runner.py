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

# every step gets a deadline before it starts
def check(ep, args):
    assert gem._deadline is not None
    return {}


runner.run("engine", "ep001", fn=check)
assert gem._deadline is not None
print("PASS deadline set")

print("\nALL RUNNER TESTS PASSED")
