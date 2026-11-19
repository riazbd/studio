import json, urllib.request, urllib.error
from env import load
env = load()
for i, key in enumerate(env["GEMINI_KEYS"], 1):
    try:
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                                     headers={"x-goog-api-key": key})
        models = json.load(urllib.request.urlopen(req, timeout=30))["models"]
        names = [m["name"].split("/")[1] for m in models]
        if i == 1:
            print("ALL:", ", ".join(n for n in names if any(t in n for t in ("image", "imagen", "tts", "veo", "pro", "flash"))))
        print(f"key {i}: ok, {len(names)} models")
    except urllib.error.HTTPError as e:
        print(f"key {i}: HTTP {e.code} {e.read()[:150]!r}")
