import pytest

from studio.providers import llm


def test_parse_json_tolerates_raw_newlines_and_fences():
    text = '```json\n{"narration": "line one\nline two"}\n```'
    assert llm.parse_json(text) == {"narration": "line one\nline two"}


def test_parse_json_skips_chatter():
    assert llm.parse_json('Sure! Here it is: {"a": [1, 2]} hope that helps') == {"a": [1, 2]}


def test_the_other_family_is_the_model_that_proved_it_can_check(monkeypatch):
    seen = {}

    class Reply:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {"success": True, "result": {"choices": [{"message": {"content": '{"unsupported": []}'}}], "usage": {"prompt_tokens": 10, "completion_tokens": 5}}}

    def post(url, **kw):
        seen["url"] = url
        return Reply()
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.complete("check", json_schema={}, other_family=True) == {"unsupported": []}
    assert llm.CF_CHECKER in seen["url"]


def test_falls_back_to_cloudflare_without_gemini_key(monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: seen.append("cf") or '{"ok": true}')
    monkeypatch.setattr(llm, "_gemini", lambda *a: seen.append("gemini") or '{"ok": false}')
    assert llm.complete("TASK: x", json_schema={}) == {"ok": True} and seen == ["cf"]


def test_gemini_rate_limit_falls_back(rt, monkeypatch):
    from studio.core.settings import Settings as Config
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


def test_gemini_overload_tries_next_gemini_model_before_cloudflare(rt, monkeypatch):
    from studio.core.settings import Settings as Config
    rt.set(cfg=Config(gemini_key="g", cf_account="a", cf_token="t", data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    tried = []

    def gem(prompt, want_json, images, temperature, model):
        tried.append(model)
        if model == llm.GEMINI_MODELS[0]:
            raise llm._Retryable("gemini 503 high demand")
        return "from " + model
    monkeypatch.setattr(llm, "_gemini", gem)
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: "cloudflare")
    assert llm.complete("TASK: x") == "from " + llm.GEMINI_MODELS[1]
    assert tried[0] == llm.GEMINI_MODELS[0] and tried.count(llm.GEMINI_MODELS[0]) == 1


def test_gemini_overload_everywhere_waits_and_retries_rounds(rt, monkeypatch):
    from studio.core.settings import Settings as Config
    rt.set(cfg=Config(gemini_key="g", cf_account="a", cf_token="t", data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    slept = []
    monkeypatch.setattr(llm.time, "sleep", lambda s: slept.append(s))
    calls = []

    def gem(prompt, want_json, images, temperature, model):
        calls.append(model)
        if len(calls) <= len(llm.GEMINI_MODELS):
            raise llm._Retryable("gemini 503")
        return "second round"
    monkeypatch.setattr(llm, "_gemini", gem)
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: "cloudflare")
    assert llm.complete("TASK: x") == "second round" and slept


# Running out of one free allowance is never a stop while another has room (the owner, 8 November 2026).

def _keys(rt, **kw):
    from studio.core.settings import Settings as Config
    rt.set(cfg=Config(cf_account="a", cf_token="t", data_dir=rt.cfg().data_dir, **kw), ledger=rt.ledger())


class _R:
    def __init__(self, status, data=None):
        self.status_code, self.data, self.text = status, data or {}, ""
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self.data


def _gemini_reply(text):
    return _R(200, {"candidates": [{"content": {"parts": [{"text": text}]}}]})


def test_the_second_google_key_is_read_when_the_first_is_out(rt, monkeypatch):
    _keys(rt, gemini_key="one", gemini_key2="two")
    used = []

    def post(url, headers, json, timeout):
        used.append(headers["x-goog-api-key"])
        return _R(429) if headers["x-goog-api-key"] == "one" else _gemini_reply("from two")
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.complete("x", models=["gemini-3.8-flash"]) == "from two" and used == ["one", "two"]


def test_gemma_is_asked_without_json_mode_which_it_lacks(rt, monkeypatch):
    _keys(rt, gemini_key="one")
    bodies = []
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: bodies.append(json) or _gemini_reply('{"a": 1}'))
    assert llm._gemini("x", True, [], 0.2, llm.GEMMA) == '{"a": 1}'
    assert "responseMimeType" not in bodies[0]["generationConfig"]


def test_with_gemini_out_for_the_day_writing_goes_to_gemma_then_the_free_tiers_then_cloudflare(rt, monkeypatch):
    _keys(rt, gemini_key="g", groq_key="q")
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail("waited for a daily limit"))
    order = []

    def gem(prompt, want_json, images, temperature, model):
        order.append(model)
        raise llm._Retryable(f"gemini {model} 429")

    def free(prompt, temperature, url, key, model):
        order.append(model)
        return "from groq" if model == "llama-3.3-70b-versatile" else (_ for _ in ()).throw(llm._Retryable(f"{model} 429"))
    monkeypatch.setattr(llm, "_gemini", gem)
    monkeypatch.setattr(llm, "_free", free)
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: pytest.fail("cloudflare is kept for checks"))
    assert llm.complete("x", models=["gemini-3.8-flash"]) == "from groq"
    assert order == ["gemini-3.8-flash", llm.GEMMA, "openai/gpt-oss-120b", "llama-3.3-70b-versatile"]


