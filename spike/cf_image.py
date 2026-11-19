"""Spike: same scene via Cloudflare Workers AI. Usage: python cf_image.py <model> <out.png>"""
import base64, json, sys, time, uuid, urllib.request, urllib.error
from env import load
from prompts import PROMPT
env = load()
import os
if os.environ.get('CF_ACC') == '2':
    env['CLOUDFLARE_ACCOUNT_ID'], env['CLOUDFLARE_API_TOKEN'] = env['CLOUDFLARE_ACCOUNT_ID_2'], env['CLOUDFLARE_API_TOKEN_2']
model, out = sys.argv[1], sys.argv[2]
url = f"https://api.cloudflare.com/client/v4/accounts/{env['CLOUDFLARE_ACCOUNT_ID']}/ai/run/{model}"
fields = {"prompt": PROMPT, "width": "1344", "height": "768", "steps": "28"}

def call(data, ctype):
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {env['CLOUDFLARE_API_TOKEN']}", "Content-Type": ctype})
    raw = urllib.request.urlopen(req, timeout=300).read()
    return raw

t = time.time()
try:
    if "flux-2" in model:  # FLUX.2 models take multipart form input
        b = uuid.uuid4().hex
        body = "".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields.items()) + f"--{b}--\r\n"
        raw = call(body.encode(), f"multipart/form-data; boundary={b}")
    else:
        raw = call(json.dumps({"prompt": PROMPT, "width": 1344, "height": 768, "num_steps": 28}).encode(), "application/json")
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read()[:600].decode(errors="replace")); sys.exit(1)
if raw[:4] == b"\x89PNG" or raw[:3] == b"\xff\xd8\xff":
    open(out, "wb").write(raw)
else:
    open(out, "wb").write(base64.b64decode(json.loads(raw)["result"]["image"]))
print(f"saved {out} in {time.time()-t:.0f}s")
