"""How many people look a subject up: free, keyless and needing no audit, so it is the demand signal we can always read."""
from datetime import datetime, timedelta
from urllib.parse import quote

import requests

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user"
HEADERS = {"User-Agent": "Studio/2.0 (research tool; python-requests)"}  # Wikimedia refuses anonymous clients
MONTHS = 3


def monthly_views(title: str, now: datetime) -> int:
    """The average of the last full months. No such page means no measured demand, not an error."""
    end = now.replace(day=1) - timedelta(days=1)
    first = end.replace(day=1)
    for _ in range(MONTHS - 1):
        first = (first - timedelta(days=1)).replace(day=1)
    r = requests.get(f"{API}/{quote(title.replace(' ', '_'), safe='_')}/monthly/{first:%Y%m%d}/{end:%Y%m%d}", headers=HEADERS, timeout=30)
    if r.status_code != 200:
        return 0
    views = [i["views"] for i in r.json().get("items", [])]
    return round(sum(views) / len(views)) if views else 0
