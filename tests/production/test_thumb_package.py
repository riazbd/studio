from conftest import TOPIC

from studio.packaging import package
from studio.production import shots

SCRIPT = {"title": "Why One Ditch Rules Trade", "chapters": [
    {"title": "The Jam", "sentences": [{"text": "One ship stopped everything.", "sources": ["E1"]}, {"text": "Nobody saw it coming.", "sources": []}, {"text": "So why?", "sources": []}]},
    {"title": "The Debt", "sentences": [{"text": "It began with a loan.", "sources": ["E2"]}]},
    {"title": "The Answer", "sentences": [{"text": "It never ended.", "sources": []}]}]}
PACK = [{"id": "E1", "quote": "q", "url": "https://a.org/1", "source": "A report"}, {"id": "E2", "quote": "q", "url": "https://b.org/2", "source": "B news"}, {"id": "E3", "quote": "q", "url": "https://c.org/3", "source": "Unused"}]
CHAPTERS = [{"title": "The Jam", "start": 0}, {"title": "The Debt", "start": 75.4}, {"title": "The Answer", "start": 3700}]


def test_the_description_opens_with_the_script_and_lists_only_sources_really_used():
    got = package.build(SCRIPT, CHAPTERS, PACK, {"E1", "E2"}, {"name": "Suez Canal"})
    d = got["description"]
    assert d.startswith("One ship stopped everything. Nobody saw it coming.")
    assert "0:00 The Jam\n1:15 The Debt\n1:01:40 The Answer" in d
    assert "A report: https://a.org/1" in d and "B news: https://b.org/2" in d and "Unused" not in d
    assert package.CHECKED in d and "AI voice" not in d
    assert got["title"] == SCRIPT["title"] and got["tags"] == ["Suez Canal"]


def test_too_few_chapters_are_left_out_because_youtube_would_ignore_them():
    assert "0:00" not in package.build(SCRIPT, CHAPTERS[:2], PACK, set(), {})["description"]


def test_a_long_title_is_cut_to_what_youtube_allows():
    long = {**SCRIPT, "title": "x" * 150}
    assert len(package.build(long, [], PACK, set(), {})["title"]) == 100


def test_the_shot_step_records_when_each_chapter_starts():
    assert shots.chapter_starts(SCRIPT, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5)]) == [{"title": "The Jam", "start": 0}, {"title": "The Debt", "start": 3}, {"title": "The Answer", "start": 4}]


EXTRA = {"summary": "Why one ditch rules trade, explained.", "chapters": ["Why ships stop", "Where the debt began", "Why it never ended"],
         "hashtags": ["#Suez", "#Trade!", "#2021", "#Shipping", "#More"], "tags": ["suez canal explained", "suez canal meme song"]}


def test_a_models_summary_labels_and_hashtags_are_used_when_they_check_out():
    got = package.checked(EXTRA, SCRIPT, CHAPTERS, ["suez canal explained", "suez canal"])
    assert got["summary"] == EXTRA["summary"] and got["labels"] == EXTRA["chapters"]
    assert got["hashtags"] == ["#Suez", "#Trade", "#Shipping"] and got["tags"] == ["suez canal explained"]  # only phrases people really search


def test_a_summary_with_a_number_not_in_the_script_or_a_wrong_chapter_count_falls_back():
    bad = {**EXTRA, "summary": "It cost 99 billion dollars.", "chapters": ["only one"]}
    got = package.checked(bad, SCRIPT, CHAPTERS, [])
    assert got["summary"] == "" and got["labels"] == []
    d = package.build(SCRIPT, CHAPTERS, PACK, {"E1"}, {"name": "Suez Canal"}, got)["description"]
    assert d.startswith("One ship stopped everything.") and "0:00 The Jam" in d


def test_the_description_leads_with_the_summary_and_ends_with_subscribe_and_hashtags():
    extra = package.checked(EXTRA, SCRIPT, CHAPTERS, ["suez canal explained"])
    got = package.build(SCRIPT, CHAPTERS, PACK, {"E1"}, {"name": "Suez Canal"}, extra, "UCabc")
    d = got["description"]
    assert d.startswith("Why one ditch rules trade, explained.") and "0:00 Why ships stop\n1:15 Where the debt began" in d
    assert "sub_confirmation=1" in d and "UCabc" in d and d.rstrip().endswith("#Suez #Trade #Shipping")
    assert d.index(package.CHECKED) < d.index("Sources:") and got["tags"] == ["Suez Canal", "suez canal explained"]


def test_tags_stay_under_youtubes_limit():
    many = {"summary": "", "labels": [], "hashtags": [], "tags": [f"phrase number {i} about trade" for i in range(60)]}
    assert sum(len(t) + 1 for t in package.build(SCRIPT, CHAPTERS, PACK, set(), {"name": "Suez"}, many)["tags"]) <= package.MAX_TAGS


def test_the_keywords_come_from_youtubes_own_search_suggestions(monkeypatch):
    from studio.providers import youtube_public
    asked = []
    monkeypatch.setattr(youtube_public, "suggestions", lambda q: asked.append(q) or [f"{q} 1", "shared"])
    got = package.phrases_for({"name": "1992 UK Black Wednesday", "wikipedia": "Black Wednesday"})
    assert asked == ["Black Wednesday", "1992 UK Black Wednesday", "Black Wednesday explained"]
    assert got.count("shared") == 1 and "Black Wednesday 1" in got


