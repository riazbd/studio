"""A film's own creative direction (visuals v4; the owner, 15 Nov 2026: every video gets its own creative direction,
and nothing looks like a website or a slideshow). One call reads the whole story before any scene is planned."""
import pytest
from conftest import TOPIC

from studio.core import jsonio
from studio.core.errors import QuotaExhausted
from studio.production import direction
from studio.providers import llm

SCRIPT = {"title": "Why Apple Was Fined", "chapters": [
    {"title": "The fine", "sentences": [{"text": "France fined Apple 1.1 billion euros.", "sources": ["E1"]}]},
    {"title": "The shops", "sentences": [{"text": "Two wholesalers had divided Apple's products between them.", "sources": ["E2"]}]}]}

GOOD = {"look": "Glass storefronts and court papers: a shop window that turns out to be a cage.", "motifs": ["Apple Store Paris", "iPhone", "Autorité de la concurrence"],
        "grade": "cool", "favour": ["picture", "document", "map"], "rarely": ["title"], "opening": "the glass cube of an Apple Store at night",
        "notes": "Let real shops and products carry the story; numbers only when the narrator says them."}


def asked(monkeypatch, reply):
    seen = []

    def complete(prompt, **kw):
        seen.append(prompt)
        if isinstance(reply, Exception):
            raise reply
        return reply
    monkeypatch.setattr(llm, "complete", complete)
    return seen


def test_the_director_reads_the_whole_story_and_the_channels_own_identity(store, monkeypatch):
    seen = asked(monkeypatch, GOOD)
    got = direction.direct(store.channel, SCRIPT, [])
    assert got["motifs"] == GOOD["motifs"] and got["grade"] == "cool" and got["favour"] == ["picture", "document", "map"]
    assert "France fined Apple" in seen[0] and "wholesalers" in seen[0]
    assert store.channel.name in seen[0] or (store.channel.niche and store.channel.niche in seen[0])


def test_only_kinds_the_planner_can_draw_and_known_grades_are_kept(store, monkeypatch):
    asked(monkeypatch, {**GOOD, "grade": "neon", "favour": ["picture", "hologram", "icons"], "motifs": ["iPhone", "", 7, "x" * 90]})
    got = direction.direct(store.channel, SCRIPT, [])
    assert got["grade"] in direction.GRADES and got["favour"] == ["picture"] and got["motifs"] == ["iPhone"]


def test_a_film_never_takes_the_last_films_grade_and_is_told_what_the_last_ones_looked_like(store, monkeypatch):
    seen = asked(monkeypatch, GOOD)
    past = [{"look": "Old maps and gold coins.", "grade": "warm", "motifs": ["gold coin"]}, {"look": "Trading floors at dawn.", "grade": "cool", "motifs": []}]
    got = direction.direct(store.channel, SCRIPT, past)
    assert got["grade"] != "cool" and got["grade"] in direction.GRADES
    assert "Trading floors at dawn." in seen[0] and "Old maps and gold coins." in seen[0]


def test_an_unusable_answer_still_gives_a_direction_and_a_spent_quota_waits(store, monkeypatch):
    asked(monkeypatch, "not json")
    got = direction.direct(store.channel, SCRIPT, [])
    assert got["grade"] in direction.GRADES and got["motifs"] == [] and isinstance(got["notes"], str)
    asked(monkeypatch, QuotaExhausted("gemini"))
    with pytest.raises(QuotaExhausted):
        direction.direct(store.channel, SCRIPT, [])


def test_a_film_is_directed_once_and_later_films_see_it(store, monkeypatch):
    first, second = store.create("first", TOPIC, "A"), store.create("second", TOPIC, "B")
    jsonio.write(store.workdir(first) / "script.json", SCRIPT)
    jsonio.write(store.workdir(second) / "script.json", SCRIPT)
    seen = asked(monkeypatch, GOOD)
    assert direction.run(store, first) == direction.run(store, first) and len(seen) == 1
    direction.run(store, second)
    assert GOOD["look"] in seen[1]


