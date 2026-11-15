import json
import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.channel import Voice
from studio.core.errors import CheckFailed, LLMError
from studio.production import voice


def test_chunks_are_whole_sentences_under_the_drift_limit_and_never_cross_a_chapter():
    """Gemini 3.8 drifts to another voice about every 1,900 characters in one request (forum reports, Nov 2026)."""
    body = " ".join(f"Sentence number {i} goes on for a little while here." for i in range(60))
    chunks, gaps = voice.plan([("A", body), ("B", "A short chapter.")])
    assert all(c.endswith(".") and len(c) <= voice.MAX_CHARS < 1500 for c in chunks)
    assert chunks[-1] == "A short chapter." and gaps[-2] == voice.CHAPTER_GAP and gaps[-1] == voice.CHAPTER_GAP


def test_a_chunk_already_read_is_not_read_again_until_its_text_changes(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 145})
    v = Voice("Puck", "d", ("m",))
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    voice.read_chunks(v, ["One.", "Two."], tmp_path)
    assert reads == ["One.", "Two."]
    voice.read_chunks(v, ["One.", "Changed."], tmp_path)
    assert reads[-1] == "Changed." and len(reads) == 3


def test_a_reading_the_ear_keeps_doubting_is_never_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: False)
    with pytest.raises(LLMError):
        voice.read_chunks(Voice("Puck", "d", ("m",)), ["One."], tmp_path)
    assert not (tmp_path / "000.wav").exists()


def test_the_narration_comes_from_the_machine_written_script(store):
    p = store.create("a-film", TOPIC)
    jsonio.write(store.workdir(p) / "script.json", {"chapters": [{"title": "One", "text": "Hello there."}]})
    assert voice.chapters(store, p) == [("One", "Hello there.")]


def test_no_script_holds_the_video(store):
    p = store.create("a-film", TOPIC)
    with pytest.raises(CheckFailed, match="script"):
        voice.chapters(store, p)


def _ok(monkeypatch, prints):
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    it = iter(prints)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: next(it))


def test_a_take_whose_pitch_drifts_far_is_read_again(tmp_path, monkeypatch):
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 145}, {"f0": 140, "wpm": 145}, {"f0": 112, "wpm": 145}])
    voice.read_chunks(Voice("Puck", "", ("m",)), ["One.", "Two."], tmp_path)
    assert reads == ["One.", "Two.", "Two."]


def test_a_slow_take_is_read_again_faster_and_the_closest_take_is_kept(tmp_path, monkeypatch):
    styles = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: styles.append(v.style) or (b"RIFF" + bytes([len(styles)]), "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 120}, {"f0": 110, "wpm": 140}, {"f0": 110, "wpm": 135}])
    voice.read_chunks(Voice("Puck", "storyteller", ("m",)), ["One two three."], tmp_path)
    assert styles[0] == "storyteller" and "faster" in styles[1]
    assert (tmp_path / "000.wav").read_bytes() == b"RIFF" + bytes([2])  # 140 wpm was the closest to the band


def test_every_take_drifting_waits_instead_of_looping(tmp_path, monkeypatch):
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 145}] + [{"f0": 160, "wpm": 145}] * voice.TRIES)
    with pytest.raises(LLMError):
        voice.read_chunks(Voice("Puck", "", ("m",)), ["One.", "Two."], tmp_path)
    assert not (tmp_path / "001.wav").exists()


def test_a_hurried_take_is_read_again_slower(tmp_path, monkeypatch):
    """The owner, 14 Nov 2026: "why is the voice-over so fast?" 151 wpm overall, but 182 while speaking: a take over
    160 is read again, slower."""
    styles = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: styles.append(v.style) or (b"RIFF" + bytes([len(styles)]), "m"))
    _ok(monkeypatch, [{"f0": 110, "wpm": 172}, {"f0": 110, "wpm": 150}])
    voice.read_chunks(Voice("Puck", "storyteller", ("m",)), ["One two three."], tmp_path)
    assert len(styles) == 2 and "slowly" in styles[1]
    assert (tmp_path / "000.wav").read_bytes() == b"RIFF" + bytes([2])


def test_each_chapter_is_read_with_its_own_delivery(tmp_path, monkeypatch):
    """One style line for a whole film reads a reveal like a recap (15 Nov 2026): each chunk takes its chapter's."""
    styles = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: styles.append((t, v.style)) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 145})
    v = Voice("Puck", "warm", ("m",))
    voice.read_chunks(v, ["One.", "Two."], tmp_path, styles=["warm; quiet, grave", "warm; curious"])
    assert styles == [("One.", "warm; quiet, grave"), ("Two.", "warm; curious")]


