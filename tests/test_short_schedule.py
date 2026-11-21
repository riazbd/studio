"""Offline checks for the Shorts queue: the four daily times, one kernel at a time, results and retries.

Run: python tests/test_short_schedule.py
"""
from collections import Counter
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import orchestrate as o

pushed, sent = [], []
o.kernels.push = lambda step, ep, args, work: pushed.append((step, ep, args))
o.kernels.status = lambda step: "running"
o.drive.folder = lambda ep, root: "fid"
o.tg.send = lambda msg: sent.append(msg)

status = {}


def fake_status(fid, name, default=None):
    return status.get("value")


st = {"n": 1, "current": None, "eps": {}}
after = datetime(2026, 11, 21, 1, 0, tzinfo=o.BD).timestamp()
o.time.time = lambda: after                    # a fixed clock: the test must not age out of its own schedule
made = o.schedule_shorts(st, "ep001", 4, after=after)
hours = [datetime.fromtimestamp(e["at"], o.BD).hour for e in made]
assert hours == [10, 14, 18, 22], hours
assert all(e["state"] == "pending" for e in made)
print("PASS four Shorts queued at 10, 14, 18, 22 BD")

# a film finished before 10:00 still uses today's four slots
st3 = {"shorts": []}
early = datetime(2026, 11, 21, 9, 40, tzinfo=o.BD).timestamp()
c = o.schedule_shorts(st3, "ep001", 4, after=early)
assert datetime.fromtimestamp(c[0]["at"], o.BD).date().isoformat() == "2026-11-21"
print("PASS a film finished before 10:00 uses today's four slots")

# a late set does not share its day with the next episode's set
st2 = {"shorts": []}
late = datetime(2026, 11, 21, 10, 30, tzinfo=o.BD).timestamp()
a = o.schedule_shorts(st2, "ep001", 4, after=late)
b = o.schedule_shorts(st2, "ep002", 4, after=datetime(2026, 11, 22, 4, 0, tzinfo=o.BD).timestamp())
per_day = Counter(datetime.fromtimestamp(e["at"], o.BD).date().isoformat() for e in st2["shorts"])
assert max(per_day.values()) == 4, per_day
assert datetime.fromtimestamp(a[0]["at"], o.BD).date().isoformat() == "2026-11-22"
assert datetime.fromtimestamp(b[0]["at"], o.BD).date().isoformat() == "2026-11-23"
print("PASS two episodes keep four Shorts per day")

# not due yet: nothing starts
assert o.shorts_tick("root", st, "work") is False and pushed == []

# the first is due: its kernel is pushed once
made[0]["at"] = time.time() - 1
assert o.shorts_tick("root", st, "work") is True
assert pushed == [("shorts", "ep001", {"slot": 1})], pushed
assert made[0]["state"] == "pushed"
o.drive.get_json = fake_status
assert o.shorts_tick("root", st, "work") is False and len(pushed) == 1
print("PASS one Short kernel at a time")

# its result: done
status["value"] = {"state": "done", "time": time.time(), "slot": 1, "url": "https://youtu.be/s1"}
assert o.shorts_tick("root", st, "work") is True
assert made[0]["state"] == "done" and made[0]["url"] == "https://youtu.be/s1"
assert any("Short 1/4" in m and "youtu.be/s1" in m for m in sent)
print("PASS done Short recorded and announced")

# an error retries 30 minutes later, three failures give up
made[1]["at"] = time.time() - 1
pushed.clear()
assert o.shorts_tick("root", st, "work") is True
status["value"] = {"state": "error", "time": time.time(), "slot": 2, "msg": "quota"}
assert o.shorts_tick("root", st, "work") is True
assert made[1]["state"] == "pending" and made[1]["tries"] == 1 and made[1]["at"] > time.time()
for _ in range(2):
    made[1]["at"] = time.time() - 1
    o.shorts_tick("root", st, "work")
    status["value"] = {"state": "error", "time": time.time(), "slot": 2, "msg": "quota"}
    o.shorts_tick("root", st, "work")
assert made[1]["state"] == "failed" and made[1]["tries"] == 3
print("PASS error retries, then gives up")

print("\nALL SHORTS SCHEDULE TESTS PASSED")
