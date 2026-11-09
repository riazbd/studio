"""The reel's v2 grammar (research, 9 Nov 2026): information is laid over the picture and arrives on the words, cuts are
hard, footage only plays forward. Drawn in a real browser, as the film is."""
import pytest
from PIL import Image

from studio.production import render

pytest.importorskip("playwright")


@pytest.fixture
def page(tmp_path):
    from playwright.sync_api import sync_playwright
    (tmp_path / "assets").mkdir()
    Image.new("RGB", (1600, 900), "#884422").save(tmp_path / "assets" / "photo.jpg")
    (tmp_path / "assets" / "clip").mkdir()
    for n in range(1, 4):
        Image.new("RGB", (1920, 1080), (n * 40, 0, 0)).save(tmp_path / "assets" / "clip" / f"{n:05d}.jpg")
    opened = []

    def open_(shots, seconds=10):
        f = render.build_page(tmp_path, {"seconds": seconds, "shots": shots}, [])
        pw = sync_playwright().start()
        b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f.as_uri())
        pg.evaluate("window.ready")
        opened.append((pw, b))

        def at(t, js):
            pg.evaluate(f"window.seek({t})")
            assert not errors, errors
            return pg.evaluate(js)
        return at
    yield open_
    for pw, b in opened:
        b.close()
        pw.stop()


ARCHIVE = {"kind": "archive", "image": "assets/photo.jpg", "credit": "A / CC BY", "start": 0, "end": 6}


def test_a_label_is_hidden_before_its_word_and_fully_shown_0_4s_after(page):
    at = page([{**ARCHIVE, "overlays": [{"type": "label", "text": "16 September 1992", "at": 2.0, "style": "date", "place": "tl"}]}])
    js = "parseFloat(getComputedStyle(document.querySelector('.ov-label')).opacity)"
    assert at(1.9, js) < 0.05 and at(2.45, js) > 0.99


def test_chart_bars_reveal_one_per_second_after_at(page):
    chart = {"type": "chart", "title": "Interest rate hit 15%", "unit": "%", "at": 1.0, "accent_index": 2,
             "bars": [{"label": "Morning", "value": 10}, {"label": "11am", "value": 12}, {"label": "2pm", "value": 15}]}
    at = page([{**ARCHIVE, "overlays": [chart]}])
    js = "[...document.querySelectorAll('.ov-bar')].map(b => b.getBoundingClientRect().height)"
    assert sum(h > 1 for h in at(1.6, js)) == 1 and sum(h > 1 for h in at(2.6, js)) == 2 and sum(h > 1 for h in at(3.6, js)) == 3


def test_a_one_value_chart_is_drawn_as_a_counter(page):
    at = page([{**ARCHIVE, "overlays": [{"type": "chart", "title": "Reserves spent", "unit": "$B", "at": 0.5, "bars": [{"label": "1992", "value": 24}]}]}])
    assert at(3.0, "[document.querySelectorAll('.ov-bar').length, document.querySelector('.ov-counter .n').textContent]") == [0, "$24B"]


def test_cuts_are_hard_unless_a_chapter_dissolves(page):
    shots = [{**ARCHIVE, "end": 2}, {**ARCHIVE, "start": 2, "end": 4}, {**ARCHIVE, "start": 4, "end": 6, "dissolve": True}]
    at = page(shots)
    js = "[...document.querySelectorAll('.scene')].map(s => s.style.display === 'none' ? null : parseFloat(s.style.opacity || 1))"
    assert at(2.05, js)[1] == 1 and at(4.05, js)[2] < 1


def test_footage_never_plays_backwards(page):
    at = page([{"kind": "footage", "clip": "assets/clip", "clip_frames": 3, "start": 0, "end": 3}])
    js = "document.querySelector('.pic').getAttribute('src')"
    seen = [at(t, js) for t in (0, 0.04, 0.08, 0.5, 1.0, 2.0)]
    idx = [int(s.rsplit("/", 1)[1][:5]) for s in seen]
    assert idx == sorted(idx) and idx[-1] == 3


def test_a_headline_marks_its_words_as_they_are_read(page):
    head = {"type": "headline", "source": "BBC", "title": "UK crashes out of ERM", "mark": "crashes out of ERM", "at": 1.0}
    at = page([{**ARCHIVE, "kind": "paper", "overlays": [head]}])
    js = "[...document.querySelectorAll('.ov-headline .w')].map(w => parseFloat(getComputedStyle(w).getPropertyValue('--m') || 0))"
    early, late = at(1.2, js), at(4.0, js)
    assert sum(m > 0.5 for m in early) < len(early) and all(m > 0.9 for m in late)


def test_a_word_unit_after_a_currency_sign_gets_its_space(page):
    """"$24billion" in the second pilot."""
    at = page([{**ARCHIVE, "overlays": [{"type": "counter", "value": 24, "unit": "$billion", "number": "$24 billion", "label": "sold", "at": 0.5}]}])
    assert at(3.0, "document.querySelector('.ov-counter .n').textContent") == "$24 billion"


def test_a_headline_over_a_portrait_stands_beside_the_face_not_on_it(page):
    shot = {"kind": "portrait", "image": ARCHIVE["image"], "name": "John Major", "start": 0, "end": 4,
            "overlays": [{"type": "headline", "source": "BBC", "title": "Rates rose to 15%", "mark": "15%", "at": 0.5}]}
    at = page([shot])
    frame, card = at(2.0, "[document.querySelector('.frame').getBoundingClientRect().right, document.querySelector('.ov-headline').getBoundingClientRect().left]")
    assert card >= frame


def test_a_small_number_does_not_count_up_from_zero(page):
    """"£0 billion" showed for a moment in the fifth pilot."""
    at = page([{**ARCHIVE, "overlays": [{"type": "counter", "value": 1, "unit": "£billion", "number": "£1 billion", "label": "profit", "at": 0.5}]}])
    assert at(0.7, "document.querySelector('.ov-counter .n').textContent") == "£1 billion"
