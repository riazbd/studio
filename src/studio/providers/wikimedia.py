"""Every request to Wikipedia, Wikidata and Commons. Wikimedia refuses a client that asks too fast (429) or is busy
(503); such a refusal is waited out, and one that lasts stops the step so the engine runs it again later. Before,
each caller read a refusal as "no such picture": the lab pilot of 10 Nov 2026 found Deutsche Mark and Bundesbank
pictureless, and a portrait would have become a name card the same way."""
import time

import requests

HEADERS = {"User-Agent": "Studio/2.0 (documentary research; https://story.riaznur.com) python-requests"}  # the policy asks for a contact
REFUSED = (429, 503)
TRIES = 5
LONGEST_WAIT = 30.0


class Throttled(RuntimeError):
    """Wikimedia kept refusing after waiting; not a missing page. Never a RequestException, which callers read as
    "nothing there"."""


def _wait(r, attempt: int) -> float:
    try:
        asked = float(r.headers.get("Retry-After"))
    except (TypeError, ValueError):
        asked = 2.0 * 2 ** attempt
    return min(max(asked, 1.0), LONGEST_WAIT)


def get(url: str, params: dict | None = None, timeout: float = 60):
    """requests.get with the studio's User-Agent; a 429 or 503 is asked again after the wait it names."""
    for attempt in range(TRIES):
        r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
        if r.status_code not in REFUSED:
            return r
        if attempt < TRIES - 1:
            time.sleep(_wait(r, attempt))
    raise Throttled(f"{url.split('/')[2]} refused {TRIES} times ({r.status_code}): try later")
