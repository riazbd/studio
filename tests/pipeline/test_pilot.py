import hashlib

from conftest import TOPIC

from studio.core import jsonio
from studio.pipeline import pilot

SCRIPT = {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": " ".join(["word"] * 100) + "."}] * 3},
                                     {"title": "B", "sentences": [{"text": "More words here."}]}]}


def test_the_pilot_leaves_the_production_untouched(store, tmp_path):
    p = store.create("a-film", TOPIC, "T")
    jsonio.write(store.workdir(p) / "evidence.json", [{"id": "E1", "quote": "q"}])
    store.mark(p, "script", words=1)
    state = store._path(p.id)
    before = hashlib.sha256(state.read_bytes()).hexdigest()
    seen = []

    def step(name):
        def run(st, q):
            seen.append((name, st.workdir(q)))
            if name == "script":
                jsonio.write(st.workdir(q) / "script.json", SCRIPT)
            st.mark(q, name, done=True)
            return {"ok": name}
        return run
    out = tmp_path / "pilot"
    pilot.run(store, p, 60, out, steps={n: step(n) for n in ("script", "voice", "shots", "assets", "render")})
    assert hashlib.sha256(state.read_bytes()).hexdigest() == before
    assert all(w == out for _, w in seen) and [n for n, _ in seen] == ["script", "voice", "shots", "assets", "render"]
    assert store.get(p.id).steps == {"script": {"words": 1}}


def test_the_pilot_keeps_whole_sentences_up_to_its_length():
    got = pilot.prefix(SCRIPT, 60)  # 175 words: two of the 100-word sentences
    assert len(got["chapters"]) == 1 and len(got["chapters"][0]["sentences"]) == 2 and got["chapters"][0]["text"].endswith(".")
