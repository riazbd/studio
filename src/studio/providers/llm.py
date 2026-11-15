"""Text and vision LLM, all on free allowances, tried in this order until one answers:
  Gemini (both Google projects' keys), then Gemma on the same keys (a far larger daily allowance),
  then the free tiers of Groq, Cerebras, Mistral and OpenRouter (each only when its key is in .env),
  then Cloudflare Workers AI. Running out of one is never a stop while another still has room."""
import base64
import contextlib
import io
import json
import os
import re
import threading
import time
from pathlib import Path

import requests
from PIL import Image

from studio.core import runtime
from studio.core.errors import LLMError, QuotaExhausted
from studio.providers import keys

# tried in order; an overloaded (503), rate-limited (429) or retired (404) model moves on to the next one
GEMINI_ROUNDS = 3
GEMINI_MODELS = os.environ.get("STUDIO_GEMINI_MODELS", "gemini-3.5-flash,gemini-3.8-flash,gemini-flash-latest,gemini-3.5-flash-lite,gemini-flash-lite-latest").split(",")
GEMMA = "gemma-4-31b-it"  # free on the Gemini keys, with its own allowance; no JSON mode, so the prompt carries the shape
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


def _models(name: str, default: str) -> list[str]:
    return [m for m in os.environ.get(f"STUDIO_{name.upper()}_MODELS", default).split(",") if m]


# (name, chat completions URL, settings field, models): OpenAI-shaped APIs with a free tier; text only
FREE = (
    ("groq", "https://api.groq.com/openai/v1/chat/completions", "groq_key", _models("groq", "openai/gpt-oss-120b,llama-3.3-70b-versatile")),
    ("cerebras", "https://api.cerebras.ai/v1/chat/completions", "cerebras_key", _models("cerebras", "gpt-oss-120b,qwen-3-235b-a22b-instruct-2507")),
    ("mistral", "https://api.mistral.ai/v1/chat/completions", "mistral_key", _models("mistral", "mistral-medium-latest,mistral-small-latest")),
    ("openrouter", "https://openrouter.ai/api/v1/chat/completions", "openrouter_key", _models("openrouter", "openai/gpt-oss-120b:free,deepseek/deepseek-chat-v3.1:free")),
)


def _free(prompt, temperature, url, key, model) -> str:
    r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=240,
                      json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": temperature})
    if r.status_code != 200:
        raise _Retryable(f"{url.split('/')[2]} {model} {r.status_code}")
    out = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content")
    if not isinstance(out, str) or not out.strip():
        raise _Retryable(f"{model} gave no text")
    return out


def _elsewhere(prompt, want_json, temperature, checker: bool):
    """The free tiers outside Google, in order; for a check, models that are not Gemini's own family come first."""
    c, last = runtime.cfg(), None
    for name, url, field, models in FREE:
        key = getattr(c, field, "")
        for model in models if key else ():
            if checker and "gpt-oss" not in model:
                continue  # the checker is the model that proved it can check (gpt-oss-120b), wherever it is hosted
            try:
                text = _free(prompt, temperature, url, key, model)
                return parse_json(text) if want_json else text.strip()
            except (LLMError, json.JSONDecodeError, requests.RequestException, ValueError) as e:
                last = e
    raise _Retryable(f"no free tier answered: {last}")


TEXT = "text"  # the text allowance of each key, apart from the voice's (providers.keys)
GEMINI_WAIT = 420  # seconds: a re-draft (the last draft and its faults in, a whole script out) timed out at 180 (11 Nov 2026)


_first = threading.local()


@contextlib.contextmanager
def first_key(i: int):
    """This thread asks Google key i first: minutes planned at once each start on their own key (11 Nov 2026)."""
    _first.i = i
    try:
        yield
    finally:
        _first.i = 0


@contextlib.contextmanager
def patience(seconds: float):
    """This thread waits at most seconds on one Gemini model before the next: the planner's minutes waited up to 17
    minutes on a busy model while the next answered in 13 s (11 Nov 2026)."""
    _first.wait = seconds
    try:
        yield
    finally:
        _first.wait = None


def _gemini(prompt, want_json, image_paths, temperature, model):
    pool = keys.gemini()
    prefer = getattr(_first, "i", 0) or None  # minutes planned at once each start on their own key
    parts = [{"text": prompt}] + [{"inline_data": {"mime_type": "image/jpeg", "data": _jpeg_b64(p)}}
                                  for p in image_paths]
    gen = {"temperature": temperature}
    if want_json and not model.startswith("gemma"):
        gen["responseMimeType"] = "application/json"
    r = None
    for _ in range(len(pool.keys)):  # each Google project has its own allowance: a resting key hands over to the next
        try:
            with pool.lease(TEXT, model, prefer=prefer) as key:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json={"contents": [{"parts": parts}], "generationConfig": gen},
                                  timeout=getattr(_first, "wait", None) or GEMINI_WAIT)
                if r.status_code == 429:
                    pool.limited(key, TEXT, model, r.text)
                elif r.status_code in (400, 401, 403) and "api key" in r.text.lower():
                    pool.bad(key)
                else:
                    break
        except keys.Spent as e:
            raise _Retryable(f"gemini {model} 429: every key is resting ({e})") from e
        prefer = None
    if r is None:
        raise _Retryable(f"gemini {model} 429: no key")
    if r.status_code in (404, 429) or r.status_code >= 500:
        raise _Retryable(f"gemini {model} {r.status_code}")
    if r.status_code != 200:
        raise LLMError(f"gemini {r.status_code}: {r.text[:300]}")
    cands = r.json().get("candidates") or []
    if not cands:
        raise _Retryable("gemini returned no candidates")
    return "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []) if not p.get("thought"))


