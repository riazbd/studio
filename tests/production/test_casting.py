"""Voice casting by audition (15 Nov 2026; the owner: "select the strongest candidate based on actual audio quality, not
provider marketing descriptions"). Passages come from a real script; each candidate reads them; each take is measured
and listened to; the ranking is kept for the owner's ear, which decides."""
from studio.production import casting

SCRIPT = {"title": "T", "chapters": [
    {"title": "One", "sentences": [{"text": "On 16 September 1992, Norman Lamont raised Britain's interest rate to 12% before lunch."},
                                   {"text": "Why would a government do that to its own homeowners?"},
                                   {"text": "Because the pound was tied to the Deutsche Mark, so every trader in London could see the bet."}]},
    {"title": "Two", "sentences": [{"text": "But George Soros had already sold $10 billion of pounds through the Quantum Fund."},
                                   {"text": "By evening the government gave up."},
                                   {"text": "Soros walked away with about $1 billion, and the pound never went back."}]}]}


def test_the_five_passages_are_taken_from_the_real_script():
    got = casting.passages(SCRIPT)
    assert set(got) == {"explain", "drama", "names", "restraint", "conversation"}
    assert got["conversation"].startswith("Why would") and "Because the pound" in got["explain"]
    assert got["drama"].startswith("But George Soros") and got["restraint"].endswith("never went back.")
    assert any(c.isdigit() for c in got["names"]) and sum(w[:1].isupper() for w in got["names"].split()[1:]) >= 3
    assert all(0 < len(t) <= casting.LONGEST for t in got.values())


def test_every_candidate_reads_every_passage_and_is_ranked_by_what_was_heard(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(casting.speech, "synth", lambda text, voice, models=None: reads.append((voice.name, text)) or (b"RIFF" + voice.name.encode(), "m"))
    monkeypatch.setattr(casting.speech, "heard_right", lambda wav, text: True)
    monkeypatch.setattr(casting.speech, "voice_print", lambda wav, words: {"f0": 110, "wpm": 140 if b"Good" in wav else 200})
    monkeypatch.setattr(casting, "_listen", lambda wav, text, what: {"natural": 5 if b"Good" in wav else 2, "clear": 4, "fits": 5 if b"Good" in wav else 2,
                                                                    "robotic": b"Good" not in wav, "notes": "n"})
    got = casting.audition(["Flat", "Good"], {"explain": "One.", "drama": "Two."}, "warm", ("m",), tmp_path)
    assert {v for v, _ in reads} == {"Flat", "Good"} and len(reads) == 4
    assert [r["voice"] for r in got] == ["Good", "Flat"] and got[0]["score"] > got[1]["score"]
    assert (tmp_path / "Good_explain.wav").exists() and got[1]["takes"]["explain"]["wpm"] == 200


def test_a_take_read_wrong_counts_against_its_voice(tmp_path, monkeypatch):
    monkeypatch.setattr(casting.speech, "synth", lambda text, voice, models=None: (b"RIFF" + voice.name.encode(), "m"))
    monkeypatch.setattr(casting.speech, "heard_right", lambda wav, text: b"Right" in wav)
    monkeypatch.setattr(casting.speech, "voice_print", lambda wav, words: {"f0": 110, "wpm": 140})
    monkeypatch.setattr(casting, "_listen", lambda wav, text, what: {"natural": 4, "clear": 4, "fits": 4, "robotic": False, "notes": ""})
    got = casting.audition(["Wrong", "Right"], {"names": "Deutsche Mark."}, "warm", ("m",), tmp_path)
    assert got[0]["voice"] == "Right" and not got[1]["takes"]["names"]["read_right"]


def _fakes(monkeypatch, reads, spent=()):
    from studio.core.errors import QuotaExhausted

    def synth(text, voice, models=None):
        reads.append((voice.name, models, text))
        if (voice.name, text) in spent and reads.count((voice.name, models, text)) == 1:
            raise QuotaExhausted("every key resting", retry_at=1.0)
        return b"RIFF" + voice.name.encode(), (models or voice.models)[0]
    monkeypatch.setattr(casting.speech, "synth", synth)
    monkeypatch.setattr(casting.speech, "heard_right", lambda wav, text: True)
    monkeypatch.setattr(casting.speech, "voice_print", lambda wav, words: {"f0": 110, "wpm": 140})
    monkeypatch.setattr(casting, "_listen", lambda wav, text, what: {"natural": 4, "clear": 4, "fits": 4, "robotic": False, "notes": ""})


def test_an_audition_cut_short_by_quota_keeps_its_takes_names_no_winner_and_resumes_where_it_stopped(tmp_path, monkeypatch):
    """The owner, 16 Nov 2026: "If quota is exhausted, preserve completed samples, queue the remaining auditions and
    resume when quota becomes available. Do not declare a winner based on incomplete auditions.\""""
    import pytest
    from studio.core.errors import QuotaExhausted
    reads = []
    _fakes(monkeypatch, reads, spent={("B", "Two.")})
    with pytest.raises(QuotaExhausted):
        casting.audition(["A", "B"], {"explain": "One.", "drama": "Two."}, "warm", ("m",), tmp_path)
    assert not (tmp_path / "ranking.json").exists() and (tmp_path / "A_explain.wav").exists()
    got = casting.audition(["A", "B"], {"explain": "One.", "drama": "Two."}, "warm", ("m",), tmp_path)
    assert len(reads) == 5 and reads[-1][0] == "B" and reads[-1][2] == "Two." and len(got) == 2


def test_each_model_is_auditioned_as_a_candidate_of_its_own(tmp_path, monkeypatch):
    reads = []
    _fakes(monkeypatch, reads)
    got = casting.audition(["A"], {"explain": "One."}, "warm", ("m-one", "m-two"), tmp_path)
    assert {(r["voice"], r["model"]) for r in got} == {("A", "m-one"), ("A", "m-two")}
    assert {m for _, m, _ in reads} == {("m-one",), ("m-two",)}
    assert (tmp_path / "m-one_A_explain.wav").exists() and (tmp_path / "m-two_A_explain.wav").exists()


def test_the_genre_passages_cover_every_kind_of_documentary_and_the_hard_words():
    got = casting.GENRES
    assert {"opening", "economics", "history", "science", "names", "conversation"} <= set(got)
    assert any(c.isdigit() for c in got["names"]) and all(0 < len(t) <= casting.LONGEST for t in got.values())
