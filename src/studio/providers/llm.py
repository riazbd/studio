"""Text and vision LLM: Gemini free tier first, Cloudflare Workers AI Llama 4 Scout as the fallback."""
import base64
import io
import json
import os
import re
import time
from pathlib import Path

import requests
from PIL import Image

from studio.core import runtime
from studio.core.errors import LLMError, QuotaExhausted

# tried in order; an overloaded (503), rate-limited (429) or retired (404) model moves on to the next one
GEMINI_ROUNDS = 3
GEMINI_MODELS = os.environ.get("STUDIO_GEMINI_MODELS", "gemini-3.5-flash,gemini-3.8-flash,gemini-flash-latest,gemini-3.5-flash-lite,gemini-flash-lite-latest").split(",")
CF_MODEL = "@cf/meta/llama-4-scout-17b-16e-instruct"
# Workers AI pricing for Llama 4 Scout, in neurons per token ($0.27 / $0.85 per M tokens at $0.011 per 1k neurons)
CF_CHECKER = "@cf/openai/gpt-oss-120b"  # on one hand-graded draft: caught 7 of 8 invented details with no false alarm; Llama 4 Scout raised 3 of 6
CF_NEURONS_IN, CF_NEURONS_OUT = 24545 / 1e6, 77273 / 1e6


def _jpeg_b64(path: Path, side=1024) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((side, side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return base64.b64encode(buf.getvalue()).decode()


def parse_json(text: str):
    """Best-effort JSON from model text: strips code fences and leading chatter."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M)
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        pass
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise LLMError(f"no JSON in reply: {text[:200]}")
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[start:end + 1], strict=False)


def keyed(res, key: str) -> dict:
    """Models sometimes return the bare list (or a differently named key) instead of {key: [...]}."""
    if isinstance(res, list):
        return {key: res}
    if isinstance(res, dict) and key not in res:
        lists = [v for v in res.values() if isinstance(v, list)]
        if len(lists) == 1:
            return {**res, key: lists[0]}
    return res if isinstance(res, dict) else {key: []}


def _gemini(prompt, want_json, image_paths, temperature, model):
    key = runtime.cfg().gemini_key
    parts = [{"text": prompt}] + [{"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(p)}}
                                  for p in image_paths]
    gen = {"temperature": temperature}
    if want_json:
        gen["responseMimeType"] = "application/json"
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                      headers={"x-goog-api-key": key}, json={"contents": [{"parts": parts}], "generationConfig": gen},
                      timeout=180)
    if r.status_code in (404, 429) or r.status_code >= 500:
        raise _Retryable(f"gemini {model} {r.status_code}")
    if r.status_code != 200:
        raise LLMError(f"gemini {r.status_code}: {r.text[:300]}")
    cands = r.json().get("candidates") or []
    if not cands:
        raise _Retryable("gemini returned no candidates")
    return "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []) if not p.get("thought"))


def quota_exhausted(data: dict) -> bool:
    """Workers AI error 4006: the account's daily free neurons are used up."""
    return any(e.get("code") == 4006 or "daily free allocation" in str(e.get("message", ""))
               for e in data.get("errors") or [])


def _cloudflare(prompt, want_json, image_paths, temperature, model=CF_MODEL):
    c, led = runtime.cfg(), runtime.ledger()
    est = int((len(prompt) / 3.5 + 1000 * len(image_paths)) * CF_NEURONS_IN + 4000 * CF_NEURONS_OUT) + 1
    if not led.can_cf(est):
        raise QuotaExhausted("cloudflare daily neuron budget exhausted")
    content = [{"type": "text", "text": prompt}] + [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{_jpeg_b64(p, 768)}"}}
        for p in image_paths]
    body = {"messages": [{"role": "user", "content": content if image_paths else prompt}],
            "max_tokens": 8000, "temperature": temperature}
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{c.cf_account}/ai/run/{model}",
                      headers={"Authorization": f"Bearer {c.cf_token}"}, json=body, timeout=240)
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not data.get("success"):
        if quota_exhausted(data):
            led.exhaust_cf()
            raise QuotaExhausted("cloudflare daily free allocation used up")
        raise LLMError(f"cloudflare {r.status_code}: {str(data.get('errors') or r.text)[:300]}")
    res = data["result"]
    usage = res.get("usage") or {}
    spent = usage.get("prompt_tokens", 0) * CF_NEURONS_IN + usage.get("completion_tokens", 0) * CF_NEURONS_OUT
    led.spend_cf(int(spent) + 1 if usage else est)
    out = res.get("response")
    if out is None and res.get("choices"):  # the newer models answer in the OpenAI shape
        out = res["choices"][0]["message"].get("content")
    return out if isinstance(out, str) else json.dumps(out)


class _Retryable(LLMError):
    pass


def complete(prompt: str, *, json_schema: dict | None = None, image_paths=(), temperature: float = 0.8, models=None, other_family: bool = False):
    """Returns text, or parsed JSON when json_schema is given (the schema is descriptive; prompts carry the shape).
    models picks which Gemini models to spend: each has its own small daily limit, so routine work asks for the plentiful one."""
    want_json = json_schema is not None
    images = list(image_paths)
    last = None
    if runtime.cfg().gemini_key and not other_family:  # other_family: a check on Gemini's work must not come from Gemini
        for rnd in range(GEMINI_ROUNDS):  # Gemini overload (503) is usually over in a minute or two
            busy = False
            for model in models or GEMINI_MODELS:  # one try per model, then the next
                try:
                    text = _gemini(prompt, want_json, images, temperature, model)
                    return parse_json(text) if want_json else text.strip()
                except (_Retryable, requests.RequestException) as e:
                    last, busy = e, True
                except (LLMError, json.JSONDecodeError) as e:
                    last = e
            if not busy or rnd == GEMINI_ROUNDS - 1:
                break
            time.sleep(30 * (rnd + 1))
    for attempt in range(3):
        try:
            text = _cloudflare(prompt, want_json, images, temperature, CF_CHECKER) if other_family else _cloudflare(prompt, want_json, images, temperature)
            return parse_json(text) if want_json else text.strip()
        except QuotaExhausted as e:
            last = e
            break
        except (LLMError, json.JSONDecodeError, requests.RequestException) as e:
            last = e
            time.sleep(min(60, 8 * (attempt + 1)))
    if isinstance(last, QuotaExhausted):
        raise QuotaExhausted(f"all providers out of quota: {last}")
    raise LLMError(f"all providers failed: {last}")