def test_the_chunks_know_their_chapter():
    body = " ".join(f"Sentence number {i} goes on for a little while here." for i in range(60))
    chunks, _ = voice.plan([("A", body), ("B", "A short chapter.")])
    owners = voice.owners([("A", body), ("B", "A short chapter.")])
    assert len(owners) == len(chunks) and owners[-1] == 1 and owners[0] == 0


def _keys(rt, n):
    from dataclasses import replace
    rt.set(cfg=replace(rt.cfg(), gemini_key="k0", gemini_more=tuple(f"k{i}" for i in range(1, n))), ledger=rt.ledger())


def _steady(monkeypatch):
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 145})


def test_chunks_are_read_at_once_across_the_keys_never_one_after_another(tmp_path, monkeypatch, rt):
    """The owner, 16 Nov 2026: "Do not process 50 narration segments sequentially when the provider and system can
    safely process multiple segments in parallel.\""""
    import threading
    import time as clock
    _keys(rt, 4)
    _steady(monkeypatch)
    now, most, lock = [0], [0], threading.Lock()

    def synth(t, v):
        with lock:
            now[0] += 1
            most[0] = max(most[0], now[0])
        clock.sleep(0.15)
        with lock:
            now[0] -= 1
        return b"RIFF", "m"
    monkeypatch.setattr(voice.speech, "synth", synth)
    began = clock.time()
    voice.read_chunks(Voice("Puck", "d", ("m",)), [f"Chunk {i}." for i in range(9)], tmp_path)
    assert most[0] == 4 and clock.time() - began < 9 * 0.15 * 0.6
    assert all((tmp_path / f"{i:03d}.wav").exists() for i in range(9))


def test_the_first_chunk_is_read_alone_and_its_model_and_voice_hold_for_the_whole_film(tmp_path, monkeypatch, rt):
    """Parallel takes must not mix voices or models: the first take sets the film's model and voice print."""
    _keys(rt, 3)
    _steady(monkeypatch)
    asked = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: asked.append((t, v.models)) or (b"RIFF", "m-two"))
    voice.read_chunks(Voice("Puck", "d", ("m-one", "m-two")), ["One.", "Two.", "Three."], tmp_path)
    assert asked[0] == ("One.", ("m-one", "m-two")) and all(m == ("m-two",) for _, m in asked[1:])
    assert json.loads((tmp_path / "ref.json").read_text())["model"] == "m-two"


def test_a_chunk_out_of_quota_leaves_every_other_take_kept_and_only_it_is_read_later(tmp_path, monkeypatch, rt):
    from studio.core.errors import QuotaExhausted
    _keys(rt, 3)
    _steady(monkeypatch)
    reads = []

    def synth(t, v):
        reads.append(t)
        if t == "Three." and reads.count("Three.") == 1:
            raise QuotaExhausted("every key resting", retry_at=123.0)
        return b"RIFF", "m"
    monkeypatch.setattr(voice.speech, "synth", synth)
    chunks = ["One.", "Two.", "Three.", "Four."]
    with pytest.raises(QuotaExhausted) as e:
        voice.read_chunks(Voice("Puck", "d", ("m",)), chunks, tmp_path)
    assert e.value.retry_at == 123.0 and sorted(reads) == sorted(chunks)
    voice.read_chunks(Voice("Puck", "d", ("m",)), chunks, tmp_path)
    assert reads[4:] == ["Three."]  # nothing read twice that was already kept


def test_how_the_reading_went_is_kept_for_measuring(tmp_path, monkeypatch, rt):
    _keys(rt, 2)
    _steady(monkeypatch)
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    voice.read_chunks(Voice("Puck", "d", ("m",)), ["One.", "Two.", "Three."], tmp_path)
    got = json.loads((tmp_path / "reading.json").read_text())
    assert got["chunks"] == 3 and got["read"] == 3 and got["workers"] == 2 and "seconds" in got and len(got["takes"]) == 3


