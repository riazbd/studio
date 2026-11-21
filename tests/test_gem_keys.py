"""Offline checks for the Gemini key handling: no network, no quota, no secrets.

Run: python tests/test_gem_keys.py
"""
import io
import json
import sys
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import gem

KEYS = ["key-a", "key-b", "key-c", "key-d"]
ZERO = json.dumps({"error": {"code": 429, "message": "Quota exceeded",
    "details": [{"metadata": {"quota_limit": "ApiRequestsPerMinutePerProjectPerRegion",
                              "quota_limit_value": "0"}}]}})
DAILY = json.dumps({"error": {"code": 429,
    "message": "You exceeded your current quota. Quota exceeded for metric: "
               "generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, "
               "model: gemini-3.8-flash, description: Generate content requests per day limit exceeded on Free Tier."}})
MINUTE = json.dumps({"error": {"code": 429, "message": "Rate limited",
    "details": [{"metadata": {"quota_limit": "GenerateContentRequestsPerMinutePerProjectPerRegion",
                              "quota_limit_value": "15"}}]}})
FORBIDDEN = json.dumps({"error": {"code": 403, "message": "Permission denied on the service.",
    "status": "PERMISSION_DENIED"}})


def reset(keys=KEYS):
    gem._rest.clear()
    gem._dead.clear()
    gem._labels.clear()
    gem._deadline = None
    store = {"GEMINI_KEYS": list(keys)}
    gem.env = lambda: store
    gem._ensure_labels()


def http_error(code, body):
    return urllib.error.HTTPError("https://example.invalid", code, "error", {}, io.BytesIO(body.encode()))


def fake_urlopen(*responses):
    seq = list(responses)

    def open_(_req, timeout=None):
        item = seq.pop(0)
        if isinstance(item, Exception):
            raise item
        return io.BytesIO(json.dumps(item).encode())

    gem.urllib.request.urlopen = open_


def expect(name, fn, exc, contains=""):
    try:
        fn()
    except exc as e:
        assert contains in str(e), (name, str(e))
        print("PASS", name, "->", str(e)[:120])
        return e
    except Exception as e:
        raise AssertionError(f"{name}: expected {exc.__name__}, got {type(e).__name__}: {e}")
    raise AssertionError(f"{name}: expected {exc.__name__}, nothing raised")


# 1. classification of the real error shapes
assert gem._classify_429(ZERO) == "zero"
assert gem._classify_429(DAILY) == "daily"
assert gem._classify_429(MINUTE) == "minute"
print("PASS classify 429: zero / daily / minute")

# 2. all keys out for the day -> QuotaWait, not an endless minute loop
reset()
fake_urlopen(*[http_error(429, DAILY) for _ in KEYS])
before = time.time()
e = expect("all daily -> QuotaWait", lambda: gem._call("m", {}), gem.QuotaWait)
assert e.ready_at > before + 60 * 60, e.ready_at
assert len(gem._dead) == 0 and len(gem._rest) == len(KEYS)
print("PASS daily rest is long:", round((e.ready_at - before) / 3600, 1), "hours")

# 3. zero-quota keys are dropped; a daily key then decides the wait
reset(KEYS[:2])
fake_urlopen(http_error(429, ZERO), http_error(429, DAILY))
e = expect("zero + daily -> QuotaWait", lambda: gem._call("m", {}), gem.QuotaWait)
assert len(gem._dead) == 1 and KEYS[0] in gem._dead, gem._dead
print("PASS zero-quota key dropped, daily key rested")

# 4. every key refused -> a clear error, not a silent wait
reset(KEYS[:2])
fake_urlopen(http_error(403, FORBIDDEN), http_error(403, FORBIDDEN))
expect("all forbidden -> RuntimeError", lambda: gem._call("m", {}), RuntimeError, "no working Gemini key")
assert len(gem._dead) == 2

