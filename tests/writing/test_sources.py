import requests

from studio.providers import llm, sources, wikipedia
from studio.writing import evidence


class Reply:
    def __init__(self, status=200, data=None, text="", url="https://www.example.org/a", ctype="text/html"):
        self.status_code, self._data, self.text, self.url = status, data, text, url
        self.headers = {"content-type": ctype}

    def json(self):
        return self._data


HITS = [{"href": "https://unctad.org/news/x", "title": "Red Sea report"}, {"href": "https://www.reddit.com/r/a", "title": "thread"},
        {"href": "https://www.reuters.com/y", "title": "Canal revenue"}, {"href": "https://unctad.org/news/x", "title": "Red Sea report"}]


def test_a_search_gives_each_real_source_once_and_skips_forums(monkeypatch):
    monkeypatch.setattr(sources, "_web", lambda q: HITS)
    assert sources.search("why does it matter") == [{"url": "https://unctad.org/news/x", "site": "unctad.org", "title": "Red Sea report"}, {"url": "https://www.reuters.com/y", "site": "reuters.com", "title": "Canal revenue"}]


def test_a_failed_search_is_no_sources_not_a_crash(monkeypatch):
    def boom(q):
        raise RuntimeError("blocked")
    monkeypatch.setattr(sources, "_web", boom)
    assert sources.search("q") == []


PAGE = """<html><head><title>Suez traffic falls | UN Trade</title><style>.a{color:red}</style><script>var x=1;</script></head>
<body><nav>Home About</nav><article><p>Weekly container ship transits have fallen by 67%.</p><p>Costs   rose
sharply.</p></article></body></html>"""


def test_a_page_comes_back_as_its_title_and_plain_words(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, **kw: Reply(text=PAGE))
    got = sources.fetch("https://redirect/1")
    assert got["title"] == "Suez traffic falls | UN Trade"
    assert "Weekly container ship transits have fallen by 67%." in got["text"]
    assert "Costs rose sharply." in got["text"]
    assert "var x" not in got["text"] and "color:red" not in got["text"]
    assert got["url"] == "https://www.example.org/a"  # the real address, not the search's redirect


def test_a_page_that_cannot_be_read_is_skipped(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, **kw: Reply(status=403))
    assert sources.fetch("u") is None
    monkeypatch.setattr(requests, "get", lambda url, **kw: Reply(text="%PDF", ctype="application/pdf"))
    assert sources.fetch("u") is None

    def boom(url, **kw):
        raise requests.ConnectionError("no")
    monkeypatch.setattr(requests, "get", boom)
    assert sources.fetch("u") is None


def test_a_site_that_turns_robots_away_is_read_from_the_web_archive_and_cited_at_its_own_address(monkeypatch):
    """Britannica, Bloomberg and BlackRock all answered 403 on the first real film; their archived copies are the same words."""
    def get(url, params=None, **kw):
        if "britannica.com" in url and "web.archive.org" not in url:
            return Reply(status=403)
        if url.startswith("https://archive.org/wayback/available"):
            assert params == {"url": "https://www.britannica.com/money/BlackRock-Inc"}
            return Reply(data={"archived_snapshots": {"closest": {"available": True, "status": "200", "timestamp": "20261020120000"}}})
        assert url == "https://web.archive.org/web/20261020120000id_/https://www.britannica.com/money/BlackRock-Inc"
        return Reply(text=PAGE, url=url)
    monkeypatch.setattr(requests, "get", get)
    got = sources.fetch("https://www.britannica.com/money/BlackRock-Inc")
    assert "fallen by 67%" in got["text"] and got["url"] == "https://www.britannica.com/money/BlackRock-Inc"


def test_a_refused_page_with_no_archived_copy_is_skipped(monkeypatch):
    def get(url, params=None, **kw):
        return Reply(data={"archived_snapshots": {}}) if "wayback/available" in url else Reply(status=403)
    monkeypatch.setattr(requests, "get", get)
    assert sources.fetch("https://www.bloomberg.com/x") is None


def test_facts_come_from_every_source_and_each_keeps_its_own_address(monkeypatch):
    monkeypatch.setattr(wikipedia, "article", lambda t: "The canal opened in 1869.")
    monkeypatch.setattr(sources, "search", lambda q: [{"url": "r1", "site": "unctad.org", "title": "UN report"}])
    monkeypatch.setattr(sources, "fetch", lambda u: {"url": "https://unctad.org/x", "title": "UN report", "text": "Transits fell by 67%. Other words."})
    replies = [{"facts": ["The canal opened in 1869."]}, {"keep": ["r1"]}, {"facts": ["Transits fell by 67%.", "Transits fell by 99%."]}]
    monkeypatch.setattr(llm, "complete", lambda *a, **k: replies.pop(0))
    pack = evidence.gather({"name": "Suez Canal", "wikipedia": "Suez Canal", "angle": "why it matters"})
    assert [e["id"] for e in pack] == ["E1", "E2"]
    assert pack[1]["quote"] == "Transits fell by 67%." and pack[1]["url"] == "https://unctad.org/x" and pack[1]["source"] == "UN report (unctad.org)"


def test_a_site_the_judge_does_not_trust_is_never_read(monkeypatch):
    monkeypatch.setattr(wikipedia, "article", lambda t: "It opened in 1869.")
    monkeypatch.setattr(sources, "search", lambda q: [{"url": "good", "site": "unctad.org", "title": "A"}, {"url": "farm", "site": "wikimess.com", "title": "B"}])
    read = []
    monkeypatch.setattr(sources, "fetch", lambda u: read.append(u))
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"facts": ["It opened in 1869."], "keep": ["good"]})
    evidence.gather({"name": "S", "wikipedia": "S"})
    assert read == ["good"]


def test_paywall_masks_and_fragments_are_not_facts(monkeypatch):
    text = "More than ****** ships passed in 2023. Costliest ever. The canal opened to ships in 1869."
    monkeypatch.setattr(wikipedia, "article", lambda t: text)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"facts": ["More than ****** ships passed in 2023.", "Costliest ever.", "The canal opened to ships in 1869."]})
    assert [e["quote"] for e in evidence.gather({"name": "S", "wikipedia": "S"})] == ["The canal opened to ships in 1869."]


def test_with_search_down_wikipedia_alone_still_makes_a_pack(monkeypatch):
    monkeypatch.setattr(wikipedia, "article", lambda t: "The canal opened in 1869.")
    monkeypatch.setattr(sources, "search", lambda q: [])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"facts": ["The canal opened in 1869."]})
    assert len(evidence.gather({"name": "S", "wikipedia": "S"})) == 1


def test_the_same_sentence_from_two_sources_counts_once(monkeypatch):
    monkeypatch.setattr(wikipedia, "article", lambda t: "It opened in 1869.")
    monkeypatch.setattr(sources, "search", lambda q: [{"url": "r", "site": "a.org", "title": "A"}])
    monkeypatch.setattr(sources, "fetch", lambda u: {"url": "https://a.org", "title": "A", "text": "It opened in 1869."})
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"facts": ["It opened in 1869."], "keep": ["r"]})
    assert len(evidence.gather({"name": "S", "wikipedia": "S"})) == 1