def test_a_clipped_take_a_long_dead_pause_or_a_jump_in_loudness_is_read_again():
    ref = {"f0": 110, "wpm": 145, "rms_db": -20.0}
    assert voice.flawed({"clipped": 0.02, "pause": 0.4, "rms_db": -20}, ref)
    assert voice.flawed({"clipped": 0.0, "pause": 2.4, "rms_db": -20}, ref)
    assert voice.flawed({"clipped": 0.0, "pause": 0.4, "rms_db": -11}, ref)
    assert voice.flawed({"clipped": 0.0, "pause": 0.9, "rms_db": -22}, ref) is None
    assert voice.flawed({"f0": 110, "wpm": 145}, None) is None  # a print without measures passes


def test_the_channels_pronunciations_are_what_the_narrator_is_given_and_the_ear_checks_the_script(tmp_path, monkeypatch, rt):
    """The owner, 16 Nov 2026: "Implement appropriate handling for personal and geographical names ... abbreviations,
    foreign-language words." A channel lists how its hard words are said; the script itself is never changed."""
    sent, checked = [], []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: sent.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: checked.append(t) or True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 145})
    v = Voice("Puck", "d", ("m",), say=(("Xi Jinping", "shee jin-ping"), ("SWIFT", "Swift")))
    voice.read_chunks(v, ["Xi Jinping spoke of SWIFT and swiftly left."], tmp_path)
    assert sent == ["shee jin-ping spoke of Swift and swiftly left."] and checked == ["Xi Jinping spoke of SWIFT and swiftly left."]


def test_a_channel_file_can_list_its_pronunciations(rt):
    from conftest import write_channel
    from studio.core import channel as channels
    path = write_channel(rt.cfg().channels_dir, "one")
    toml = path if path.name == "channel.toml" else path / "channel.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace("[voice]", '[voice]\nsay = {"Seppala" = "SEP-uh-lah"}'), encoding="utf-8")
    assert channels.get("one").voice.say == (("Seppala", "SEP-uh-lah"),)


# --- the voice director's pacing (16 Nov 2026; the owner: "no fixed global speaking speed") ---------------------------

ARC = {"chapters": [{"voice": "quiet, grave", "pace": 0.96, "land": ["Nobody came back"]}, {"voice": "bright, curious", "pace": 1.08, "land": []}]}
CHAPTERS = [("One", "The ship left port in May. It carried forty men. Nobody came back. The search began a year later."),
            ("Two", "Today the route is busy. Ships pass every hour. Most of them never think of it.")]


def test_a_line_that_must_land_is_read_on_its_own_slower_with_room_after_it():
    segs = voice.directed(CHAPTERS, ARC, "warm storyteller")
    land = next(s for s in segs if s["land"])
    assert land["text"] == "Nobody came back." and land["pace"] < segs[0]["pace"] == 0.96 and land["gap"] > voice.GAP
    assert segs[0]["text"] == "The ship left port in May. It carried forty men."
    assert "warm storyteller" in land["style"] and "land" in land["style"]


def test_a_livelier_chapter_has_shorter_breaths_and_every_chapter_ends_with_a_turn_of_the_page():
    segs = voice.directed(CHAPTERS, ARC, "warm storyteller")
    one = [s for s in segs if s["chapter"] == 0]
    two = [s for s in segs if s["chapter"] == 1]
    assert one[-1]["gap"] > voice.GAP and two[-1]["gap"] > voice.GAP
    assert all(s["pace"] == 1.04 for s in two) and "curious" in two[0]["style"]  # 1.08 asked, one step from 0.96
    assert two[-1]["gap"] < one[-1]["gap"]  # the livelier chapter turns its page sooner
    assert sum(len(s["text"]) for s in segs) >= sum(len(b) for _, b in CHAPTERS) - 10  # every word read, nothing dropped


def test_without_a_direction_the_film_reads_at_the_channels_own_pace():
    segs = voice.directed(CHAPTERS, {}, "warm")
    assert {s["pace"] for s in segs} == {1.0} and not any(s["land"] for s in segs)
    assert [s["text"] for s in segs] == voice.plan(CHAPTERS)[0]


def test_the_wanted_pace_scales_the_band_and_never_passes_the_owners_ceiling():
    plain = "The town grew quietly along the river for many years until the railway came."
    assert voice.target(plain, 1.0) == voice.PACE
    lo, hi = voice.target(plain, 0.9)
    assert lo < voice.PACE[0] and hi < voice.PACE[1]
    assert voice.target(plain, 1.15)[1] <= voice.MOST_WPM