def generate(body: dict, accept, models=None):
    """One Gemini request (audio heard, a judgement) asked of each model in turn, each key once, lent by the pool:
    a key resting from a limit is skipped and one that hits a limit rests. The first answer accept(text) does not
    turn down (None), else None when no key and no model gave one."""
    pool = keys.gemini()
    for model in models or GEMINI_MODELS:
        for _ in range(len(pool.keys)):
            try:
                with pool.lease(TEXT, model) as key:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                      headers={"x-goog-api-key": key}, json=body, timeout=300)
                    if r.status_code == 429:
                        pool.limited(key, TEXT, model, r.text)
                        continue
                    if r.status_code in (400, 401, 403) and "api key" in str(r.text).lower():
                        pool.bad(key)
                        continue
                    text = r.json()["candidates"][0]["content"]["parts"][0]["text"] if r.status_code == 200 else None
            except keys.Spent:
                break
            except (requests.RequestException, KeyError, IndexError, ValueError, TypeError):
                text = None
            got = accept(text) if text else None
            if got is not None:
                return got
    return None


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


def _limited(e) -> bool:
    return isinstance(e, QuotaExhausted) or " 429" in str(e)


def complete(prompt: str, *, json_schema: dict | None = None, image_paths=(), temperature: float = 0.8, models=None, other_family: bool = False,
             fallback: bool = True):
    """Returns text, or parsed JSON when json_schema is given (the schema is descriptive; prompts carry the shape).
    models picks which Gemini models to spend: each has its own small daily limit, so routine work asks for the plentiful one.
    Writing: Gemini, Gemma, the free tiers, Cloudflare. A check (other_family): Cloudflare's gpt-oss, the same model on the
    free tiers, then Gemma. Only when every one of them is out of its allowance does the caller wait for tomorrow."""
    want_json = json_schema is not None
    images = list(image_paths)
    google = bool(runtime.cfg().gemini_key)
    failures = []

    def answer(text):
        return parse_json(text) if want_json else text.strip()

    if google and not other_family:  # other_family: a check on Gemini's work must not come from Gemini
        for rnd in range(GEMINI_ROUNDS):  # Gemini overload (503) is usually over in a minute or two
            busy = False
            for model in models or GEMINI_MODELS:  # one try per model, then the next
                try:
                    return answer(_gemini(prompt, want_json, images, temperature, model))
                except (_Retryable, requests.RequestException) as e:
                    failures.append(e)
                    busy = busy or not _limited(e)  # a daily limit is not over in a minute: no use waiting for it
                except (LLMError, json.JSONDecodeError) as e:
                    failures.append(e)
            if not busy or rnd == GEMINI_ROUNDS - 1:
                break
            time.sleep(30 * (rnd + 1))

    def gemma():
        return answer(_gemini(prompt, want_json, images, temperature, GEMMA))

    def free():
        if images:
            raise LLMError("the free tiers read no images")
        return _elsewhere(prompt, want_json, temperature, other_family)

    def cloudflare():
        for attempt in range(3):
            try:
                return answer(_cloudflare(prompt, want_json, images, temperature, CF_CHECKER) if other_family else _cloudflare(prompt, want_json, images, temperature))
            except QuotaExhausted:
                raise
            except (LLMError, json.JSONDecodeError, requests.RequestException) as e:
                if attempt == 2:
                    raise LLMError(f"cloudflare: {e}") from e
                time.sleep(min(60, 8 * (attempt + 1)))

    if not fallback:  # the writer: a lesser model wrote a 256-word film (9 Nov 2026); like the voice, it waits for Gemini
        if any(_limited(e) for e in failures) or not failures:
            raise QuotaExhausted(f"the writer's Gemini models are out of allowance or busy: {failures[-1] if failures else 'no key'}")
        seen = list(dict.fromkeys(str(e)[:160] for e in failures))  # every model's answer: the last alone hid 3.6's (11 Nov 2026)
        raise LLMError(f"the writer's Gemini models failed: {'; '.join(seen)}")
    stages = [cloudflare, free] + ([gemma] if google else []) if other_family else ([gemma] if google else []) + [free, cloudflare]
    for stage in stages:
        try:
            return stage()
        except (LLMError, json.JSONDecodeError, requests.RequestException, ValueError) as e:
            failures.append(e)
    last = failures[-1] if failures else None
    if failures and any(_limited(e) for e in failures):
        raise QuotaExhausted(f"every free allowance is used up for now: {last}")
    raise LLMError(f"all providers failed: {last}")
