

def test_the_writer_settles_the_story_before_the_sentences():
    """9 November 2026: the first film read like an encyclopedia, its main character only in the last chapter. The writer
    now names the people, the opening moment, the question, the turn and the ledger before writing a sentence."""
    from studio.writing import script
    beats = script.SCHEMA["properties"]["beats"]["properties"]
    assert {"people", "moment", "question", "turn", "ordinary_people", "ledger"} <= set(beats)
    assert script.SCHEMA["propertyOrdering"][0] == "beats"
    for rule in ("first 90 seconds", "ordinary people", "who won and who lost", "never on a summary"):
        assert rule in script.PROMPT
