"""The pool of API keys: any number of them, each tracked per service and model (the owner, 15 Nov 2026: "unlimited
configurable API key rotation ... respect actual provider quotas")."""
import threading
import time

from studio.core.settings import load
from studio.providers import keys

DAY = "Rate limit exceeded for model gemini-3.8-flash-tts (limit: 10 requests per day on Free Tier). Please retry in 8h50m56s."
MINUTE = '{"error": {"code": 429, "message": "Resource has been exhausted (e.g. check quota).", "details": [{"retryDelay": "23s"}]}}'


def _env(tmp_path, lines):
    env = tmp_path / ".env"
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return load(env)


def test_every_numbered_key_is_read_with_no_limit_on_how_many(tmp_path):
    cfg = _env(tmp_path, ["GEMINI_API_KEY=k1"] + [f"GEMINI_API_KEY_{i}=k{i}" for i in range(2, 61)])
    assert cfg.gemini_keys == [f"k{i}" for i in range(1, 61)]


def test_the_six_keys_are_all_read_in_order(tmp_path):
    cfg = _env(tmp_path, ["GEMINI_API_KEY=a", "GEMINI_API_KEY_2=b", "GEMINI_API_KEY_3=c", "GEMINI_API_KEY_4=d", "GEMINI_API_KEY_5=e", "GEMINI_API_KEY_6=f"])
    assert cfg.gemini_keys == ["a", "b", "c", "d", "e", "f"]


def test_keys_can_also_be_listed_in_one_line_and_a_key_given_twice_counts_once(tmp_path):
    cfg = _env(tmp_path, ["GEMINI_API_KEY=a", "GEMINI_API_KEY_12=c", "GEMINI_API_KEYS=x, y a"])
    assert cfg.gemini_keys == ["a", "c", "x", "y"]


def _pool(n, tmp_path, now=None, **kw):
    clock = now or [1_000_000.0]
    return keys.Pool([f"k{i}" for i in range(n)], tmp_path / "keys.json", clock=lambda: clock[0], **kw), clock


def test_fifty_keys_all_take_turns(tmp_path):
    pool, _ = _pool(50, tmp_path)
    used = []
    for _ in range(50):
        k = pool.take("tts", "m")
        used.append(k)
        pool.done(k, "tts", "m")
    assert len(set(used)) == 50


def test_a_key_out_of_its_days_quota_is_skipped_until_the_reset_then_used_again(tmp_path):
    pool, clock = _pool(3, tmp_path)
    pool.limited("k0", "tts", "m", DAY)
    taken = {pool.take("tts", "m") for _ in range(6)}
    assert "k0" not in taken and taken
    clock[0] += 8 * 3600 + 51 * 60 + 1  # "Please retry in 8h50m56s"
    for k in taken:
        pool.done(k, "tts", "m")
    assert "k0" in {pool.take("tts", "m") for _ in range(3)}


def test_a_per_minute_limit_cools_a_key_for_the_delay_google_gives(tmp_path):
    pool, clock = _pool(1, tmp_path)
    pool.limited("k0", "text", "m", MINUTE)
    assert pool.take("text", "m") is None and abs(pool.ready_at("text", "m") - (clock[0] + 23)) <= 1.5
    clock[0] += 24
    assert pool.take("text", "m") == "k0"


def test_a_spent_day_with_no_delay_given_waits_for_midnight_pacific(tmp_path):
    pool, clock = _pool(1, tmp_path)
    pool.limited("k0", "tts", "m", "429 quota exceeded: limit per day")
    wait = pool.ready_at("tts", "m") - clock[0]
    assert 0 < wait <= 24 * 3600


def test_each_service_and_model_has_its_own_allowance(tmp_path):
    pool, _ = _pool(1, tmp_path)
    pool.limited("k0", "tts", "voice-model", DAY)
    assert pool.take("tts", "voice-model") is None
    assert pool.take("text", "voice-model") == "k0"
    assert pool.take("tts", "other-model") == "k0"