def test_the_direction_is_written_for_the_planner():
    text = direction.brief({**GOOD, "grade": "cool"})
    assert GOOD["look"] in text and "Apple Store Paris" in text and "picture" in text and GOOD["notes"] in text


def test_no_prompt_takes_the_channels_niche_for_granted():
    """A new channel is a folder, never a code change: a prompt that says "economics" draws a space channel as a bank."""
    from pathlib import Path
    src = Path(direction.__file__).parents[1]
    said = [f"{f.relative_to(src)}: {p}" for f in src.rglob("*.py") for p in ("money and economics", "about economics and business", "of economics and business channels")
            if p in f.read_text(encoding="utf-8")]
    assert said == []


# --- the director's chapter-by-chapter direction reaches the voice and the music (15 Nov 2026) ----------------------

ARC = {"chapters": [{"feeling": "unease", "voice": "quiet, grave, unhurried", "music": "dark", "energy": 2, "visual": "court papers close up"},
                    {"feeling": "surprise", "voice": "curious, leaning in", "music": "tense", "energy": 4, "visual": "shop windows"}],
       "story": "A shop window that turns out to be a cage. The viewer leaves knowing who set the prices."}


def test_each_chapter_gets_a_feeling_a_delivery_a_music_mood_and_a_visual_approach(store, monkeypatch):
    seen = asked(monkeypatch, {**GOOD, **ARC})
    got = direction.direct(store.channel, SCRIPT, [])
    assert [c["music"] for c in got["chapters"]] == ["dark", "tense"] and got["chapters"][0]["voice"] == "quiet, grave, unhurried"
    assert got["story"].startswith("A shop window") and "The fine" in seen[0] and "The shops" in seen[0]


def test_a_chapter_direction_out_of_range_is_dropped_and_the_count_follows_the_script(store, monkeypatch):
    bad = {"chapters": [{"feeling": "x", "voice": "SHOUT " * 30, "music": "techno", "energy": 9, "visual": "y"}]}
    asked(monkeypatch, {**GOOD, **bad})
    got = direction.direct(store.channel, SCRIPT, [])
    assert len(got["chapters"]) == len(SCRIPT["chapters"]) and got["chapters"][0]["voice"] == "" and got["chapters"][0]["music"] == ""
    assert got["chapters"][0]["energy"] == 3 and got["chapters"][1] == {"feeling": "", "voice": "", "music": "", "energy": 3, "visual": "", "pace": 1.0, "land": []}


def test_the_narrators_delivery_of_a_chapter_is_the_channels_voice_with_its_feeling():
    d = {"chapters": [{"voice": "quiet, grave"}, {"voice": ""}]}
    assert direction.deliveries(d, "warm documentary storyteller", 2) == ["warm documentary storyteller; quiet, grave", "warm documentary storyteller"]
    assert direction.deliveries({}, "warm", 3) == ["warm", "warm", "warm"]


def test_the_music_moods_are_the_ones_the_library_is_tagged_with():
    from studio.production import sound
    assert direction.MUSIC == sound.MOODS


def test_the_planner_reads_what_the_film_is_about_and_each_chapters_approach():
    text = direction.brief({**GOOD, **ARC, "grade": "cool"})
    assert "A shop window that turns out to be a cage" in text and "Chapter 2: surprise. shop windows" in text


# --- the voice director's pacing (16 Nov 2026; the owner: "no fixed global speaking speed") ---------------------------

def test_each_chapter_gets_a_pace_and_the_lines_that_need_room_to_land(store, monkeypatch):
    arc = {"chapters": [{"feeling": "dread", "voice": "quiet", "music": "dark", "energy": 2, "visual": "v", "pace": 0.9,
                         "land": ["France fined Apple", "x" * 200]},
                        {"feeling": "pace", "voice": "lively", "music": "upbeat", "energy": 4, "visual": "v", "pace": 7}]}
    seen = asked(monkeypatch, {**GOOD, **arc})
    got = direction.direct(store.channel, SCRIPT, [])
    assert got["chapters"][0]["pace"] == 0.9 and got["chapters"][0]["land"] == ["France fined Apple"]
    assert got["chapters"][1]["pace"] == 1.0  # a pace out of reason is no pace: the channel's own
    assert '"pace"' in seen[0] and "never to fit a length" in seen[0]


