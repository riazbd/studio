"""Spike: one cozy hand-painted anime scene from Gemini. Usage: python image.py <model> <key_index> <out.png>"""
import base64, json, sys, time, urllib.request, urllib.error
from env import load

from prompts import PROMPT

model, idx, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
key = load()["GEMINI_KEYS"][idx]
body = {"contents": [{"parts": [{"text": PROMPT}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}}
req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                             data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
t = time.time()
try:
    resp = json.load(urllib.request.urlopen(req, timeout=300))
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read()[:1500].decode(errors="replace")); sys.exit(1)
for part in resp["candidates"][0]["content"]["parts"]:
    if "inlineData" in part:
        open(out, "wb").write(base64.b64decode(part["inlineData"]["data"]))
        print(f"saved {out} in {time.time()-t:.0f}s", resp.get("usageMetadata", {}))
        break
else:
    print("no image:", json.dumps(resp)[:400])