def test_a_refused_key_is_never_asked_again(tmp_path):
    pool, _ = _pool(2, tmp_path)
    pool.bad("k0")
    assert {pool.take("text", "m") for _ in range(4)} == {"k1"}


def test_what_one_job_learns_about_a_key_every_other_job_knows(tmp_path):
    """The producer and a test run share the keys: a key spent in one is not asked again by the other."""
    a, clock = _pool(2, tmp_path)
    b, _ = _pool(2, tmp_path, now=clock)
    a.limited("k0", "tts", "m", DAY)
    assert b.take("tts", "m") == "k1"


def test_the_kept_state_never_holds_a_key(tmp_path):
    pool, _ = _pool(2, tmp_path)
    pool.limited("k0", "tts", "m", DAY)
    pool.bad("k1")
    text = (tmp_path / "keys.json").read_text(encoding="utf-8")
    assert "k0" not in text and "k1" not in text


def test_concurrent_workers_never_share_a_key_beyond_its_allowance(tmp_path):
    pool, _ = _pool(4, tmp_path)
    busy, most, lock = {}, [0], threading.Lock()

    def work():
        for _ in range(5):
            with pool.lease("tts", "m", per_key=1, wait=5) as k:
                with lock:
                    busy[k] = busy.get(k, 0) + 1
                    assert busy[k] == 1
                    most[0] = max(most[0], sum(busy.values()))
                time.sleep(0.01)
                with lock:
                    busy[k] -= 1
    threads = [threading.Thread(target=work) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert most[0] == 4


def test_with_every_key_spent_a_lease_says_when_one_returns(tmp_path):
    pool, clock = _pool(2, tmp_path)
    pool.limited("k0", "tts", "m", DAY)
    pool.limited("k1", "tts", "m", MINUTE)
    try:
        with pool.lease("tts", "m", wait=0):
            raise AssertionError("no key should be lent")
    except keys.Spent as e:
        assert abs(e.ready_at - (clock[0] + 23)) <= 1.5


def test_a_key_back_from_a_short_cooldown_is_waited_for_rather_than_giving_up(tmp_path):
    pool, clock = _pool(1, tmp_path)
    pool.limited("k0", "tts", "m", MINUTE)
    slept = []
    pool.sleep = lambda s: (slept.append(s), clock.__setitem__(0, clock[0] + s))
    with pool.lease("tts", "m", wait=60) as k:
        assert k == "k0"
    assert slept and sum(slept) >= 23


def test_use_is_counted_per_key_service_and_model(tmp_path):
    pool, _ = _pool(2, tmp_path)
    for _ in range(4):
        with pool.lease("tts", "m"):
            pass
    used = pool.usage("tts", "m")
    assert sum(used.values()) == 4 and len(used) == 2 and all(len(f) == 12 for f in used)  # fingerprints, never keys


def test_the_keys_free_now_are_counted_for_the_voices_workers(tmp_path):
    pool, _ = _pool(5, tmp_path)
    pool.limited("k0", "tts", "m", DAY)
    pool.bad("k1")
    assert pool.free("tts", "m") == 3 and pool.free("text", "m") == 4


def test_a_shared_state_file_another_job_holds_open_never_fails_a_request(tmp_path, monkeypatch):
    """Three test runs at once on Windows: os.replace was refused (WinError 5) while another process read the file, and
    each run stopped mid-reading (16 Nov 2026). The state helps; a request never depends on writing it."""
    pool, _ = _pool(2, tmp_path)
    monkeypatch.setattr(keys.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError(5, "Access is denied")))
    monkeypatch.setattr(keys.time, "sleep", lambda s: None)
    with pool.lease("tts", "m") as k:
        assert k
    pool.limited("k0", "tts", "m", DAY)
    assert pool.take("tts", "m") == "k1"  # what was learned is still known in this job
    assert not list(tmp_path.glob("*.tmp"))  # no stray temporary files left behind
