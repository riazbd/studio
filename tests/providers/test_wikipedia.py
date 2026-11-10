from datetime import datetime, timezone

import requests

from studio.providers import wikipedia

NOW = datetime(2026, 11, 7, tzinfo=timezone.utc)


class Reply:
    def __init__(self, status, data=None):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def test_demand_is_the_average_of_the_last_full_months(monkeypatch):
    seen = {}

    def get(url, **kw):
        seen["url"], seen["headers"] = url, kw["headers"]
        return Reply(200, {"items": [{"views": 100}, {"views": 200}, {"views": 300}]})
    monkeypatch.setattr(requests, "get", get)
    assert wikipedia.monthly_views("Suez Canal", NOW) == 200
    assert "Suez_Canal" in seen["url"] and "/monthly/20260801/20261031" in seen["url"]
    assert "User-Agent" in seen["headers"]  # Wikimedia refuses anonymous clients


def test_a_page_that_does_not_exist_has_no_demand(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, **kw: Reply(404))
    assert wikipedia.monthly_views("Not a page", NOW) == 0


def test_an_odd_title_cannot_change_the_address(monkeypatch):
    seen = {}

    def get(url, **kw):
        seen["url"] = url
        return Reply(404)
    monkeypatch.setattr(requests, "get", get)
    wikipedia.monthly_views("AC/DC ?x=1", NOW)
    assert "AC%2FDC_%3Fx%3D1" in seen["url"]


def test_who_someone_is_comes_from_their_articles_short_description(monkeypatch):
    """A person with no free photograph is shown as who they are: "German economist", not a bare name (tenth pilot)."""
    monkeypatch.setattr(requests, "get", lambda url, **kw: Reply(200, {"query": {"pages": {"1": {"pageprops": {"wikibase-shortdesc": "German economist (1924–2024)"}}}}}))
    assert wikipedia.describe("Helmut Schlesinger") == "German economist (1924–2024)"
    monkeypatch.setattr(requests, "get", lambda url, **kw: (_ for _ in ()).throw(requests.ConnectionError("down")))
    assert wikipedia.describe("Helmut Schlesinger") == ""