def test_titles_are_statements_of_the_right_length_true_to_the_script_and_not_the_thumbnail_again():
    raw = {"titles": ["Why One Ditch Controls the World's Shipping?", "Suez Canal: the ditch that rules world trade",
                      "Suez Canal earned 99 billion from one ditch", "SUEZ CANAL RULES WORLD TRADE NOW",
                      "Short one", "Suez Canal and the ship that stopped everything", "Suez Canal and the ship that stopped everything"]}
    got = package.titles(raw, SCRIPT, "STOPPED EVERYTHING")
    assert got == ["Suez Canal: the ditch that rules world trade"]  # question, made-up number, all caps, too short, repeats the thumbnail: out


def test_captions_follow_the_voice_and_split_long_sentences_for_phones():
    from studio.packaging import captions
    script = {"chapters": [{"sentences": [{"text": "One ship stopped everything."},
                                          {"text": "It began with a loan that nobody in the government, the bank or the canal company ever expected to come due so soon."}]}]}
    words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate(
        "one ship stopped everything it began with a loan that nobody in the government the bank or the canal company ever expected to come due so soon".split())]
    srt = captions.srt(script, words, 14.0)
    cues = [c.split("\n") for c in srt.strip().split("\n\n")]
    assert cues[0][1] == "00:00:00,000 --> 00:00:02,000" and cues[0][2] == "One ship stopped everything."
    assert len(cues) == 3 and all(len(c[2]) <= captions.MAX_CHARS for c in cues) and abs(len(cues[1][2]) - len(cues[2][2])) < 25
    assert cues[-1][1].endswith("00:00:14,000")


def test_the_title_and_summary_are_translated_and_the_rest_of_the_description_stays(monkeypatch):
    from studio.core.errors import LLMError
    from studio.providers import llm
    desc = "Summary here.\n\n0:00 One\n\nSources:\nA: https://a"
    monkeypatch.setattr(llm, "complete", lambda *a, **k: {"es": {"title": "T es", "summary": "Resumen."}, "hi": {"title": "", "summary": "x"}})
    got = package.localize("T", desc, "Summary here.")
    assert list(got) == ["es"] and got["es"] == {"title": "T es", "description": "Resumen.\n\n0:00 One\n\nSources:\nA: https://a"}

    def down(*a, **k):
        raise LLMError("x")
    monkeypatch.setattr(llm, "complete", down)
    assert package.localize("T", desc, "Summary here.") == {}


def test_a_summary_that_talks_about_the_video_instead_of_the_story_falls_back():
    """The first film's summary began 'Viewers will see ... explained': words about the video, not the story."""
    for meta in ("Viewers will see why one ditch rules trade.", "In this video, one ship stopped everything.", "This video shows why one ship stopped."):
        assert package.checked({**EXTRA, "summary": meta}, SCRIPT, CHAPTERS, [])["summary"] == ""


def test_the_music_under_the_film_is_credited_in_its_description():
    """Audio Library tracks under a Creative Commons licence must be credited; a credit on the others costs nothing."""
    got = package.build(SCRIPT, CHAPTERS, PACK, {"E1"}, {"name": "Suez Canal"}, {}, "UCabc",
                        music=["Duty Calls - Rod Kim.mp3", "Habanera from Carmen (Georges Bizet) - Golden Cut Reborn.mp3"])
    d = got["description"]
    assert "Music: Duty Calls by Rod Kim; Habanera from Carmen (Georges Bizet) by Golden Cut Reborn (YouTube Audio Library)" in d
    assert d.index("Music:") < d.index("sub_confirmation")
    assert "Music:" not in package.build(SCRIPT, CHAPTERS, PACK, {"E1"}, {"name": "Suez Canal"}, {}, "UCabc")["description"]


def test_the_pitch_reaches_the_title_writer_and_its_title_is_one_of_the_three():
    """16 Nov 2026: the film is made from a pitch (writing.story); its title is tested beside the model's and the writer's."""
    from studio.packaging import package
    script = {"title": "Where the Buffets Went", "chapters": [{"title": "One", "sentences": [{"text": "In 2010 there were 6,000 buffets."}]}]}
    pitch = {"hook": "h", "question": "q", "myth": "m", "title": "Buffets Did Not Die of the Pandemic"}
    assert "{pitch}" in package.TITLES and "Buffets Did Not Die" in package.pitch_line(pitch) and package.pitch_line(None) == ""
    got = package.with_pitch(["The Quiet End of the All-You-Can-Eat Buffet", "Other title of fine length here"], pitch, script, "")
    assert got == ["The Quiet End of the All-You-Can-Eat Buffet", "Buffets Did Not Die of the Pandemic", "Where the Buffets Went"]
    asked = package.with_pitch(["The Quiet End of the All-You-Can-Eat Buffet"], {**pitch, "title": "Where did the buffets go?"}, script, "")
    assert "Where did the buffets go?" not in asked  # a question fails the same rule as the model's titles
    assert package.with_pitch(["A"], None, script, "")[:2] == ["A", "Where the Buffets Went"]