# 5. a healthy key is used and rotated to the back
reset()
fake_urlopen({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
parts = gem._call("m", {})
assert parts[0]["text"] == "ok"
assert gem.env()["GEMINI_KEYS"][-1] == KEYS[0]
print("PASS healthy key answers and rotates")

# 6. a 5xx key cools down instead of holding the kernel forever
reset(KEYS[:1])
old_max, old_cd = gem.MAX_5XX, gem.COOLDOWN
gem.MAX_5XX, gem.COOLDOWN = 0, 1
gem.set_deadline(1)
before = time.time()
try:
    fake_urlopen(http_error(503, "{}"))
    expect("5xx capped -> cooldown -> StepTimeout", lambda: gem._call("m", {}), gem.StepTimeout)
    assert time.time() - before < 5
finally:
    gem.MAX_5XX, gem.COOLDOWN = old_max, old_cd

# 6b. a 5xx key cools down and tries again; it does not sit until the other key's midnight
reset(KEYS[:2])
old_max, old_cd = gem.MAX_5XX, gem.COOLDOWN
gem.MAX_5XX, gem.COOLDOWN = 0, 1
gem.set_deadline(1)
before = time.time()
try:
    fake_urlopen(http_error(429, DAILY), http_error(503, "{}"))
    expect("5xx + daily -> short cooldown, then the budget", lambda: gem._call("m", {}), gem.StepTimeout)
    assert time.time() - before < 5
finally:
    gem.MAX_5XX, gem.COOLDOWN = old_max, old_cd

# 7. a spent time budget ends the call
reset()
gem.set_deadline(-1)
expect("deadline -> StepTimeout", lambda: gem._call("m", {}), gem.StepTimeout, "time budget")

# 8. a per-minute limit rests the key for the given delay, then the next key is tried
reset()
fake_urlopen(http_error(429, MINUTE), {"candidates": [{"content": {"parts": [{"text": "second"}]}}]})
parts = gem._call("m", {})
assert parts[0]["text"] == "second"
assert gem._rest[(KEYS[0], "m")] > time.time()
print("PASS minute limit rotates to the next key")

# 9. text-only work goes to Groq; pictures still go to Gemini
import numpy as np

reset()
store = {"GEMINI_KEYS": list(KEYS), "GROQ_API_KEY": "g"}
gem.env = lambda: store
seen = {}
gem._groq = lambda messages, **kw: (seen.update(messages=messages, kw=kw) or '{"ok": true}')
assert gem.text("write", system="sys", json_mode=True) == {"ok": True}
assert seen["messages"][0] == {"role": "system", "content": "sys"} and seen["kw"]["json_mode"] is True
print("PASS text-only goes to Groq")

gem._jpeg = lambda img: {"inline_data": {"mime_type": "image/jpeg", "data": ""}}
used = []
gem._call = lambda model, body: (used.append(model) or [{"text": "seen"}])
assert gem.text("look", images=["fake.png"]) == "seen"
assert used == [gem.VISION_MODEL]
print("PASS pictures go to Gemini vision")

gem._groq = lambda messages, **kw: (_ for _ in ()).throw(RuntimeError("no allowance"))
used.clear()
assert gem.text("write") == "seen" and used == [gem.VISION_MODEL]
print("PASS Groq trouble falls back to Gemini for text")

# 10. Kokoro speaks the passage only, never the spoken direction
class FakeOut:
    def __init__(self, audio):
        self.output = type("Out", (), {"audio": audio})()


class FakePipe:
    def __call__(self, text, voice=None, speed=1):
        seen["tts"] = (text, voice)
        return iter([FakeOut(np.full(24000, 0.1, np.float32))])


gem._KOKORO = FakePipe()
a = gem.tts("the passage", direction="SHOUT THIS")
assert seen["tts"] == ("the passage", gem.KOKORO_VOICE), seen["tts"]
assert len(a) == 24000 and a.dtype == np.float32
print("PASS Kokoro speaks the passage, not the direction")

print("\nALL GEM TESTS PASSED")
