from sf import llm


def test_parse_json_tolerates_raw_newlines_and_fences():
    text = '```json\n{"narration": "line one\nline two"}\n```'
    assert llm.parse_json(text) == {"narration": "line one\nline two"}


def test_parse_json_skips_chatter():
    assert llm.parse_json('Sure! Here it is: {"a": [1, 2]} hope that helps') == {"a": [1, 2]}


def test_falls_back_to_cloudflare_without_gemini_key(monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: seen.append("cf") or '{"ok": true}')
    monkeypatch.setattr(llm, "_gemini", lambda *a: seen.append("gemini") or '{"ok": false}')
    assert llm.complete("TASK: x", json_schema={}) == {"ok": True} and seen == ["cf"]


def test_gemini_rate_limit_falls_back(rt, monkeypatch):
    from sf.config import Config
    rt.set(cfg=Config(gemini_key="g", cf_account="a", cf_token="t", data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def gem(*a):
        raise llm._Retryable("gemini 429")
    monkeypatch.setattr(llm, "_gemini", gem)
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: "hello")
    assert llm.complete("TASK: x") == "hello"


def test_cf_daily_quota_error_closes_todays_budget(rt, monkeypatch):
    class R:
        status_code = 429
        headers = {"content-type": "application/json"}
        text = ""

        def json(self):
            return {"success": False, "errors": [{"code": 4006, "message": "used up your daily free allocation"}]}

    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: R())
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    import pytest
    with pytest.raises(llm.LLMError):
        llm.complete("TASK: x")
    assert rt.ledger().cf_left() == 0