def test_a_take_is_judged_against_the_pace_its_line_was_directed_at(tmp_path, monkeypatch, rt):
    reads = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: reads.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 118})
    voice.read_chunks(Voice("Puck", "d", ("m",)), ["A slow line."], tmp_path, targets=[(108, 130)])
    assert reads == ["A slow line."]  # 118 is right for a line directed slower; the channel's own band would ask again


def test_a_jump_in_pace_between_neighbouring_takes_is_kept_for_the_ear(tmp_path, monkeypatch, rt):
    paces = iter([145, 100, 140])
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": next(paces)})
    monkeypatch.setattr(voice.speech, "workers", lambda m: 1)
    voice.read_chunks(Voice("Puck", "d", ("m",)), ["One.", "Two.", "Three."], tmp_path, targets=[(90, 160)] * 3)
    got = json.loads((tmp_path / "reading.json").read_text())
    assert [j["chunk"] for j in got["jumps"]] == [1, 2]


def test_a_take_asked_to_change_speed_drops_the_words_that_asked_for_the_old_one():
    """"calm unhurried pace, speaking a bit faster" told Charon two things; it kept to the first (15 Nov 2026)."""
    v = Voice("Charon", "warm documentary storyteller, calm unhurried pace; quiet; unhurried", ("m",))
    faster = voice._paced(v, 100, (125, 160)).style
    assert "unhurried" not in faster and "calm unhurried pace" not in faster and "faster" in faster and "warm documentary storyteller" in faster
    slower = voice._paced(Voice("Charon", "warm storyteller; with lively momentum", ("m",)), 190, (125, 160)).style
    assert "lively" not in slower and "slowly" in slower


def test_the_directed_pace_alone_sets_the_speed_of_a_first_take():
    """The channel's "calm unhurried pace" and a lively chapter's pace asked for two speeds in one line."""
    lively = voice._manner("warm documentary storyteller, calm unhurried pace; curious", 1.08, False)
    assert "unhurried" not in lively and "lively momentum" in lively and "curious" in lively
    assert "unhurried" in voice._manner("warm documentary storyteller, calm unhurried pace", 0.92, False)
    assert "steady" in voice._manner("warm documentary storyteller, calm unhurried pace", 1.0, False)


def test_the_films_voice_print_comes_from_a_plain_line_not_one_read_for_weight(tmp_path, monkeypatch, rt):
    """Each of three films took its first take, a line read slower and weightier to land, as its voice; ordinary takes
    then read as another voice (15 Nov 2026)."""
    order = []
    monkeypatch.setattr(voice.speech, "synth", lambda t, v: order.append(t) or (b"RIFF", "m"))
    monkeypatch.setattr(voice.speech, "heard_right", lambda w, t: True)
    monkeypatch.setattr(voice.speech, "voice_print", lambda w, words: {"f0": 110, "wpm": 140})
    voice.read_chunks(Voice("Puck", "d", ("m",)), ["A line that lands.", "A plain line.", "Another."], tmp_path, first=1)
    assert order[0] == "A plain line."


def test_a_delivery_that_moves_with_the_story_is_not_taken_for_another_voice():
    ref = {"f0": 110}
    assert voice.drifted({"f0": 128}, ref) is None  # 16% higher: a livelier chapter
    assert voice.drifted({"f0": 160}, ref)  # 45%: another voice


def test_a_sentence_is_never_cut_after_an_abbreviation():
    """"On January 13, 2025, the U.S." was read alone as a line to land, and the voice finished it with "the US Congress"
    (the dollar's sample, 16 Nov 2026)."""
    text = "On January 13, 2025, the U.S. dollar index reached 110.17. Then Mr. Smith left for St. Louis. Why?"
    assert voice.sentences(text) == ["On January 13, 2025, the U.S. dollar index reached 110.17.", "Then Mr. Smith left for St. Louis.", "Why?"]
    assert voice.sentences("It was spent on the LPG tanker G. Spirit just to skip the line. John F. Kennedy knew.") == [
        "It was spent on the LPG tanker G. Spirit just to skip the line.", "John F. Kennedy knew."]
    assert all(c.endswith((".", "?")) and "U.S. dollar" in c for c in voice.split(text, 60)[:1])
    segs = voice.directed([("One", text)], {"chapters": [{"pace": 1.0, "land": ["On January 13, 2025, the"]}]}, "warm")
    assert segs[0]["text"] == "On January 13, 2025, the U.S. dollar index reached 110.17." and segs[0]["land"]
