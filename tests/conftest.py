import pytest

from sf import runtime
from sf.config import Config
from sf.ledger import Ledger


@pytest.fixture(autouse=True)
def rt(tmp_path):
    """Every test gets its own config, data dir and ledger; nothing touches the real .env or network."""
    cfg = Config(cf_account="acc", cf_token="tok", gemini_key="", data_dir=tmp_path / "data")
    led = Ledger(tmp_path / "data" / "ledger.json")
    runtime.set(cfg=cfg, ledger=led)
    yield runtime
    runtime.set(cfg=None, ledger=None)


class FakeLLM:
    """Dispatches on the 'TASK: <name>' line every prompt template starts with."""

    def __init__(self, **handlers):
        self.handlers = handlers
        self.calls = []

    def __call__(self, prompt, *, json_schema=None, image_paths=(), temperature=0.8):
        task = prompt.split("\n", 1)[0].removeprefix("TASK:").strip()
        self.calls.append(task)
        h = self.handlers[task]
        return h(prompt) if callable(h) else h

    def count(self, task):
        return self.calls.count(task)


@pytest.fixture
def fake_llm(monkeypatch):
    def install(**handlers):
        fake = FakeLLM(**handlers)
        monkeypatch.setattr("sf.llm.complete", fake)
        return fake
    return install
