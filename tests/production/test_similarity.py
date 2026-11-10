"""A film too like an earlier one is held (visuals v3, 10 Nov 2026): YouTube penalises mass-produced films that differ
by little, so every film is compared, frame by frame and scene by scene, with the channel's others before it goes out."""
import subprocess

import pytest
from conftest import TOPIC
from PIL import Image

from studio.core import jsonio
from studio.core.errors import CheckFailed
from studio.production import check


def fp(hashes, kinds="map,portrait,bars,title"):
    return {"hashes": hashes, "kinds": kinds}


def test_an_identical_film_is_held():
    a = fp([1, 2, 3, 4, 5])
    assert "too like" in check.similar(a, [("other-film", a)])


def test_different_frames_and_scenes_pass():
    a = fp([0x0F0F0F0F0F0F0F0F] * 5, "map,portrait,bars,title")
    b = fp([0xF0F0F0F0F0F0F0F0] * 5, "counter,line,versus,flow")
    assert check.similar(a, [("other", b)]) is None


def test_the_same_order_of_scenes_is_held_even_with_new_pictures():
    kinds = ",".join(["map", "portrait", "bars", "title", "flow", "counter"] * 4)
    assert "order of scenes" in check.similar(fp([0] * 5, kinds), [("other", fp([2 ** 64 - 1] * 5, kinds))])


def test_the_first_film_has_nothing_to_be_like():
    assert check.similar(fp([1, 2, 3]), []) is None


def test_a_fingerprint_hashes_a_frame_every_two_seconds(tmp_path):
    pytest.importorskip("imageio_ffmpeg")
    for i in range(6):
        im = Image.new("RGB", (320, 180))
        im.putdata([((x * 4 + i * 30) % 256, (y * 6) % 256, 128) for y in range(180) for x in range(320)])
        im.save(tmp_path / f"f{i}.png")
    film = tmp_path / "film.mp4"
    subprocess.run([check._ff(), "-y", "-loglevel", "error", "-framerate", "1", "-i", str(tmp_path / "f%d.png"), "-r", "30", "-pix_fmt", "yuv420p", str(film)], check=True)
    got = check.fingerprint(film, {"shots": [{"kind": "map"}, {"kind": "bars"}]})
    assert len(got["hashes"]) == 3 and all(0 <= h < 2 ** 64 for h in got["hashes"]) and got["kinds"] == "map,bars"


def test_the_check_holds_a_film_like_an_earlier_one(store, monkeypatch):
    a, b = store.create("film-a", TOPIC, "T"), store.create("film-b", TOPIC, "T")
    jsonio.write(store.workdir(a) / "fingerprint.json", fp([7, 8, 9]))
    monkeypatch.setattr(check, "fingerprint", lambda film, plan: fp([7, 8, 9]))
    with pytest.raises(CheckFailed, match="film-a"):
        check.alike(store, b, store.workdir(b) / "final.mp4", {"shots": []})
    assert jsonio.read(store.workdir(b) / "fingerprint.json", {}) == fp([7, 8, 9])


def test_an_even_frame_says_nothing_and_is_not_compared():
    assert check._dhash(bytes([128] * 72)) is None and check._dhash(bytes(range(0, 216, 3))) is not None
