"""Kaggle draws when Cloudflare's daily neurons are spent (16 Nov 2026): a film's missing drawings go in one run, the
film waits while it draws, and the next try brings the pictures home. One run at a time; three failed runs and the film
waits for tomorrow's Cloudflare allowance."""
import dataclasses
import time
from pathlib import Path

import pytest

from studio.core import jsonio, runtime
from studio.core.errors import QuotaExhausted
from studio.providers import kaggle


@pytest.fixture
def ready(monkeypatch):
    runtime.set(cfg=dataclasses.replace(runtime.cfg(), kaggle_user="me", kaggle_token="t"), ledger=runtime.ledger())
    runs = {"pushed": [], "status": "running", "draws": True}

    def push(asks, refs=None, slug=kaggle.SLUG):
        runs["pushed"].append([a["name"] for a in asks])

    def fetch(out, names, slug=kaggle.SLUG):
        if not runs["draws"]:
            return []
        for n in names:
            (Path(out) / f"{n}.png").write_bytes(b"png")
        return names
    monkeypatch.setattr(kaggle, "push", push)
    monkeypatch.setattr(kaggle, "status", lambda slug=kaggle.SLUG: runs["status"])
    monkeypatch.setattr(kaggle, "fetch", fetch)
    return runs


def asks(*names):
    return [{"name": n, "prompt": n, "width": 1536, "height": 864, "seed": 1} for n in names]


def later(folder):
    job = jsonio.read(folder / kaggle.JOB, {})
    job["pushed"] -= kaggle.SETTLE_S + 1
    jsonio.write(folder / kaggle.JOB, job)


def test_the_missing_drawings_go_in_one_run_and_the_film_waits(tmp_path, ready):
    (tmp_path / "a.png").write_bytes(b"png")
    with pytest.raises(QuotaExhausted):
        kaggle.make(tmp_path, asks("a", "b", "c"))
    assert ready["pushed"] == [["b", "c"]]


def test_while_kaggle_draws_the_film_waits_without_a_second_run(tmp_path, ready):
    with pytest.raises(QuotaExhausted):
        kaggle.make(tmp_path, asks("b"))
    later(tmp_path)
    with pytest.raises(QuotaExhausted, match="drawing"):
        kaggle.make(tmp_path, asks("b"))
    assert len(ready["pushed"]) == 1


def test_a_finished_run_brings_the_pictures_home(tmp_path, ready):
    with pytest.raises(QuotaExhausted):
        kaggle.make(tmp_path, asks("b", "c"))
    later(tmp_path)
    ready["status"] = "complete"
    kaggle.make(tmp_path, asks("b", "c"))
    assert (tmp_path / "b.png").exists() and (tmp_path / "c.png").exists()
    assert not (runtime.cfg().data_dir / "kaggle_line.json").exists()  # the line is free for the next film


def test_a_failed_run_is_tried_again_and_after_three_the_film_waits_for_cloudflare(tmp_path, ready):
    ready["status"], ready["draws"] = "failed", False
    for _ in range(kaggle.TRIES):
        with pytest.raises(QuotaExhausted):
            kaggle.make(tmp_path, asks("b"))
        later(tmp_path)
    with pytest.raises(QuotaExhausted, match="tomorrow"):
        kaggle.make(tmp_path, asks("b"))
    assert len(ready["pushed"]) == kaggle.TRIES


def test_one_run_at_a_time_for_the_whole_line(tmp_path, ready):
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir(), two.mkdir()
    with pytest.raises(QuotaExhausted):
        kaggle.make(one, asks("a"))
    with pytest.raises(QuotaExhausted, match="another film"):
        kaggle.make(two, asks("b"))
    assert ready["pushed"] == [["a"]]
    line = runtime.cfg().data_dir / "kaggle_line.json"
    jsonio.write(line, {"folder": str(one), "at": time.time() - kaggle.STALE_S - 1})  # its film never came back
    with pytest.raises(QuotaExhausted):
        kaggle.make(two, asks("b"))
    assert ready["pushed"][-1] == ["b"]


def test_without_a_kaggle_account_the_film_waits_for_cloudflare(tmp_path, monkeypatch):
    monkeypatch.setattr(kaggle, "push", lambda *a, **k: pytest.fail("pushed"))
    with pytest.raises(QuotaExhausted):
        kaggle.make(tmp_path, asks("b"))


def test_nothing_missing_is_nothing_to_do(tmp_path, monkeypatch):
    monkeypatch.setattr(kaggle, "push", lambda *a, **k: pytest.fail("pushed"))
    (tmp_path / "a.png").write_bytes(b"png")
    kaggle.make(tmp_path, asks("a"))


def test_the_client_keeps_its_config_in_data_not_in_a_home_it_cannot_write(tmp_path, monkeypatch):
    import sys
    import types

    from studio.core import settings
    seen = {}

    class Api:
        def authenticate(self):
            import os
            seen["dir"] = os.environ.get("KAGGLE_CONFIG_DIR")
    monkeypatch.setitem(sys.modules, "kaggle.api.kaggle_api_extended", types.SimpleNamespace(KaggleApi=Api))
    monkeypatch.delenv("KAGGLE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("KAGGLE_API_TOKEN", "t")
    settings.kaggle_client(runtime.cfg())
    assert seen["dir"] == str(runtime.cfg().data_dir / "kaggle") and Path(seen["dir"]).is_dir()


def test_a_run_kaggle_refuses_is_a_wait_never_a_run_started(tmp_path, monkeypatch):
    import types
    runtime.set(cfg=dataclasses.replace(runtime.cfg(), kaggle_user="me", kaggle_token="t"), ledger=runtime.ledger())

    class Api:
        def kernels_push(self, folder):
            return types.SimpleNamespace(error="Maximum batch GPU session count of 1 reached")
    monkeypatch.setattr(kaggle, "_api", lambda: Api())
    with pytest.raises(QuotaExhausted, match="would not start"):
        kaggle.make(tmp_path, asks("b"))
    assert not (tmp_path / kaggle.JOB).exists() and not (runtime.cfg().data_dir / "kaggle_line.json").exists()


def test_a_picture_two_shots_ask_for_is_drawn_once_and_brought_home_once(tmp_path, ready):
    with pytest.raises(QuotaExhausted):
        kaggle.make(tmp_path, asks("b", "b", "c"))
    assert ready["pushed"] == [["b", "c"]]


def test_fetch_moves_each_picture_once_though_named_twice(tmp_path, monkeypatch):
    class Api:
        def kernels_output(self, kernel, d):
            (Path(d) / "b.png").write_bytes(b"png")
    runtime.set(cfg=dataclasses.replace(runtime.cfg(), kaggle_user="me", kaggle_token="t"), ledger=runtime.ledger())
    monkeypatch.setattr(kaggle, "_api", lambda: Api())
    assert kaggle.fetch(tmp_path, ["b", "b"]) == ["b"] and (tmp_path / "b.png").exists()