def test_a_check_with_cloudflare_out_goes_to_the_same_checker_on_a_free_tier_never_to_gemini(rt, monkeypatch):
    _keys(rt, gemini_key="g", cerebras_key="c")
    asked = []
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: (_ for _ in ()).throw(llm.QuotaExhausted("cloudflare daily free allocation used up")))
    monkeypatch.setattr(llm, "_gemini", lambda *a: pytest.fail("gemini checked its own work"))
    monkeypatch.setattr(llm, "_free", lambda prompt, temperature, url, key, model: asked.append(model) or '{"unsupported": []}')
    assert llm.complete("check", json_schema={}, other_family=True) == {"unsupported": []} and asked == ["gpt-oss-120b"]


def test_with_every_allowance_used_up_the_film_waits_for_tomorrow_rather_than_failing(rt, monkeypatch):
    _keys(rt, gemini_key="g")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm, "_gemini", lambda *a: (_ for _ in ()).throw(llm._Retryable("gemini x 429")))
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: (_ for _ in ()).throw(llm.QuotaExhausted("cloudflare daily free allocation used up")))
    with pytest.raises(llm.QuotaExhausted):
        llm.complete("x")


def test_every_google_key_in_env_is_read_in_turn(rt, monkeypatch, tmp_path):
    from studio.core.settings import load
    env = tmp_path / ".env"
    env.write_text("GEMINI_API_KEY=a\nGEMINI_API_KEY_2=b\nGEMINI_API_KEY_3=c\nGEMINI_API_KEY_5=e\n", encoding="utf-8")
    rt.set(cfg=load(env), ledger=rt.ledger())
    used = []

    def post(url, headers, json, timeout):
        used.append(headers["x-goog-api-key"])
        return _R(429) if headers["x-goog-api-key"] != "e" else _gemini_reply("from e")
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.complete("x", models=["gemini-3.8-flash"]) == "from e" and used == ["a", "b", "c", "e"]


def test_the_writer_never_falls_below_gemini_it_waits(rt, monkeypatch):
    """9 Nov 2026: with Gemini busy, a lesser model wrote a 256-word film. Like the voice, the writer waits instead."""
    from studio.core.errors import QuotaExhausted
    from studio.core.settings import Settings as Config
    rt.set(cfg=Config(gemini_key="g", cf_account="a", cf_token="t", data_dir=rt.cfg().data_dir), ledger=rt.ledger())
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def gem(*a):
        raise llm._Retryable("gemini 429 per day")
    monkeypatch.setattr(llm, "_gemini", gem)
    monkeypatch.setattr(llm, "_cloudflare", lambda *a: (_ for _ in ()).throw(AssertionError("no lesser writer")))
    with pytest.raises(QuotaExhausted):
        llm.complete("TASK: x", fallback=False)


def test_the_writer_asks_the_model_that_writes_full_length_first():
    """Measured 9 Nov 2026 on the same prompt: gemini-3.6-flash wrote 2,050 words, gemini-3.8-flash 231."""
    from studio.writing import script
    assert script.MODELS[0] == "gemini-3.6-flash"


def test_gemini_is_given_long_enough_to_write_a_whole_script_again(rt, monkeypatch):
    """The Argentina pilot's re-draft (the last draft and its faults in, a whole script out) timed out at 180 s, try
    after try, on 11 Nov 2026; the first draft always came back."""
    waited = []

    def post(url, headers, json, timeout):
        waited.append(timeout)
        return _gemini_reply('{"a": 1}')
    _keys(rt, gemini_key="one")
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.complete("x", models=["gemini-3.6-flash"]) == '{"a": 1}'
    assert waited and min(waited) >= 400


def test_a_writer_failure_names_every_models_failure_not_only_the_last(rt, monkeypatch):
    """The Argentina pilot reported only "gemini-3.8-flash 503"; what 3.6 had answered was lost (11 Nov 2026)."""
    _keys(rt, gemini_key="one")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: _R(503 if "3.8" in url else 500))
    with pytest.raises(llm.LLMError) as e:
        llm.complete("x", models=["gemini-3.6-flash", "gemini-3.8-flash"], fallback=False)
    assert "gemini-3.6-flash 500" in str(e.value) and "gemini-3.8-flash 503" in str(e.value)


def test_a_thread_can_start_on_another_google_key(rt, monkeypatch):
    """Minutes planned at once each start on their own key, so no one key takes the whole burst (11 Nov 2026)."""
    _keys(rt, gemini_key="a", gemini_key2="b", gemini_more=("c",))
    used = []

    def post(url, headers, json, timeout):
        used.append(headers["x-goog-api-key"])
        return _R(429) if len(used) < 3 else _gemini_reply("ok")
    monkeypatch.setattr(llm.requests, "post", post)
    with llm.first_key(1):
        assert llm.complete("x", models=["gemini-3.8-flash"]) == "ok"
    assert used == ["b", "c", "a"]


def test_a_caller_can_give_a_slow_model_less_time_before_the_next(rt, monkeypatch):
    """The planner's minutes waited up to 17 minutes on a busy Gemini while the next model answered in 13 s (11 Nov 2026)."""
    waited = []
    _keys(rt, gemini_key="one")
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: waited.append(timeout) or _gemini_reply("ok"))
    with llm.patience(150):
        llm.complete("x", models=["gemini-3.6-flash"])
    llm.complete("x", models=["gemini-3.6-flash"])
    assert waited == [150, llm.GEMINI_WAIT]