def test_the_pace_never_jumps_from_one_chapter_to_the_next():
    """The owner: "Prevent sudden unexplained speed changes between segments.\""""
    d = {"chapters": [{"pace": 1.0}, {"pace": 0.85}, {"pace": 1.15}, {}]}
    got = direction.paces(d, 4)
    assert got[0] == 1.0 and all(abs(a - b) <= direction.PACE_STEP + 1e-9 for a, b in zip(got, got[1:]))
    assert got == [1.0, 0.92, 1.0, 1.0] and direction.paces({}, 2) == [1.0, 1.0]


def test_the_director_says_how_the_storys_hard_names_are_pronounced_and_the_narrator_is_given_it(store, monkeypatch):
    """"Colón" was read as the German "Cologne" in the Panama Canal's sample (16 Nov 2026)."""
    from studio.production import voice
    from studio.core.channel import Voice
    asked(monkeypatch, {**GOOD, "say": [{"word": "Colón", "as": "koh-LOHN"}, {"word": "x" * 90, "as": "y"}, {"word": "Bad", "as": ""}]})
    script = {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": "A railroad ran from Colón to Panama City."}]}]}
    got = direction.direct(store.channel, script, [])
    assert got["say"] == [["Colón", "koh-LOHN"]]
    v = voice.spoken_by(Voice("Charon", "warm", ("m",), say=(("Seppala", "SEP-uh-lah"),)), got)
    assert v.say == (("Seppala", "SEP-uh-lah"), ("Colón", "koh-LOHN"))


def test_the_planner_is_told_a_photograph_must_be_of_the_time_and_thing_the_words_are_about():
    """An old steamship stood for a 2026 gas tanker, and a 1960s trading floor for the dollar in 2025 (16 Nov 2026)."""
    from studio.production import scenes
    assert "same time" in scenes.PICTURE_LINE and "never an old photograph" in scenes.PICTURE_LINE


def test_every_accented_name_in_the_whole_script_is_given_a_respelling_even_when_the_director_forgets_it(store, monkeypatch):
    """The director named Culebra and Gatun but not Colón, the word read as "Cologne" (16 Nov 2026): a word with letters
    beyond English is always respelled, asked for on its own when the director left it out."""
    asks = []

    def complete(prompt, **kw):
        asks.append(prompt)
        if "respell" in prompt.lower() and "Colón" in prompt:
            return {"say": [{"word": "Colón", "as": "koh-LOHN"}, {"word": "Bogotá", "as": "boh-goh-TAH"}, {"word": "Gatun", "as": "x"}]}
        return {**GOOD, "say": [{"word": "Gatun", "as": "gah-TOON"}]}
    monkeypatch.setattr(llm, "complete", complete)
    far = " ".join(["filler"] * (direction.NARRATION // 6))
    script = {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": "Ships cross Gatun Lake."}, {"text": far},
                                                                      {"text": "A railroad ran from Colón, and later Bogotá, to the sea."}]}]}
    got = direction.direct(store.channel, script, [])
    assert got["say"] == [["Gatun", "gah-TOON"], ["Colón", "koh-LOHN"], ["Bogotá", "boh-goh-TAH"]]
    assert len(asks) == 2 and "Gatun" not in asks[1].split("Words:")[-1]


def test_no_second_question_when_the_director_respelled_every_accented_word(store, monkeypatch):
    asked_ = asked(monkeypatch, {**GOOD, "say": [{"word": "Colón", "as": "koh-LOHN"}]})
    script = {"title": "T", "chapters": [{"title": "A", "sentences": [{"text": "A railroad ran from Colón."}]}]}
    assert direction.direct(store.channel, script, [])["say"] == [["Colón", "koh-LOHN"]]
    assert len(asked_) == 1


def test_accented_words_are_found_with_their_punctuation_stripped():
    assert direction.accented("From Colón, past Bogotá's hills; the café and naïve Zürich. Plain words.") == ["Colón", "Bogotá", "café", "naïve", "Zürich"]
