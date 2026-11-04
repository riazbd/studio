"""Cloudflare Workers AI FLUX.2 klein 4B (free tier), with cast reference images for consistency."""
import base64
import io
import math
from pathlib import Path

import requests
from PIL import Image

from sf import runtime
from sf.llm import quota_exhausted

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
NEURONS_PER_TILE = 26.05  # per 512x512 tile, output and input images alike


class BudgetExceeded(RuntimeError):
    pass


class Flagged(RuntimeError):
    pass


class CFError(RuntimeError):
    pass


def neurons(w: int, h: int, n_refs: int) -> int:
    """Estimated cost; refs are sent at <=512x512, one tile each."""
    return math.ceil(NEURONS_PER_TILE * (math.ceil(w / 512) * math.ceil(h / 512) + n_refs))


def _ref_jpeg(path: Path) -> bytes:
    im = Image.open(path).convert("RGB")
    im.thumbnail((512, 512))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def generate(prompt: str, seed: int, refs: list[Path] = (), w: int = 768, h: int = 1344) -> bytes:
    c, led = runtime.cfg(), runtime.ledger()
    est = neurons(w, h, len(refs))
    if not led.can_cf(est):
        raise BudgetExceeded(f"cloudflare budget: {led.cf_left()} neurons left, need {est}")
    files = {"prompt": (None, prompt), "width": (None, str(w)), "height": (None, str(h)), "seed": (None, str(seed))}
    for i, ref in enumerate(refs):
        files[f"input_image_{i}"] = (f"ref{i}.jpg", _ref_jpeg(Path(ref)), "image/jpeg")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{c.cf_account}/ai/run/{MODEL}",
                      headers={"Authorization": f"Bearer {c.cf_token}"}, files=files, timeout=180)
    try:
        data = r.json()
    except ValueError:
        raise CFError(f"cloudflare {r.status_code}: {r.text[:200]}")
    if not data.get("success"):
        if quota_exhausted(data):
            led.exhaust_cf()
            raise BudgetExceeded("cloudflare daily allocation used up")
        if "flagged" in str(data.get("errors")).lower():
            raise Flagged(str(data.get("errors")))
        raise CFError(f"cloudflare {r.status_code}: {data.get('errors')}")
    led.spend_cf(est)
    return base64.b64decode(data["result"]["image"])
