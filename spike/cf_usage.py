"""Neurons used today per Cloudflare account and model (Workers AI free tier = 10,000/day)."""
import datetime, json, urllib.request
from env import load
env = load()
today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
for acc, tok in [(env["CLOUDFLARE_ACCOUNT_ID"], env["CLOUDFLARE_API_TOKEN"]), (env["CLOUDFLARE_ACCOUNT_ID_2"], env["CLOUDFLARE_API_TOKEN_2"])]:
    q = """query($a:String!,$d:Date!){viewer{accounts(filter:{accountTag:$a}){aiInferenceAdaptiveGroups(limit:50,filter:{date_geq:$d}){count sum{totalNeurons} dimensions{modelId}}}}}"""
    req = urllib.request.Request("https://api.cloudflare.com/client/v4/graphql", data=json.dumps({"query": q, "variables": {"a": acc, "d": today}}).encode(),
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=30))
    if r.get("errors"): print("error", r["errors"][0]["message"]); continue
    for g in r["data"]["viewer"]["accounts"][0]["aiInferenceAdaptiveGroups"]:
        print(acc[:4], g["dimensions"]["modelId"], "calls", g["count"], "neurons", round(g["sum"]["totalNeurons"], 1))
