"""Drawn pictures (16 Nov 2026): every scene that is not a chart, a map or a real person is drawn in the channel's one style.
FLUX.2 [klein] 4B on Cloudflare's free tier: 26.05 neurons a 512x512 output tile and 5.37 an input tile (pricing page,
12 Nov 2026), so a 1536x864 picture (6 tiles, counted whole) is about 160 of the 10,000 free neurons a day, some 60 pictures.
Gemini's image models answer "limit: 0" on the free tier, and klein 9B costs 1,364 neurons a picture.

The style is the same model, the same style words and the same reference picture for every drawing: a lesser model when the
allowance runs out would change the channel's look, so a drawing waits for tomorrow's allowance instead."""
import base64
import math

import requests

from studio.core import runtime
from studio.core.errors import LLMError, QuotaExhausted

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
OUT_TILE, IN_TILE = 26.05, 5.37
TILE = 512 * 512
WIDTH, HEIGHT = 1536, 864  # 16:9, multiples of 16; the camera's push stays sharp at 1080p
MAX_REFS = 4


def cost(width: int, height: int, refs: int = 0, ref_pixels: int = WIDTH * HEIGHT) -> int:
    """Neurons one drawing spends, rounded up."""
    return math.ceil(math.ceil(width * height / TILE) * OUT_TILE + refs * math.ceil(ref_pixels / TILE) * IN_TILE)


def _quota(data: dict) -> bool:
    return any(e.get("code") == 4006 or "daily free allocation" in str(e.get("message", "")) for e in data.get("errors") or [])


def draw(prompt: str, out, width: int = WIDTH, height: int = HEIGHT, seed: int | None = None, refs=()) -> int:
    """Draws prompt to out (a .png path), with up to four reference pictures for the style. The neurons spent."""
    c, led = runtime.cfg(), runtime.ledger()
    refs = list(refs)[:MAX_REFS]
    est = cost(width, height, len(refs))
    if not led.can_cf(est):
        raise QuotaExhausted("cloudflare daily neuron budget exhausted")
    form = {"prompt": (None, prompt), "width": (None, str(width)), "height": (None, str(height))}
    if seed is not None:
        form["seed"] = (None, str(seed))
    for i, ref in enumerate(refs):
        form[f"input_image_{i}"] = (f"ref{i}.png", open(ref, "rb").read(), "image/png")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{c.cf_account}/ai/run/{MODEL}",
                      headers={"Authorization": f"Bearer {c.cf_token}"}, files=form, timeout=180)
    data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not data.get("success"):
        if _quota(data):
            led.exhaust_cf()
            raise QuotaExhausted("cloudflare daily free allocation used up")
        raise LLMError(f"drawing {r.status_code}: {str(data.get('errors') or r.text)[:300]}")
    image = (data.get("result") or {}).get("image")
    if not image:
        raise LLMError("drawing: the answer held no picture")
    with open(out, "wb") as f:
        f.write(base64.b64decode(image))
    led.spend_cf(est)
    return est
