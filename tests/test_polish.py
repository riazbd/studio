import pytest

from sf import cutter
from sf import timeline as tl


def test_offsets_only_for_films():
    assert tl.offsets("long") == (tl.BUMPER, tl.END_SCREEN) and tl.BUMPER == 2.5 and tl.END_SCREEN == 20.0
    assert tl.offsets("short") == (0.0, 0.0)


@pytest.mark.parametrize("t,part,local", [(0.0, "bumper", 0.0), (2.4, "bumper", 2.4), (2.5, "story", 0.0),
                                          (12.5, "story", 10.0), (102.5, "end", 0.0), (110.0, "end", 7.5)])
def test_film_segments(t, part, local):
    got = tl.segment_at(t, lead=2.5, story=100.0)
    assert got[0] == part and got[1] == pytest.approx(local)


def test_chapter_card_alpha_fades():
    assert cutter.card_alpha(-0.1) == 0 and cutter.card_alpha(0.0) == 0
    assert cutter.card_alpha(0.3) == pytest.approx(0.5) and cutter.card_alpha(1.5) == 1
    assert cutter.card_alpha(cutter.CARD_S - 0.3) == pytest.approx(0.5) and cutter.card_alpha(cutter.CARD_S + 0.1) == 0


def test_cards_skip_prologue_and_epilogue():
    plan = {"chapters": ["Prologue", "The Station", "Winter", "Epilogue"],
            "beats": [{"chapter": 0}, {"chapter": 1}, {"chapter": 2}, {"chapter": 3}]}
    windows = [(0, 10), (10, 20), (20, 30), (30, 40)]
    assert cutter.chapter_cards(plan, windows) == [(10, 1, "The Station"), (20, 2, "Winter")]


def test_chapter_card_reads_on_bright_snow():
    import numpy as np
    white = np.full((360, 640, 3), 250, np.uint8)
    card = cutter.TextCard([("Chapter 1", 14), ("The Expired Cure", 30)], (640, 360), 0.70, font_path="missing.ttf",
                           scrim=True)
    out = card.draw(white, 1.0)
    band = out[int(360 * 0.70) - 10:int(360 * 0.70) + 50, 100:540]
    assert band.mean() < 200  # a soft dark band sits behind the words
    assert out[20:60, 20:100].mean() > 245  # the rest of the picture is untouched
