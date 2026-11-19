import json, urllib.request
from env import load
env = load()
for acc, tok in [(env["CLOUDFLARE_ACCOUNT_ID"], env["CLOUDFLARE_API_TOKEN"]), (env["CLOUDFLARE_ACCOUNT_ID_2"], env["CLOUDFLARE_API_TOKEN_2"])]:
    req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search?task=Text-to-Image&per_page=100",
                                 headers={"Authorization": f"Bearer {tok}"})
    try:
        print([m["name"] for m in json.load(urllib.request.urlopen(req, timeout=30))["result"]])
    except Exception as e:
        print("error", e)
