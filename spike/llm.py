"""Text generation for the pipeline: Gemini first (best quality), Cloudflare Workers AI as fallback
(free-plan models: Qwen 3.8 27B / gpt-oss-120b / Llama 3.3 70B), so a quota wall never stops production."""
import json
import re
import time
import urllib.error
import urllib.request

from env import load

GEMINI = ["gemini-3.1-pro-preview", "gemini-3.8-flash", "gemini-3.7-flash"]
CLOUDFLARE = ["@cf/qwen/qwen3.8-27b", "@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"]   # free-plan models


def _env():
    e = {}
    for line in open(__file__.replace("spike\\llm.py", ".env").replace("spike/llm.py", ".env"), encoding="utf-8"):
        if "=" in line and not line.startswith("#"):
            k, v = line.strip().split("=", 1)
            e[k] = v
    return e


def _gemini(prompt, system, temperature, max_tokens, json_mode):
    keys = load()["GEMINI_KEYS"]
    cfg = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    for m in GEMINI:
        for k in keys:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                         data=json.dumps(body).encode(), headers={"x-goog-api-key": k, "Content-Type": "application/json"})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=300))
                return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"]), m
            except urllib.error.HTTPError as e:
                if e.code in (429, 403, 500, 503):
                    continue
                raise
            except Exception:
                continue
    return None, None


def _cloudflare(prompt, system, temperature, max_tokens):
    e = _env()
    accounts = [(e.get("CLOUDFLARE_ACCOUNT_ID"), e.get("CLOUDFLARE_API_TOKEN")), (e.get("CLOUDFLARE_ACCOUNT_ID_2"), e.get("CLOUDFLARE_API_TOKEN_2"))]
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    last = None
    for m in CLOUDFLARE:
        for acc, tok in accounts:
            if not acc or not tok:
                continue
            body = {"messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
            req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{m}", data=json.dumps(body).encode(),
                                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=600))
                res = r.get("result", {})
                text = res.get("response")
                if text is None and "choices" in res:
                    text = res["choices"][0]["message"].get("content")
                if isinstance(text, (dict, list)):
                    text = json.dumps(text)
                if text:
                    return text, m
            except urllib.error.HTTPError as ex:
                last = f"{m} {ex.code} {ex.read()[:200]!r}"
            except Exception as ex:
                last = f"{m} {type(ex).__name__}"
    raise RuntimeError("all text models failed: " + str(last))


def chat(prompt, system="", temperature=0.9, max_tokens=8000, json_mode=False):
    text, model = _gemini(prompt, system, temperature, max_tokens, json_mode)
    if text is None:
        text, model = _cloudflare(prompt + ("\n\nOutput valid JSON only." if json_mode else ""), system, temperature, max_tokens)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    print(f"  [llm: {model}, {len(text)} chars]", flush=True)
    return text


def chat_json(prompt, system="", temperature=0.7, max_tokens=12000):
    for attempt in range(3):
        t = chat(prompt, system, temperature, max_tokens, json_mode=True)
        t = re.sub(r"^```(?:json)?|```$", "", t.strip(), flags=re.M).strip()
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        try:
            return json.loads(m.group(0) if m else t)
        except Exception:
            prompt += "\n\nYour previous answer was not valid JSON. Output only valid JSON."
    raise ValueError("no valid JSON from model")


if __name__ == "__main__":
    print(chat("In one sentence, what does rain sound like at 3am to someone who cannot sleep?", max_tokens=300))
